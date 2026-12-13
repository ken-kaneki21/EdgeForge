"""Read-only little-endian GGUF v3 directory inventory (no inference)."""
import argparse, collections, json, math, re, struct
from pathlib import Path
TYPES={0:('F32',1,4),1:('F16',1,2),2:('Q4_0',32,18),3:('Q4_1',32,20),6:('Q5_0',32,22),7:('Q5_1',32,24),8:('Q8_0',32,34),10:('Q2_K',256,84),11:('Q3_K',256,110),12:('Q4_K',256,144),13:('Q5_K',256,176),14:('Q6_K',256,210),15:('Q8_K',256,292),30:('BF16',1,2)}
FMT={0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}

def inventory(p):
    size=p.stat().st_size
    with p.open('rb') as f:
        def read(n):
            if n<0 or n>size-f.tell(): raise ValueError('GGUF truncated')
            b=f.read(n)
            if len(b)!=n: raise ValueError('GGUF short read')
            return b
        def num(k): return struct.unpack('<'+k,read(struct.calcsize('<'+k)))[0]
        def string(keep=True):
            n=num('Q')
            if n>size-f.tell(): raise ValueError('invalid string size')
            if keep:
                if n>16*1024*1024: raise ValueError('oversize metadata string')
                return read(n).decode('utf-8',errors='replace')
            f.seek(n,1)
        def value(t):
            if t in FMT: return num(FMT[t])
            if t==8: return string()
            if t==9:
                et,n=num('I'),num('Q')
                if n>10_000_000: raise ValueError('oversize array')
                if et==8:
                    for _ in range(n): string(False)
                elif et in FMT:
                    length=n*struct.calcsize('<'+FMT[et])
                    if length>size-f.tell(): raise ValueError('truncated array')
                    f.seek(length,1)
                else: raise ValueError('unsupported array type '+str(et))
                return {'array_type':et,'count':n,'values_omitted':True}
            raise ValueError('unknown GGUF value type '+str(t))
        if read(4)!=b'GGUF' or num('I')!=3: raise ValueError('only little-endian GGUF v3 supported')
        nt,nm=num('Q'),num('Q')
        if not 0<nt<100000 or nm>100000: raise ValueError('invalid header counts')
        meta={}
        for _ in range(nm):
            k=string(); meta[k]=value(num('I'))
        rows=[]
        for _ in range(nt):
            name=string(); nd=num('I')
            if not 1<=nd<=4: raise ValueError('invalid tensor rank')
            dims=[num('Q') for _ in range(nd)]; t=num('I'); offset=num('Q')
            if min(dims)<1: raise ValueError('invalid tensor dimension')
            count=math.prod(dims); typ,block,bs=TYPES.get(t,('UNKNOWN_'+str(t),None,None))
            if block and dims[0]%block: raise ValueError('unaligned quantized row')
            m=re.match(r'blk\.(\d+)\.',name)
            rows.append(dict(name=name,dims=dims,type_id=t,type=typ,offset=offset,elements=count,payload_bytes=count//block*bs if block else None,group=m.group(1) if m else 'non_block'))
        align=meta.get('general.alignment',32)
        if not isinstance(align,int) or align<=0 or align&(align-1): raise ValueError('invalid alignment')
        start=(f.tell()+align-1)//align*align
    rows.sort(key=lambda x:x['offset'])
    for i,r in enumerate(rows):
        end=rows[i+1]['offset'] if i+1<len(rows) else size-start
        r['allocated_span_bytes']=end-r['offset']
        if r['offset']%align or r['allocated_span_bytes']<=0 or (r['payload_bytes'] is not None and r['payload_bytes']>r['allocated_span_bytes']): raise ValueError('invalid tensor span: '+r['name'])
    by=collections.defaultdict(lambda:{'tensors':0,'elements':0,'known_payload_bytes':0,'allocated_span_bytes':0})
    for r in rows:
        for k in ['type:'+r['type'],'group:'+r['group']]:
            a=by[k]; a['tensors']+=1; a['elements']+=r['elements']; a['known_payload_bytes']+=r['payload_bytes'] or 0; a['allocated_span_bytes']+=r['allocated_span_bytes']
    return {'file_bytes':size,'tensor_data_offset':start,'tensor_count':nt,'metadata':meta,'unknown_type_count':sum(r['payload_bytes'] is None for r in rows),'aggregates':dict(by),'tensors':rows}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path,help='Explicit local GGUF path')
    args=p.parse_args()
    print(json.dumps(inventory(args.model),indent=2,allow_nan=False))
