"""Offline immutable bronze and transactional staging; no model/network calls."""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import time
import uuid
import subprocess
from pathlib import Path, PurePosixPath
from .contracts import VERSION, METRICS, canonical, strict_json, project

EXTENSIONS={'.json','.jsonl','.log','.txt','.csv'}
MAX_FILE=128*1024*1024
MAX_LINE=2*1024*1024
MAX_DOCUMENT=32*1024*1024
MAX_FILES=100000
EVENT_COLS=('kind','source','sequence','monotonic_ns','utc','status','done','response_characters','thinking_characters','source_schema')

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def reparse(path):
    s=path.lstat()
    return path.is_symlink() or bool(getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024))

def discover(root, all_files=False):
    paths={}
    def onerror(error): raise error
    for directory, dirs, files in os.walk(root,followlinks=False,onerror=onerror):
        for name in dirs:
            if reparse(Path(directory)/name): raise ValueError('reparse_directory:'+name)
        for name in files:
            p=Path(directory)/name
            if reparse(p): raise ValueError('reparse_file:'+name)
            if p.is_file() and (all_files or p.suffix.lower() in EXTENSIONS):
                paths[p.relative_to(root).as_posix()]=p
                if len(paths)>MAX_FILES: raise ValueError('file_limit')
    return dict(sorted(paths.items()))

def safe_claim(base, value):
    if not isinstance(value,str) or '\\' in value or ':' in value: raise ValueError('unsafe_manifest_path')
    p=PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts or not p.parts: raise ValueError('unsafe_manifest_path')
    return (base/p).as_posix()

def claims_for(paths):
    claims={}; conflicts=set(); errors=[]
    for rel,p in paths.items():
        if p.name!='artifact_hashes.json': continue
        try:
            if p.stat().st_size>MAX_DOCUMENT: raise ValueError('manifest_size')
            entries=strict_json(p.read_bytes())
            if not isinstance(entries,list): raise ValueError('manifest_not_list')
            for item in entries:
                dest=safe_claim(PurePosixPath(rel).parent,item['file'])
                sha=item['sha256']; size=item['bytes']
                if not isinstance(sha,str) or len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha) or type(size) is not int or size<0: raise ValueError('invalid_manifest_claim')
                claim=(sha,size)
                if dest in claims and claims[dest]!=claim: conflicts.add(dest)
                claims[dest]=claim
        except (ValueError,KeyError,TypeError,UnicodeError) as e:
            errors.append({'manifest':rel,'error':type(e).__name__+':'+str(e)[:160]})
    return claims,conflicts,errors

def connect(output,root):
    db=sqlite3.connect(output/'state.sqlite',timeout=5)
    db.execute('PRAGMA foreign_keys=ON'); db.execute('PRAGMA synchronous=FULL'); db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,sha256 TEXT NOT NULL,bytes INTEGER NOT NULL,kind TEXT NOT NULL,lines INTEGER NOT NULL,accepted INTEGER NOT NULL,rejected INTEGER NOT NULL,duplicates INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS records(path TEXT NOT NULL REFERENCES files(path),line INTEGER NOT NULL,record_sha256 TEXT NOT NULL,kind TEXT NOT NULL,source TEXT,sequence INTEGER,monotonic_ns INTEGER,utc TEXT,status TEXT,done INTEGER,response_characters INTEGER,thinking_characters INTEGER,source_schema TEXT,payload_json TEXT NOT NULL,PRIMARY KEY(path,line));
    CREATE TABLE IF NOT EXISTS resources(path TEXT NOT NULL,line INTEGER NOT NULL,device_index INTEGER NOT NULL,'''+','.join(m+' REAL' for m in METRICS)+''',details_json TEXT NOT NULL,PRIMARY KEY(path,line,device_index),FOREIGN KEY(path,line) REFERENCES records(path,line));
    CREATE TABLE IF NOT EXISTS duplicates(path TEXT NOT NULL,line INTEGER NOT NULL,original_line INTEGER NOT NULL,PRIMARY KEY(path,line));
    CREATE TABLE IF NOT EXISTS quarantine(path TEXT NOT NULL,sha256 TEXT NOT NULL,line INTEGER NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(path,sha256,line,reason));
    ''')
    with db:
        for key,value in [('schema_version',VERSION),('source_root',str(root)),('contracts_sha256',digest(Path(__file__).with_name('contracts.py'))),('ingest_sha256',digest(Path(__file__)))]:
            old=db.execute('SELECT value FROM meta WHERE key=?',(key,)).fetchone()
            if old and old[0]!=value: raise ValueError('state_identity_mismatch:'+key)
            db.execute('INSERT OR IGNORE INTO meta VALUES(?,?)',(key,value))
    return db

def bronze(source,output):
    before=source.stat()
    if before.st_size>MAX_FILE: raise ValueError('source_file_limit')
    if shutil.disk_usage(output).free < before.st_size+1024**3: raise RuntimeError('insufficient_disk_headroom')
    objects=output/'objects'; objects.mkdir(exist_ok=True)
    h=hashlib.sha256(); n=0
    fd,tmp=tempfile.mkstemp(prefix='.incoming-',dir=objects)
    try:
        with os.fdopen(fd,'wb') as dst, source.open('rb') as src:
            for b in iter(lambda:src.read(1024*1024),b''):
                n+=len(b)
                if n>MAX_FILE: raise ValueError('source_file_limit')
                h.update(b); dst.write(b)
            dst.flush(); os.fsync(dst.fileno())
        after=source.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or n!=before.st_size: raise RuntimeError('source_changed_during_read')
        sha=h.hexdigest(); final=objects/sha
        if final.exists():
            if reparse(final): raise RuntimeError('bronze_reparse_object')
            if final.stat().st_size!=n or digest(final)!=sha: raise RuntimeError('bronze_integrity_failure')
        else: os.replace(tmp,final)
        return sha,n,final
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def input_records(path, suffix):
    if suffix=='.json':
        if path.stat().st_size>MAX_DOCUMENT: yield 1,None,'document_size_limit'
        else: yield 1,path.read_bytes(),None
    elif suffix=='.jsonl':
        with path.open('rb') as f:
            line=0
            while True:
                b=f.readline(MAX_LINE+1)
                if not b: break
                line+=1
                if len(b)>MAX_LINE:
                    while b and not b.endswith(b'\n'): b=f.readline(MAX_LINE+1)
                    yield line,None,'line_size_limit'
                else: yield line,b,None

def stage(db,rel,sha,size,obj,fail_after_records=False):
    suffix=PurePosixPath(rel).suffix.lower()
    with db:
        db.execute('INSERT INTO files VALUES(?,?,?,?,0,0,0,0)',(rel,sha,size,'structured' if suffix in ('.json','.jsonl') else 'opaque'))
        lines=accepted=rejected=duplicates=0; seen={}
        for line,raw,error in input_records(obj,suffix):
            lines+=1
            try:
                if error: raise ValueError(error)
                value=strict_json(raw); payload=canonical(value)
                event,resources=project(rel,value)
                seq=event['sequence']; rh=hashlib.sha256(raw).hexdigest()
                if seq is not None:
                    ph=hashlib.sha256(payload.encode('ascii')).hexdigest()
                    if seq in seen:
                        old_hash,old_line=seen[seq]
                        if old_hash!=ph: raise ValueError('duplicate_sequence_conflict')
                        db.execute('INSERT INTO duplicates VALUES(?,?,?)',(rel,line,old_line)); duplicates+=1; continue
                    seen[seq]=(ph,line)
            except (ValueError,TypeError,OverflowError,RecursionError,UnicodeError) as exc:
                rejected+=1
                db.execute('INSERT INTO quarantine VALUES(?,?,?,?)',(rel,sha,line,str(exc)[:200])); continue
            db.execute('INSERT INTO records VALUES('+','.join('?' for _ in range(14))+')',(rel,line,rh,*(event[k] for k in EVENT_COLS),payload))
            for row in resources:
                db.execute('INSERT INTO resources VALUES('+','.join('?' for _ in range(4+len(METRICS)))+')',(rel,line,row['device_index'],*(row[k] for k in METRICS),row['details_json']))
            accepted+=1
            if fail_after_records: raise RuntimeError('injected_transaction_failure')
        db.execute('UPDATE files SET lines=?,accepted=?,rejected=?,duplicates=? WHERE path=?',(lines,accepted,rejected,duplicates,rel))

def audit(db,output):
    counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('files','records','resources','quarantine','duplicates')}
    lines,accepted,rejected,duplicates=db.execute('SELECT coalesce(sum(lines),0),coalesce(sum(accepted),0),coalesce(sum(rejected),0),coalesce(sum(duplicates),0) FROM files').fetchone()
    if lines!=accepted+rejected+duplicates or accepted!=counts['records'] or duplicates!=counts['duplicates']: raise RuntimeError('record_count_mismatch')
    if db.execute('SELECT 1 FROM files f WHERE f.accepted != (SELECT count(*) FROM records r WHERE r.path=f.path) OR f.duplicates != (SELECT count(*) FROM duplicates d WHERE d.path=f.path) OR f.rejected != (SELECT count(*) FROM quarantine q WHERE q.path=f.path AND q.sha256=f.sha256 AND q.line>0) LIMIT 1').fetchone(): raise RuntimeError('per_file_count_mismatch')
    if db.execute('PRAGMA foreign_key_check').fetchone(): raise RuntimeError('foreign_key_failure')
    # Check every referenced object, not just new inputs.
    for sha,size in db.execute('SELECT DISTINCT sha256,bytes FROM files'):
        p=output/'objects'/sha
        if p.stat().st_size!=size or digest(p)!=sha: raise RuntimeError('bronze_integrity_failure')
    for sha, in db.execute('SELECT DISTINCT sha256 FROM quarantine'):
        if digest(output/'objects'/sha)!=sha: raise RuntimeError('quarantine_object_integrity_failure')
    counts.update(lines=lines,accepted=accepted,rejected=rejected)
    return counts

def ingest(root,output,partial=False):
    start=time.monotonic(); root=root.resolve(strict=True); output=output.resolve()
    if root==output or root in output.parents or output in root.parents: raise ValueError('overlapping_paths')
    output.mkdir(parents=True,exist_ok=True)
    # Exclusive writer lock is OS-backed SQLite, per-source atomic commit. CLI uses outer exclusive file lock below.
    all_paths=discover(root,all_files=True)
    selected={k:p for k,p in all_paths.items() if p.suffix.lower() in EXTENSIONS}
    claims,conflicts,errors=claims_for(selected)
    paths={k:p for k,p in all_paths.items() if k in selected or k in claims}
    initial_stats={k:(p.stat().st_size,p.stat().st_mtime_ns) for k,p in paths.items()}
    db=connect(output,root)
    result=dict(discovered=len(paths),extension_selected=len(selected),manifest_additional_files=len(paths)-len(selected),ignored_unclaimed_nonselected=len(all_paths)-len(paths),new=0,unchanged=0,conflicting=0,manifest_mismatches=0,manifest_errors=errors,manifest_claims=len(claims),manifest_conflicts=sorted(conflicts),missing_claims=sorted(set(claims)-set(paths)),partial=partial)
    try:
        for rel,p in paths.items():
            sha,size,obj=bronze(p,output)
            old=db.execute('SELECT sha256,bytes FROM files WHERE path=?',(rel,)).fetchone()
            reason=None
            if rel in conflicts or (rel in claims and claims[rel]!=(sha,size)):
                reason='manifest_digest_mismatch'; result['manifest_mismatches']+=1
            elif old and old!=(sha,size): reason='immutable_source_changed'; result['conflicting']+=1
            if reason:
                with db: db.execute('INSERT OR IGNORE INTO quarantine VALUES(?,?,0,?)',(rel,sha,reason))
                continue
            if old: result['unchanged']+=1; continue
            stage(db,rel,sha,size,obj); result['new']+=1
        if claims_for(discover(root))!=(claims,conflicts,errors) or set(discover(root,all_files=True))!=set(all_paths): raise RuntimeError('source_inventory_changed_during_scan')
        if any((p.stat().st_size,p.stat().st_mtime_ns)!=initial_stats[k] for k,p in paths.items()): raise RuntimeError('source_metadata_changed_during_scan')
        if result['new']+result['unchanged']+result['conflicting']+result['manifest_mismatches']!=len(paths): raise RuntimeError('file_count_mismatch')
        result['verified_claims']=len(set(claims)&set(paths))-result['manifest_mismatches']
        result['unclaimed_files']=len(set(paths)-set(claims))
        result['missing_previously_ingested']=sorted({r[0] for r in db.execute('SELECT path FROM files')}-set(paths))
        result['counts']=audit(db,output)
        result['opaque_files']=db.execute("SELECT count(*) FROM files WHERE kind='opaque'").fetchone()[0]
        result['event_kinds']=dict(db.execute('SELECT kind,count(*) FROM records GROUP BY kind'))
        result['quarantine_reasons']=dict(db.execute('SELECT reason,count(*) FROM quarantine GROUP BY reason'))
        result['status']='REVIEW_REQUIRED' if partial or result['manifest_mismatches'] or result['conflicting'] or conflicts or errors or result['missing_claims'] or result['missing_previously_ingested'] or result['counts']['quarantine'] else 'STAGING_COMPLETE'
        result['elapsed_seconds']=time.monotonic()-start
        return result
    finally: db.close()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--source',required=True,type=Path); p.add_argument('--output',required=True,type=Path); p.add_argument('--partial',action='store_true'); args=p.parse_args()
    source=args.source.resolve(strict=True); out=args.output.resolve()
    if source==out or source in out.parents or out in source.parents: raise ValueError('overlapping_paths')
    out.mkdir(parents=True,exist_ok=True)
    # Separate SQLite lock DB survives crashes; BEGIN IMMEDIATE serializes complete scans/exports.
    lock=sqlite3.connect(out/'writer.sqlite',timeout=1,isolation_level=None)
    try:
        lock.execute('BEGIN IMMEDIATE')
        report=ingest(source,out,args.partial)
        report['code_sha256']={p.name:digest(p) for p in Path(__file__).parent.glob('*.py')}
        try:
            report['git_sha']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=Path(__file__).resolve().parents[2],stderr=subprocess.DEVNULL,text=True,timeout=5).strip()
        except (OSError,subprocess.SubprocessError): report['git_sha']=None
        receipts=out/'receipts'; receipts.mkdir(exist_ok=True)
        receipt=receipts/(uuid.uuid4().hex+'.json')
        with receipt.open('x',encoding='utf-8') as f:
            json.dump(report,f,indent=2); f.flush(); os.fsync(f.fileno())
        print(json.dumps({**report,'missing_claims':len(report['missing_claims']),'missing_previously_ingested':len(report['missing_previously_ingested']),'receipt':str(receipt)},indent=2))
    finally: lock.close()

if __name__=='__main__': main()
