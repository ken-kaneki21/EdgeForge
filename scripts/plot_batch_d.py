"""Render the Batch D audited aggregate; no inference."""
import argparse,json,sys,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from edgeforge.visualization.svg import panel,render

def chart(a):
    p=a['P2']; b=a['P1']; h=a['hardware_card']; lo,hi=p['ci95']
    xml=render('Batch D: decode latency saved by GPU placement', [panel('Layers 19–21: milliseconds saved per token',[('Bandwidth model (measured inputs)',p['predicted_ms'],None,None),('Measured, model locked in RAM',p['measured_ms'],lo,hi)],' ms',14)])
    root=ET.fromstring(xml); ns='{http://www.w3.org/2000/svg}'; ET.register_namespace('',ns[1:-1]); height=int(root.attrib['height']); root.set('height',str(height+140));root.set('viewBox',f'0 0 1000 {height+140}'); root.insert(1,ET.Element(ns+'desc'));root[1].text='Measured saving and paired confidence interval versus independent bandwidth prediction. Lock requested and no warnings; lock coverage not certified.'; root.find(ns+'rect').set('height',str(height+140))
    lines=[f'Unexplained ≈ {p["residual_ms"]:.1f} ms; 95% CI for measured saving {lo:.2f}–{hi:.2f} ms/token.',f'{h["cpu"]}; {h["ram"]}; theoretical RAM ceiling {h["ram_peak_GB_s"]:g} GB/s.',f'{h["gpu"]}; GPU specification {h["gpu_spec_bandwidth_GB_s"][0]} or {h["gpu_spec_bandwidth_GB_s"][1]} GB/s; memory type unverified.',f'{h["os"]}; {h["runtime"]}; {h["storage"]}.',f'Effective bandwidth: CPU {b["cpu_median_GB_s"]:.1f} GB/s, GPU {b["gpu_median_GB_s"]:.1f} GB/s (payload estimates).',f'{p["valid_pairs"]} matched {p["tokens_per_trial"]}-token pairs; 95% paired bootstrap CI; cross-session inputs.']
    for i,line in enumerate(lines): ET.SubElement(root,ns+'text',{'x':'28','y':str(height+10+i*19),'font-size':'13','font-family':'system-ui, sans-serif','fill':'#334155'}).text=line
    return ET.tostring(root,encoding='unicode',short_empty_elements=True)+'\n'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'docs/assets/batch_d.svg');a=p.parse_args();a.out.write_bytes(chart(json.loads((ROOT/'examples/batch_d_aggregate.json').read_text(encoding='utf-8'))).encode('utf-8'))
