"""Deterministic, standard-library-only aggregate charts."""
import math
import xml.etree.ElementTree as ET

NS = 'http://www.w3.org/2000/svg'

def wilson(k, n):
    if not isinstance(k, int) or not isinstance(n, int) or not 0 <= k <= n:
        raise ValueError('invalid binomial counts')
    if n == 0:
        return None
    z = 1.959963984540054
    p = k/n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n))/den
    err = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return max(0, mid-err), min(1, mid+err)

def finite(x):
    if type(x) not in (int,float) or not math.isfinite(x) or x < 0:
        raise ValueError('invalid nonnegative metric')
    return float(x)

def nice_scale(value):
    """Round the axis ceiling to five equal, readable intervals."""
    step = value / 5
    magnitude = 10 ** math.floor(math.log10(step))
    return 5 * next(k * magnitude for k in (1, 2, 2.5, 5, 10) if k * magnitude >= step)

def panel(title, rows, unit, maximum=None):
    """rows are (label, value or None, low or None, high or None)."""
    if not rows:
        raise ValueError('empty panel')
    vals = []
    for label, val, lo, hi in rows:
        if val is None:
            if lo is not None or hi is not None:
                raise ValueError('interval without measurement')
            continue
        v = finite(val); vals.append(v)
        if (lo is None) != (hi is None):
            raise ValueError('incomplete interval')
        if lo is not None:
            l,h = finite(lo), finite(hi)
            # Wilson intervals for boundary counts may have a tiny rounding error.
            if l > v+1e-10 or h < v-1e-10 or l > h:
                raise ValueError('interval excludes point')
            vals.append(h)
    scale = finite(maximum) if maximum is not None else nice_scale(max(vals+[1])*1.05)
    if scale <= 0 or any(x > scale+1e-10 for x in vals):
        raise ValueError('axis excludes data')
    return title, rows, unit, scale

def render(title, panels, note=''):
    if not panels:
        raise ValueError('no panels')
    width = 1000
    height = 95 + sum(85+40*len(p[1]) for p in panels) + (45 if note else 0)
    root=ET.Element('svg',{'xmlns':NS,'width':str(width),'height':str(height),'viewBox':f'0 0 {width} {height}','role':'img','aria-label':title})
    def el(tag,attrs,txt=None):
        node=ET.SubElement(root,tag,{k:str(v) for k,v in attrs.items()})
        node.text=txt
        return node
    def text(x,y,s,size=14,color='#334155',weight='normal'):
        el('text',{'x':x,'y':y,'fill':color,'font-family':'system-ui, sans-serif','font-size':size,'font-weight':weight},s)
    el('title',{},title);el('rect',{'width':width,'height':height,'fill':'#ffffff'})
    text(28,39,title,24,'#172554','bold')
    y=80; x0=270; span=580
    for name,rows,unit,scale in panels:
        text(28,y,name,18,'#172554','bold');y+=26
        divisions = 4 if unit == "%" else 5
        for tick in range(divisions+1):
            x=x0+span*tick/divisions
            el('line',{'x1':x,'x2':x,'y1':y,'y2':y+40*len(rows),'stroke':'#e2e8f0'})
            text(x-9,y+40*len(rows)+20,f'{scale*tick/divisions:g}',11)
        for label,v,lo,hi in rows:
            yy=y+20
            text(28,yy+5,str(label),13)
            if v is None:
                text(x0+10,yy+5,'unavailable',13,'#64748b')
            else:
                xx=x0+span*v/scale
                el('rect',{'x':x0,'y':yy-10,'width':max(0,xx-x0),'height':20,'rx':2,'fill':'#137c8b'})
                if lo is not None:
                    a=x0+span*lo/scale;b=x0+span*hi/scale
                    el('line',{'x1':a,'x2':b,'y1':yy,'y2':yy,'stroke':'#111827','stroke-width':2})
                    for e in (a,b):el('line',{'x1':e,'x2':e,'y1':yy-6,'y2':yy+6,'stroke':'#111827','stroke-width':2})
                text(865,yy+5,f'{v:.2f}{unit}',13,'#172554','bold')
            y+=40
        y+=59
    if note:text(28,height-20,note,12,'#64748b')
    return ET.tostring(root,encoding='unicode',short_empty_elements=True)+'\n'

def placement(historical, replication):
    rows=[(x['configuration'],x['median_decode_tps'],x['q1_decode_tps'],x['q3_decode_tps']) for x in historical]
    measured={x['configuration']:x for x in replication.get('configs',[]) if x.get('valid') and x.get('decode_tps')}
    rows2=[]
    for k in ('11','12','13','14','auto'):
        x=measured.get(k,{}).get('decode_tps')
        rows2.append((k,x['median'],x['q1'],x['q3']) if x else (('auto (uncertified)' if k=='auto' else k),None,None,None))
    return render('GPU placement — median decode tokens/s',[
        panel('Historical Phase 0 (Q1–Q3; +9.73% vs 11)',rows,' t/s'),
        panel('Batch C replication (Q1–Q3; valid observations only)',rows2,' t/s')],
        'Whiskers are interquartile ranges, not confidence intervals. Historical results are not new measurements.')

def batch_c(aggregate):
    panels=[]
    for scope in ('gsm8k','arc','combined'):
        acc=[];rate=[];decode=[]
        for k in 'ABC':
            c=aggregate.get('configs',{}).get(k,{})
            s=c.get('combined',{}) if scope=='combined' else c.get('datasets',{}).get(scope,{})
            n=s.get('attempted',0); correct=s.get('correct',0)
            ci=wilson(correct,n)
            label=f'{k} ({n}/{s.get("scheduled",200 if scope=="combined" else 100)})'
            acc.append((label,100*correct/n,100*ci[0],100*ci[1]) if n else (label,None,None,None))
            rate.append((label,s.get('correct_per_resident_hour') if n else None,None,None))
            q=s.get('decode_tps') if n else None
            decode.append((label,q['median'],q['q1'],q['q3']) if q else (label,None,None,None))
        panels.extend([panel(scope+' — strict accuracy (Wilson 95% CI)',acc,'%',100),panel(scope+' — correct / resident hour',rate,''),panel(scope+' — median decode TPS (Q1–Q3)',decode,' t/s')])
    return render('Batch C v1.3 — observed workload metrics',panels,'Partial coverage is descriptive. B is a cross-session composite control. Missing data are unavailable.')


def headline(aggregate):
    """Complete A/C combined results; ratio CI is not a per-arm rate CI."""
    rate=[]; acc=[]
    for k,label in [('A','A - 9B / 14 layers'),('C','C - 4B / 33 layers')]:
        s=aggregate['configs'][k]['combined']
        n=s['attempted']; correct=s['correct']; ci=wilson(correct,n)
        if n != 200: raise ValueError('headline requires complete coverage')
        rate.append((label,s['correct_per_resident_hour'],None,None))
        acc.append((label,100*correct/n,100*ci[0],100*ci[1]))
    p=aggregate['primary']; lo,hi=p['rate_ratio_ci95']
    if p['status']!='PASS' or p['matched_items']!=200: raise ValueError('headline requires matched primary result')
    delta=p['accuracy_difference']*100; dlow,dhigh=(v*100 for v in p['paired_accuracy_ci95'])
    note=f'Accuracy difference: {delta:+g} pp; paired 95% CI {dlow:+g} to {dhigh:+g} pp. Not a quality certification.'
    return render('4B vs 9B: 200 matched tasks on one host',[
        panel(f'Correct / resident hour: {p["rate_ratio"]:.2f}x (paired 95% CI {lo:.2f}-{hi:.2f}x)',rate,''),
        panel('Strict accuracy (Wilson 95% CI)',acc,'%',100)],
        note)
