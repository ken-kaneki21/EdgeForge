"""R1 v1 envelope and typed resource/stream projection. Raw payload stays in bronze."""
import json
import math
from datetime import datetime
from pathlib import PurePosixPath

VERSION = '1.0.0'
METRICS = ('cpu_temperature_c','processor_performance_pct','processor_utility_pct',
           'processor_time_pct','available_ram_mib','pages_input_per_second',
           'pages_output_per_second','temperature_c','core_clock_mhz','memory_clock_mhz',
           'power_w','utilization_pct','vram_total_mib','vram_used_mib','vram_free_mib')


def _parse_iso_compat(value):
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"

    if "." in value:
        prefix, remainder = value.split(".", 1)
        end = 0

        while end < len(remainder) and remainder[end].isdigit():
            end += 1

        if end:
            fraction = remainder[:end]
            suffix = remainder[end:]
            fraction = fraction[:6].ljust(6, "0")
            value = prefix + "." + fraction + suffix

    return datetime.fromisoformat(value)

def strict_json(data):
    def pairs(items):
        out = {}
        for k,v in items:
            if k in out: raise ValueError('duplicate_json_key')
            out[k] = v
        return out
    def constant(_): raise ValueError('nonfinite_json')
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)

def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)

def integer(value, name):
    if type(value) is not int or not 0 <= value < 2**63: raise ValueError('invalid_'+name)
    return value

def utc(value):
    if not isinstance(value,str): raise ValueError('invalid_timestamp')
    dt = _parse_iso_compat(value.replace('Z','+00:00'))
    if dt.utcoffset() is None or dt.utcoffset().total_seconds() != 0: raise ValueError('timestamp_not_utc')
    return value  # preserve precision, including original seven-digit fractions

def event_kind(path):
    name = PurePosixPath(path).name
    if name == 'cpu.jsonl': return 'cpu'
    if name == 'gpu.jsonl' or (name.startswith('gpu_') and name.endswith('.jsonl')): return 'gpu'
    if name == 'events.jsonl': return 'stream'
    if name == 'safety.jsonl': return 'safety'
    return 'document' if name.endswith('.json') else 'unmapped'

def project(path, obj):
    kind = event_kind(path)
    base = dict(kind=kind, source=None, sequence=None, monotonic_ns=None, utc=None,
                status=None, done=None, response_characters=None, thinking_characters=None,
                source_schema=None)
    if kind in ('document','unmapped'):
        return base, []
    if not isinstance(obj,dict): raise ValueError('event_not_object')
    base['monotonic_ns'] = integer(obj.get('monotonic_ns'),'monotonic_ns')
    if 'sequence' in obj: base['sequence'] = integer(obj['sequence'],'sequence')
    if 'collected_at_utc' in obj: base['utc'] = utc(obj['collected_at_utc'])
    if kind != 'safety':
        if obj.get('schema_version') != VERSION: raise ValueError('unsupported_event_schema')
        if base['sequence'] is None or base['utc'] is None: raise ValueError('missing_event_identity')
        base['source_schema'] = VERSION
    if kind == 'stream':
        if type(obj.get('done')) is not bool: raise ValueError('invalid_done')
        base['done'] = int(obj['done'])
        for k in ('response_characters','thinking_characters'): base[k] = integer(obj.get(k),k)
        if not isinstance(obj.get('raw_record'),dict): raise ValueError('invalid_stream_payload')
        base['source'] = 'ollama_stream'
        return base, []
    status = obj.get('status')
    if not isinstance(status,str) or not status: raise ValueError('invalid_status')
    base['status'] = status
    if kind == 'safety':
        if status not in ('continue','warning','stop') or not isinstance(obj.get('reasons'),list): raise ValueError('invalid_safety')
        base['source'] = 'safety_supervisor'
        return base, []
    source = obj.get('source')
    if source not in (('windows_cpu',) if kind=='cpu' else ('gpu','nvidia_smi')): raise ValueError('unknown_resource_source')
    base['source'] = source
    if status != 'ok': return base, []  # preserve failed sample; no invented metrics
    values = obj.get('data',obj.get('devices'))
    if kind == 'cpu': values = [values]
    if not isinstance(values,list) or not values: raise ValueError('invalid_resource_payload')
    rows = []
    seen = set()
    for value in values:
        if not isinstance(value,dict): raise ValueError('invalid_resource_device')
        device = -1 if kind=='cpu' else integer(value.get('device_index'),'device_index')
        if device in seen: raise ValueError('duplicate_device')
        seen.add(device)
        row = {'device_index':device}
        for metric in METRICS:
            v = value.get(metric)
            if v is not None and (type(v) not in (float,int) or not math.isfinite(v)): raise ValueError('invalid_metric_'+metric)
            row[metric] = v
        row['details_json'] = canonical(value)
        rows.append(row)
    return base, rows
