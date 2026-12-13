import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from edgeforge.bench import contracts as c
from edgeforge.bench import ingest as i

class Ingestion(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'raw'; self.root.mkdir()
        self.out=Path(self.tmp.name)/'out'
    def write(self,name,body):
        p=self.root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(body); return p
    def run_scan(self): return i.ingest(self.root,self.out)
    def cpu(self,seq=0,ram=4096):
        return {'schema_version':'1.0.0','source':'windows_cpu','sequence':seq,'monotonic_ns':123,'collected_at_utc':'2026-12-08T00:00:00.1234567Z','status':'ok','data':{'available_ram_mib':ram,'cpu_temperature_c':None},'reason':None}
    def lines(self,*objects): return b''.join((json.dumps(x)+'\n').encode() for x in objects)
    def test_idempotency_incremental(self):
        self.write('run/cpu.jsonl',self.lines(self.cpu()))
        a=self.run_scan(); b=self.run_scan(); self.assertEqual(a['counts'],b['counts']); self.assertEqual(b['new'],0); self.assertEqual(b['unchanged'],1)
        self.write('run2/cpu.jsonl',self.lines(self.cpu())); r=self.run_scan(); self.assertEqual(r['new'],1); self.assertEqual(r['counts']['records'],2)
        self.assertEqual(len(list((self.out/'objects').iterdir())),1) # physical bytes dedup, different logical paths retained
    def test_bad_lines(self):
        self.write('cpu.jsonl',self.lines(self.cpu())+b'{broken\n'+self.lines(self.cpu(1,True)))
        r=self.run_scan(); self.assertEqual((r['counts']['lines'],r['counts']['accepted'],r['counts']['rejected']),(3,1,2)); self.assertEqual(r['status'],'REVIEW_REQUIRED')
    def test_identical_duplicate(self):
        self.write('cpu.jsonl',self.lines(self.cpu(),self.cpu())); r=self.run_scan(); self.assertEqual(r['counts']['duplicates'],1); self.assertEqual(r['counts']['records'],1); self.assertEqual(r['status'],'STAGING_COMPLETE')
    def test_conflicting_duplicate(self):
        self.write('cpu.jsonl',self.lines(self.cpu(),self.cpu(ram=100))); r=self.run_scan(); self.assertEqual(r['quarantine_reasons'],{'duplicate_sequence_conflict':1})
    def test_source_mutation(self):
        p=self.write('x.json',b'{"x":1}'); a=self.run_scan(); p.write_bytes(b'{"x":2}'); b=self.run_scan(); self.assertEqual(b['conflicting'],1); self.assertEqual(b['counts']['records'],1); self.assertEqual(len(list((self.out/'objects').iterdir())),2)
    def test_missing_source(self):
        p=self.write('x.json',b'{}'); self.run_scan(); p.unlink(); r=self.run_scan(); self.assertEqual(r['missing_previously_ingested'],['x.json']); self.assertEqual(r['counts']['records'],1)
    def test_manifest_claims_and_binary(self):
        b=b'opaque'; self.write('worker.stdout',b); self.write('artifact_hashes.json',json.dumps([{'file':'worker.stdout','bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}]).encode()); r=self.run_scan(); self.assertEqual(r['manifest_additional_files'],1); self.assertEqual(r['verified_claims'],1); self.assertEqual(r['opaque_files'],1)
    def test_manifest_mismatch(self):
        self.write('x.json',b'{}'); self.write('artifact_hashes.json',json.dumps([{'file':'x.json','bytes':2,'sha256':'0'*64}]).encode()); r=self.run_scan(); self.assertEqual(r['manifest_mismatches'],1); self.assertEqual(r['counts']['files'],1)
    def test_manifest_escape(self):
        self.write('artifact_hashes.json',b'[{"file":"../escape","bytes":0,"sha256":"0000000000000000000000000000000000000000000000000000000000000000"}]'); self.assertTrue(self.run_scan()['manifest_errors'])
    def test_partial_not_promoted(self):
        self.write('x.json',b'{}'); self.assertEqual(i.ingest(self.root,self.out,partial=True)['status'],'REVIEW_REQUIRED')
    def test_transaction_rollback(self):
        p=self.write('cpu.jsonl',self.lines(self.cpu())); self.out.mkdir(); db=i.connect(self.out,self.root.resolve())
        try:
            sha,n,obj=i.bronze(p,self.out)
            with self.assertRaisesRegex(RuntimeError,'injected'): i.stage(db,'cpu.jsonl',sha,n,obj,True)
            self.assertEqual(db.execute('SELECT count(*) FROM files').fetchone()[0],0); self.assertEqual(db.execute('SELECT count(*) FROM resources').fetchone()[0],0)
        finally: db.close()
        self.assertEqual(self.run_scan()['counts']['records'],1)
    def test_bronze_corruption(self):
        self.write('x.json',b'{}'); self.run_scan(); next((self.out/'objects').iterdir()).write_bytes(b'xx')
        with self.assertRaisesRegex(RuntimeError,'integrity'): self.run_scan()
    def test_legacy_gpu(self):
        d=self.cpu(); d['source']='nvidia_smi'; d.pop('data'); d['devices']=[{'device_index':0,'temperature_c':50},{'device_index':1,'temperature_c':None}]; self.write('gpu_probe_early.jsonl',self.lines(d)); r=self.run_scan(); self.assertEqual(r['counts']['resources'],2)
    def test_json_strict(self):
        for value in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":1e999}'):
            with self.assertRaises(ValueError): c.canonical(c.strict_json(value))
    def test_overlap(self):
        with self.assertRaises(ValueError): i.ingest(self.root,self.root/'output')
    def test_safety_missing_time_preserved(self):
        self.write('safety.jsonl',self.lines({'status':'stop','reasons':['x'],'monotonic_ns':10})); self.run_scan(); db=sqlite3.connect(self.out/'state.sqlite')
        try: self.assertEqual(db.execute('SELECT utc,status FROM records').fetchone(),(None,'stop'))
        finally: db.close()
    def test_invalid_source_schema(self):
        d=self.cpu(); d['schema_version']='2.0.0'; self.write('cpu.jsonl',self.lines(d)); self.assertEqual(self.run_scan()['quarantine_reasons'],{'unsupported_event_schema':1})
if __name__=='__main__': unittest.main()
