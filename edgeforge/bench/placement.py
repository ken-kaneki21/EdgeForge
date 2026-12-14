"""Bounded, opt-in llama.cpp placement comparison on Windows/NVIDIA.

Portable derivative of the historical Phase 0 harness. Raw evidence stays in
an explicitly selected local directory. A successful run still needs manual
placement review; no quality or automatic tuning decision is made here.
"""
import argparse
import concurrent.futures
import csv
import ctypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import statistics
import subprocess
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone

from edgeforge.gguf import inventory
from edgeforge.power import read_power_status


PROMPTS = (
    'The capital of France is',
    'A short description of the solar system is',
    'The purpose of a database index is',
    'A practical way to organise a bookshelf is',
    'The water cycle begins when',
)
DEFAULT_LAYERS = '11,12,13,14,auto'
PREFLIGHT_RAM_MIB = 8192
PREFLIGHT_VRAM_MIB = 2800
STOP_RAM_MIB = 2048
STOP_VRAM_MIB = 256
STOP_GPU_C = 85
STAGE_BUDGET_S = 3600
STARTUP_LIMIT_S = 300
REQUEST_LIMIT_S = 120
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


class Safety(RuntimeError):
    """Stop measurement rather than proceed without safe resource evidence."""


class MemoryStatus(ctypes.Structure):
    _fields_ = [('length', ctypes.c_uint32), ('load', ctypes.c_uint32)] + [
        (key, ctypes.c_uint64) for key in (
            'total_phys', 'avail_phys', 'total_page', 'avail_page',
            'total_virtual', 'avail_virtual', 'avail_extended',
        )
    ]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError('HTTP redirects forbidden')


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def layers_arg(value):
    values = value.split(',')
    if (len(set(values)) != len(values) or any(
        v != 'auto' and not re.fullmatch(r'0|[1-9][0-9]{0,2}', v) for v in values
    )):
        raise argparse.ArgumentTypeError('comma-separated distinct nonnegative layer counts or auto')
    return values


def expected_hash(value):
    kind, sep, checksum = value.partition('=')
    if not sep or kind not in ('server', 'model') or not re.fullmatch(r'[0-9a-fA-F]{64}', checksum):
        raise argparse.ArgumentTypeError('use model=SHA256 or server=SHA256')
    return kind, checksum.lower()


def configure(parser):
    parser.add_argument('--server', type=Path, required=True,
                        help='Existing local llama-server executable, not a URL')
    parser.add_argument('--model', type=Path, required=True, help='Existing local GGUF file')
    parser.add_argument('--layers', type=layers_arg, default=layers_arg(DEFAULT_LAYERS),
                        help='Comma-separated requested GPU layers or auto, in execution order (default: 11,12,13,14,auto)')
    parser.add_argument('--out', type=Path, required=True,
                        help='New local evidence directory (never overwritten)')
    parser.add_argument('--expect-sha', type=expected_hash, action='append', default=[],
                        help='Optional model=SHA256 or server=SHA256; repeat for both')


def provenance(server, model, expected):
    if len(dict(expected)) != len(expected):
        raise ValueError('duplicate expected hash')
    actual = {'server': sha(server), 'model': sha(model)}
    for kind, checksum in expected:
        if actual[kind] != checksum:
            raise ValueError(kind + ' checksum mismatch')
    return {'sha256': actual, 'expected_sha256': dict(expected),
            'runtime_dependency_hashes_verified': False}


def supported_platform():
    return os.name == 'nt'


def ram_available_mib():
    m = MemoryStatus()
    m.length = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise Safety('RAM API failed')
    return m.avail_phys / 1048576


def check_resources(ram, vram, temperature, preflight=False):
    if (not all(type(v) in (int, float) and math.isfinite(v) for v in (ram, vram, temperature))
            or min(ram, vram) < 0 or not 0 <= temperature <= 150):
        raise Safety('invalid resource telemetry')
    if ram < STOP_RAM_MIB or vram < STOP_VRAM_MIB or temperature >= STOP_GPU_C:
        raise Safety('resource stop threshold')
    if preflight and (ram < PREFLIGHT_RAM_MIB or vram < PREFLIGHT_VRAM_MIB):
        raise Safety('insufficient preflight headroom')


def sample(smi, path, phase):
    if read_power_status().get('ac_connected') is not True:
        raise Safety('AC power unavailable')
    ram = ram_available_mib()
    try:
        result = subprocess.run(
            [smi, '--query-gpu=memory.free,temperature.gpu', '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=5, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        rows = list(csv.reader(io.StringIO(result.stdout)))
        if len(rows) != 1:
            raise ValueError('exactly one NVIDIA GPU required')
        vram, temp = map(float, rows[0])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise Safety('GPU telemetry unavailable') from exc
    row = {'utc': datetime.now(timezone.utc).isoformat(), 'monotonic': time.monotonic(),
           'phase': phase, 'ram_free_mib': ram, 'vram_free_mib': vram,
           'gpu_temperature_c': temp}
    first = not path.exists()
    with path.open('a', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=row.keys())
        if first:
            writer.writeheader()
        writer.writerow(row)
    check_resources(ram, vram, temp, preflight=(phase == 'preflight'))
    return row


def stats(values):
    q = statistics.quantiles(values, n=4, method='inclusive')
    return {'median': statistics.median(values), 'q1': q[0], 'q3': q[2],
            'iqr': q[2]-q[0], 'min': min(values), 'max': max(values)}


def protocol(layers):
    return {
        'configs': layers, 'resident_prompts': list(PROMPTS), 'n_predict': 64,
        'ignore_eos': True, 'temperature': 0, 'seed': 42, 'cache_prompt': False,
        'first_request_excluded': True, 'threads': 6, 'context': 2048,
        'batch': 256, 'ubatch': 128, 'cache_ram': 0, 'parallel': 1,
        'fit_target_mib': 1024, 'order': 'fixed, as supplied',
        'safety': {'preflight_ram_mib': PREFLIGHT_RAM_MIB,
                   'preflight_vram_mib': PREFLIGHT_VRAM_MIB,
                   'stop_ram_mib': STOP_RAM_MIB, 'stop_vram_mib': STOP_VRAM_MIB,
                   'stop_gpu_c': STOP_GPU_C, 'ac_required': True},
        'stage_budget_s': STAGE_BUDGET_S, 'startup_limit_s': STARTUP_LIMIT_S,
        'request_limit_s': REQUEST_LIMIT_S,
        'cache_state': 'uncontrolled OS cache; model hash read precedes runs',
        'quality_claim': 'none; raw completion workload',
    }


def server_arguments(server, model, config, port, key):
    args = [str(server), '-m', str(model), '-ngl', config, '-t', '6', '-c', '2048',
            '-b', '256', '-ub', '128', '-np', '1', '--cache-ram', '0',
            '--fit', 'on' if config == 'auto' else 'off', '--verbose',
            '--host', '127.0.0.1', '--port', str(port), '--api-key', key]
    if config == 'auto':
        args.extend(['--fit-target', '1024'])
    return args


def free_port():
    # The OS picks a free loopback port; process startup still checks for exit.
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def http_json(port, key, path, body=None, timeout=3):
    if path not in ('/health', '/props', '/completion'):
        raise ValueError('unexpected endpoint')
    req = urllib.request.Request(
        f'http://127.0.0.1:{port}{path}',
        data=None if body is None else json.dumps(body).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=timeout) as response:
        data = response.read(MAX_RESPONSE_BYTES + 1)
    if len(data) > MAX_RESPONSE_BYTES:
        raise RuntimeError('response exceeds limit')
    result = json.loads(data)
    if not isinstance(result, dict):
        raise RuntimeError('expected JSON object')
    return result


def bounded_request(call, guard, phase, limit):
    """Poll safety until a local request finishes; owner cleans up the server.

    Socket timeout alone is not a total deadline. A daemon worker cannot keep
    the CLI alive on a stalled response; no further requests run after abort.
    Sampling and process cleanup can add bounded overhead to the deadline.
    """
    future = concurrent.futures.Future()
    def worker():
        try:
            future.set_result(call())
        except BaseException as exc:
            future.set_exception(exc)
    end = time.monotonic() + limit
    threading.Thread(target=worker, daemon=True).start()
    while not future.done():
        guard(phase)
        if time.monotonic() >= end:
            raise Safety('request deadline: ' + phase)
        time.sleep(1)
    guard(phase)
    if time.monotonic() > end:
        raise Safety('request deadline: ' + phase)
    return future.result()


def validate_timings(t):
    if (type(t.get('predicted_n')) is not int or t['predicted_n'] != 64
            or type(t.get('cache_n')) is not int or t['cache_n'] != 0
            or type(t.get('prompt_n')) is not int or t['prompt_n'] < 1):
        raise RuntimeError('noncomparable token/cache count')
    for field in ('predicted_per_second', 'predicted_ms', 'prompt_ms'):
        v = t.get(field)
        if type(v) not in (int, float) or not math.isfinite(v) or v <= 0:
            raise RuntimeError('invalid timing: ' + field)


def stop_server(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
    if process.poll() is None:
        raise RuntimeError('owned server did not stop')


def collect_logs(directory, key):
    lines = []
    for name in ('stdout.log', 'stderr.log'):
        path = directory / name
        if path.exists():
            data = path.read_bytes()
            if key and key.encode('ascii') in data:
                data = data.replace(key.encode('ascii'), b'<redacted>')
                path.write_bytes(data)
            lines.extend(data.decode('utf-8', 'replace').splitlines())
    placement_lines = [line for line in lines if re.search(
        r'offload|buffer size|assigned to device|model size|model type|n_ctx_slot|n_threads', line, re.I)]
    matches = {(int(a), int(b)) for line in placement_lines
               for a, b in re.findall(r'offloaded\s+(\d+)/(\d+)\s+layers to GPU', line, re.I)}
    return placement_lines, matches


def run_config(server, model, config, out, env, smi, deadline, record):
    directory = out / ('ngl_' + config)
    directory.mkdir()
    resource = directory / 'resources.csv'
    active = None
    key = ''
    def budget():
        if time.monotonic() >= deadline:
            raise Safety('global stage time budget')
    def guard(phase):
        budget()
        sample(smi, resource, phase)
        if active is not None and active.poll() is not None:
            raise RuntimeError('owned server exited: ' + str(active.returncode))
    try:
        for _ in range(5):
            guard('preflight')
            time.sleep(1)
        budget()
        port = free_port()
        key = uuid.uuid4().hex
        args = server_arguments(server, model, config, port, key)
        save(directory / 'arguments.json', [x if x != key else '<redacted>' for x in args])
        def request(path, body=None, timeout=3):
            return http_json(port, key, path, body, timeout)
        started = time.monotonic()
        with (directory / 'stdout.log').open('wb') as stdout, (directory / 'stderr.log').open('wb') as stderr:
            active = subprocess.Popen(args, cwd=server.parent, env=env, stdout=stdout, stderr=stderr)
            while True:
                guard('startup')
                remaining = STARTUP_LIMIT_S - (time.monotonic() - started)
                if remaining <= 0:
                    raise Safety('startup deadline')
                try:
                    health = bounded_request(lambda: request('/health', timeout=2), guard,
                                             'health', min(remaining, 8))
                    if health.get('status') == 'ok':
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(1)
            record['ready_s'] = time.monotonic() - started
            save(directory / 'props.json', bounded_request(
                lambda: request('/props', timeout=10), guard, 'props', 12))
            for i, prompt in enumerate((PROMPTS[0],) + PROMPTS):
                label = 'first' if i == 0 else f'resident_{i}'
                body = {'prompt': prompt, 'n_predict': 64, 'ignore_eos': True,
                        'temperature': 0, 'seed': 42, 'stream': False, 'cache_prompt': False}
                save(directory / (label + '_request.json'), body)
                began = time.monotonic()
                response = bounded_request(lambda: request('/completion', body, REQUEST_LIMIT_S),
                                           guard, label, REQUEST_LIMIT_S)
                wall = time.monotonic() - began
                save(directory / (label + '_response.json'), response)
                t = response['timings']
                validate_timings(t)
                item = {'prompt_n': t['prompt_n'], 'decode_tps': t['predicted_per_second'],
                        'prompt_ms': t['prompt_ms'], 'decode_ms': t['predicted_ms'],
                        'wall_s_poll_upper': wall}
                if i == 0:
                    record['first'] = item
                else:
                    record['resident'].append(item)
                print(config, label, round(item['decode_tps'], 3), 'tok/s', flush=True)
        record['resident_decode_tps'] = stats([r['decode_tps'] for r in record['resident']])
        record['resident_prompt_ms'] = stats([r['prompt_ms'] for r in record['resident']])
        record['status'] = 'MEASURED_PLACEMENT_REVIEW_PENDING'
    except (Exception, KeyboardInterrupt) as exc:
        record['status'] = 'SAFETY_STOP' if isinstance(exc, Safety) else 'FAILED'
        record['error'] = repr(exc)
        raise
    finally:
        try:
            if active is not None:
                stop_server(active)
                record['server_stopped'] = True
            else:
                record['server_stopped'] = None  # no process was started
            lines, matches = collect_logs(directory, key)
            record['placement_lines'] = lines
            if len(matches) == 1:
                actual, total = next(iter(matches))
                record['reported_gpu_layers'] = actual
                record['reported_total_layers'] = total
                if config != 'auto' and actual != int(config) and record['status'].startswith('MEASURED'):
                    raise RuntimeError('reported GPU layers differ from request')
            else:
                record['reported_gpu_layers'] = None
            if resource.exists():
                with resource.open(encoding='utf-8', newline='') as stream:
                    rows = list(csv.DictReader(stream))
                if rows:
                    record['observed_resources'] = {
                        'min_ram_mib': min(float(r['ram_free_mib']) for r in rows),
                        'min_vram_mib': min(float(r['vram_free_mib']) for r in rows),
                        'max_gpu_c': max(float(r['gpu_temperature_c']) for r in rows),
                    }
        except (Exception, KeyboardInterrupt) as exc:
            record['status'] = 'FAILED'
            record['cleanup_or_placement_error'] = repr(exc)
            raise
        finally:
            save(directory / 'result.json', record)


def main(options):
    if not supported_platform():
        raise RuntimeError('placement benchmark requires Windows and one NVIDIA GPU')
    server = options.server.resolve(strict=True)
    model = options.model.resolve(strict=True)
    if not server.is_file() or not model.is_file():
        raise ValueError('server and model must be existing local files')
    # Avoid UNC/network paths or remote URLs; never download runtime/model files.
    if any(str(p).startswith(('\\\\', '//')) for p in (server, model, options.out.resolve())):
        raise ValueError('local paths required')
    out = options.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    summary = {'status': 'FAILED', 'configs': []}
    deadline = time.monotonic() + STAGE_BUDGET_S
    try:
        save(out / 'protocol.json', protocol(options.layers))
        save(out / 'pin.json', provenance(server, model, options.expect_sha))
        inv = inventory(model)
        save(out / 'gguf_inventory.json', inv)
        print('GGUF tensors:', inv['tensor_count'], flush=True)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('LLAMA_ARG_')}
        env['PATH'] = str(server.parent) + os.pathsep + env.get('PATH', '')
        result = subprocess.run([str(server), '--help'], cwd=server.parent, env=env,
                                capture_output=True, text=True, errors='replace', timeout=60)
        helptext = result.stdout + '\n' + result.stderr
        (out / 'help.txt').write_text(helptext, encoding='utf-8')
        if result.returncode or any(flag not in helptext for flag in (
                '--fit', '--cache-ram', '--api-key', '--verbose', '--fit-target')):
            raise RuntimeError('llama-server lacks required flags or help failed')
        smi = shutil.which('nvidia-smi')
        if not smi:
            raise RuntimeError('nvidia-smi missing')
        for config in options.layers:
            if time.monotonic() >= deadline:
                raise Safety('global stage time budget')
            record = {'config': config, 'status': 'FAILED', 'resident': []}
            summary['configs'].append(record)
            try:
                run_config(server, model, config, out, env, smi, deadline, record)
            finally:
                save(out / 'summary.json', summary)
            time.sleep(5)
        summary['status'] = 'MEASUREMENTS_COMPLETE_PLACEMENT_REVIEW_PENDING'
    except (Exception, KeyboardInterrupt) as exc:
        summary['error'] = repr(exc)
        print('STOP:', repr(exc), flush=True)
    finally:
        save(out / 'summary.json', summary)
        print(json.dumps(summary, indent=2), flush=True)
    return 0 if summary['status'].startswith('MEASUREMENTS_COMPLETE') else 1
