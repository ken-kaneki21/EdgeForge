"""Placement CLI tests: synthetic files, mock process/HTTP and telemetry only."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from edgeforge.__main__ import main as cli
from edgeforge.bench import placement as p


TIMINGS = dict(predicted_n=64, cache_n=0, prompt_n=9,
               predicted_per_second=8.0, predicted_ms=8000.0, prompt_ms=200.0)


def options(root, layers='11,auto', expected=None):
    server = root / 'server.exe'
    model = root / 'fixture.gguf'
    server.write_bytes(b'fake executable, never run')
    model.write_bytes(b'fixture bytes')
    return argparse.Namespace(server=server, model=model, layers=p.layers_arg(layers),
                              out=root/'output', expect_sha=expected or [])


class TestPlacement(unittest.TestCase):
    def test_cli_help_does_not_run(self):
        with patch.object(p, 'main') as run, contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as exc:
                cli(['bench', 'placement', '--help'])
        self.assertEqual(exc.exception.code, 0)
        self.assertIn('--expect-sha', out.getvalue())
        run.assert_not_called()

    def test_cli_dispatch_defaults(self):
        with patch.object(p, 'main', return_value=0) as run:
            self.assertEqual(cli(['bench', 'placement', '--server', 'server.exe', '--model',
                                  'model.gguf', '--out', 'output']), 0)
        self.assertEqual(run.call_args.args[0].layers, ['11','12','13','14','auto'])

    def test_layers_reject_bad_or_duplicate_values(self):
        for value in ('', '11,11', '11,', '11,../x', '-1', '01', 'AUTO', 'auto,auto'):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                p.layers_arg(value)
        self.assertEqual(p.layers_arg('0,14,auto'), ['0','14','auto'])

    def test_expected_hash_parser(self):
        self.assertEqual(p.expected_hash('model='+'A'*64), ('model','a'*64))
        for value in ('model=bad','unknown='+'a'*64,'a'*64):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                p.expected_hash(value)

    def test_hash_provenance_and_duplicate_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            opts=options(Path(tmp)); expected=p.sha(opts.model)
            result=p.provenance(opts.server,opts.model,[('model',expected)])
            self.assertEqual(result['sha256']['model'],expected)
            self.assertFalse(result['runtime_dependency_hashes_verified'])
            with self.assertRaises(ValueError):
                p.provenance(opts.server,opts.model,[('model','0'*64)])
            with self.assertRaises(ValueError):
                p.provenance(opts.server,opts.model,[('model',expected),('model',expected)])

    def test_inclusive_quartiles_not_symmetric_assumption(self):
        result=p.stats([8, 8.1, 8.2, 9.3, 10])
        self.assertEqual((result['q1'],result['median'],result['q3']),(8.1,8.2,9.3))
        self.assertAlmostEqual(result['iqr'],1.2)

    def test_original_resource_defaults(self):
        p.check_resources(8192,2800,84.9,True)
        p.check_resources(2048,256,84.9)
        for values in ((8191,2800,60,True),(8192,2799,60,True),(2047,3000,60,False),
                       (9000,255,60,False),(9000,3000,85,False),(9000,3000,float('nan'),False)):
            with self.subTest(values=values), self.assertRaises(p.Safety):
                p.check_resources(*values)

    def test_ac_missing_fails_before_gpu_probe(self):
        with patch.object(p,'read_power_status',return_value={'ac_connected':None}), \
             patch.object(p.subprocess,'run') as run:
            with self.assertRaises(p.Safety):
                p.sample('mock-smi',Path('unused.csv'),'preflight')
        run.assert_not_called()

    def test_gpu_sample_and_multiple_gpu_rejection(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(p,'read_power_status',return_value={'ac_connected':True}), \
             patch.object(p,'ram_available_mib',return_value=9000), \
             patch.object(p.subprocess,'run',return_value=Mock(stdout='3000, 55\n')) as run:
            path=Path(tmp)/'resources.csv'
            self.assertEqual(p.sample('mock-smi',path,'preflight')['vram_free_mib'],3000)
            self.assertIn('ram_free_mib',path.read_text())
            run.return_value.stdout='3000, 55\n3000, 55\n'
            with self.assertRaises(p.Safety):
                p.sample('mock-smi',path,'preflight')

    def test_server_arguments_preserve_protocol(self):
        for cfg in ('11','auto'):
            args=p.server_arguments(Path('server'),Path('model'),cfg,12345,'dummy')
            def arg(flag): return args[args.index(flag)+1]
            self.assertEqual(arg('-ngl'),cfg)
            self.assertEqual(arg('-b'),'256')
            self.assertEqual(arg('-ub'),'128')
            self.assertEqual(arg('--host'),'127.0.0.1')
            self.assertEqual(arg('--cache-ram'),'0')
            self.assertEqual(arg('--fit'),'on' if cfg=='auto' else 'off')
            self.assertEqual('--fit-target' in args,cfg=='auto')

    def test_noncomparable_metrics_rejected(self):
        p.validate_timings(TIMINGS)
        for field,value in [('predicted_n',63),('cache_n',1),('prompt_n',0),
                            ('predicted_per_second',float('inf')),('prompt_ms',-1),('predicted_ms',0)]:
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                p.validate_timings({**TIMINGS,field:value})

    def test_http_mock_loopback_and_redirect_rejection(self):
        from unittest.mock import MagicMock
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=b'{"status":"ok"}'
        with patch.object(p.urllib.request,'build_opener',return_value=opener):
            self.assertEqual(p.http_json(12345,'dummy','/health'),{'status':'ok'})
        req=opener.open.call_args.args[0]
        self.assertEqual(req.full_url,'http://127.0.0.1:12345/health')
        self.assertEqual(req.get_header('Authorization'),'Bearer dummy')
        with self.assertRaises(RuntimeError):
            p.NoRedirect().redirect_request(None,None,302,'',{},'https://example.invalid')

    def test_http_rejects_oversize(self):
        from unittest.mock import MagicMock
        opener=MagicMock(); opener.open.return_value.__enter__.return_value.read.return_value=b'abcde'
        with patch.object(p,'MAX_RESPONSE_BYTES',4), patch.object(p.urllib.request,'build_opener',return_value=opener):
            with self.assertRaises(RuntimeError): p.http_json(12345,'dummy','/health')

    def test_bounded_request_checks_guard_on_completed_mock(self):
        guard=Mock()
        self.assertEqual(p.bounded_request(lambda: {'done':True},guard,'fixture',5),{'done':True})
        guard.assert_called_with('fixture')

    def test_bounded_request_deadline_without_network(self):
        guard=Mock()
        with patch.object(p.threading,'Thread'), patch.object(p.time,'monotonic',side_effect=[0,6]):
            with self.assertRaises(p.Safety):
                p.bounded_request(lambda: None,guard,'fixture',5)
        guard.assert_called_with('fixture')

    def test_cleanup_terminates_then_kills_if_needed(self):
        proc=Mock(); proc.poll.side_effect=[None,0]
        proc.wait.side_effect=[subprocess.TimeoutExpired('fixture',10),0]
        p.stop_server(proc)
        proc.terminate.assert_called_once(); proc.kill.assert_called_once()

    def test_unsupported_platform_no_process(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p,'supported_platform',return_value=False), \
             patch.object(p.subprocess,'Popen') as launch:
            with self.assertRaises(RuntimeError): p.main(options(Path(tmp)))
            launch.assert_not_called()

    def test_hash_mismatch_does_not_launch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p,'supported_platform',return_value=True), \
             patch.object(p.subprocess,'Popen') as launch, contextlib.redirect_stdout(io.StringIO()):
            opts=options(Path(tmp),expected=[('model','0'*64)])
            self.assertEqual(p.main(opts),1)
            self.assertEqual(json.loads((opts.out/'summary.json').read_text())['status'],'FAILED')
            launch.assert_not_called()

    def test_existing_output_refused(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(p,'supported_platform',return_value=True), \
             patch.object(p.subprocess,'Popen') as launch:
            opts=options(Path(tmp)); opts.out.mkdir(); marker=opts.out/'marker'; marker.write_text('keep')
            with self.assertRaises(FileExistsError): p.main(opts)
            self.assertEqual(marker.read_text(),'keep'); launch.assert_not_called()

    def _mock_run(self, root, fail=None):
        opts=options(root)
        processes=[]; completions=[]
        def launch(args, **kwargs):
            cfg=args[args.index('-ngl')+1]
            reported=99 if fail=='mismatch' else (11 if cfg=='auto' else int(cfg))
            kwargs['stderr'].write(f'offloaded {reported}/33 layers to GPU\n'.encode())
            kwargs['stderr'].write(args[args.index('--api-key')+1].encode()+b'\n')
            process=Mock(); process.poll.return_value=None
            process.terminate.side_effect=lambda: setattr(process.poll,'return_value',0)
            processes.append(process); return process
        def http(port,key,path,body=None,timeout=3):
            if path=='/health': return {'status':'ok'}
            if path=='/props': return {'fixture':True}
            completions.append(body)
            if fail=='safety': raise p.Safety('mocked resource stop')
            return {'content':'fixture','timings':TIMINGS}
        def sample(smi,path,phase):
            if fail=='preflight': raise p.Safety('mocked preflight stop')
            return {'ram_free_mib':9000,'vram_free_mib':3000,'gpu_temperature_c':55}
        help_result=Mock(returncode=0,stdout='--fit --cache-ram --api-key --verbose --fit-target',stderr='')
        with contextlib.ExitStack() as stack:
            for obj,name,kwargs in [
                (p,'supported_platform',dict(return_value=True)),
                (p,'inventory',dict(return_value={'tensor_count':1})),
                (p.shutil,'which',dict(return_value='mock-smi')),
                (p.subprocess,'run',dict(return_value=help_result)),
                (p.subprocess,'Popen',dict(side_effect=launch)),
                (p,'sample',dict(side_effect=sample)),
                (p,'free_port',dict(return_value=12345)),
                (p,'http_json',dict(side_effect=http)),
                (p,'bounded_request',dict(side_effect=lambda call,guard,phase,limit: (guard(phase),call())[1])),
                (p.time,'sleep',dict(return_value=None)),
            ]:
                stack.enter_context(patch.object(obj,name,**kwargs))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            result=p.main(opts)
        summary=json.loads((opts.out/'summary.json').read_text())
        return result,summary,opts,processes,completions

    def test_mock_full_measurement_excludes_first_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,summary,opts,processes,completions=self._mock_run(Path(tmp))
            self.assertEqual(result,0)
            self.assertEqual(len(processes),2)
            self.assertEqual(len(completions),12)
            self.assertEqual([c['prompt'] for c in completions[1:6]],list(p.PROMPTS))
            self.assertTrue(all(len(r['resident'])==5 for r in summary['configs']))
            self.assertTrue(all(r['server_stopped'] for r in summary['configs']))
            self.assertTrue(all(r['reported_gpu_layers']==11 for r in summary['configs']))
            self.assertEqual(json.loads((opts.out/'gguf_inventory.json').read_text())['tensor_count'],1)
            self.assertIn('<redacted>',(opts.out/'ngl_11'/'stderr.log').read_text())
            for process in processes: process.terminate.assert_called_once()

    def test_mock_preflight_stop_never_launches(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,summary,_,processes,completions=self._mock_run(Path(tmp),'preflight')
            self.assertEqual(result,1); self.assertEqual(processes,[]); self.assertEqual(completions,[])
            self.assertEqual(summary['configs'][0]['status'],'SAFETY_STOP')

    def test_mock_safety_stop_cleans_owned_process_and_no_next_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,summary,_,processes,_=self._mock_run(Path(tmp),'safety')
            self.assertEqual(result,1); self.assertEqual(len(processes),1)
            self.assertEqual(summary['configs'][0]['status'],'SAFETY_STOP')
            self.assertTrue(summary['configs'][0]['server_stopped'])
            processes[0].terminate.assert_called_once()

    def test_mock_explicit_placement_mismatch_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,summary,_,processes,_=self._mock_run(Path(tmp),'mismatch')
            self.assertEqual(result,1); self.assertEqual(len(processes),1)
            self.assertEqual(summary['configs'][0]['status'],'FAILED')
            self.assertTrue(summary['configs'][0]['server_stopped'])
