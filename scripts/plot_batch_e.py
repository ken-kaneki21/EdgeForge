"""Render the audited Batch E paired differences; no inference."""
import argparse
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LABELS = dict(VQ4="V cache q4_0", VQ8="V cache q8_0", FAOFF="Flash attention off")


def chart(a):
    lo, hi = -8, 8
    x0, x1 = 235, 735
    def x(v):
        if not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError("chart extent excludes data")
        return x0 + (v-lo)*(x1-x0)/(hi-lo)
    root = ET.Element("svg", {"xmlns":"http://www.w3.org/2000/svg", "width":"1000",
        "height":"360", "viewBox":"0 0 1000 360", "role":"img", "aria-labelledby":"title desc"})
    def el(tag, attrs, content=None):
        node = ET.SubElement(root, tag, {k:str(v) for k,v in attrs.items()})
        node.text = content
        return node
    def text(px, py, s, size=14, color="#334155", weight="normal", anchor="start"):
        return el("text", {"x":px,"y":py,"fill":color,"font-family":"system-ui, sans-serif",
            "font-size":size,"font-weight":weight,"text-anchor":anchor}, s)
    el("title", {"id":"title"}, "Batch E: paired accuracy changes")
    el("desc", {"id":"desc"}, "Signed marginal 95% intervals for three candidate configurations versus the reference. All include zero. All non-inferiority tests are inconclusive.")
    el("rect", {"width":1000,"height":360,"fill":"#ffffff"})
    text(28,38,"Batch E: paired accuracy changes",24,"#172554","bold")
    ref=a["accuracy"]["REF"]
    text(28,64,f"Reference: {ref['correct']}/{ref['n']} correct. All three candidates exceeded the KLD limits.")
    text(825,101,"Loss upper bound",13,"#334155","bold","middle")
    for n in range(lo,hi+1,2):
        el("line", {"x1":x(n),"x2":x(n),"y1":111,"y2":256,
            "stroke":"#94a3b8" if n==0 else "#e2e8f0","stroke-width":2 if n==0 else 1})
        text(x(n),276,f"{n:+d}" if n else "0",12,anchor="middle")
    for i,(arm,label) in enumerate(LABELS.items()):
        row=a["paired"][arm]; v=row["delta_pp"]; low,high=row["ci95_pp"]; y=137+i*48
        if not low<=v<=high: raise ValueError("interval excludes point")
        text(28,y+5,label,15,"#172554","bold")
        el("line", {"x1":x(low),"x2":x(high),"y1":y,"y2":y,"stroke":"#137c8b","stroke-width":3})
        for xx in (x(low),x(high)):
            el("line", {"x1":xx,"x2":xx,"y1":y-7,"y2":y+7,"stroke":"#137c8b","stroke-width":2})
        el("circle", {"cx":x(v),"cy":y,"r":6,"fill":"#172554"})
        text(825,y+5,f"{row['ni_loss_upper_pp']:.2f} pp",14,anchor="middle")
        text(930,y+5,row["ni_verdict"],11,"#9a3412","bold","middle")
    text(485,301,"Change in strict accuracy (percentage points); marginal 95% intervals",13,anchor="middle")
    text(28,325,f"All non-inferiority tests INCONCLUSIVE at {a['ni_margin_pp']:g} pp; no significant change after Holm.")
    text(28,346,"One host, one model, one seed; 200 DEV items per arm; shared reference; holdout unused.",12)
    return ET.tostring(root,encoding="unicode",short_empty_elements=True)+"\n"


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=ROOT/"docs/assets/batch_e.svg")
    args=p.parse_args()
    a=json.loads((ROOT/"examples/batch_e_aggregate.json").read_text(encoding="utf-8"))
    args.out.write_bytes(chart(a).encode("utf-8"))
