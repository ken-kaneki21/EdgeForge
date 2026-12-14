"""Render Batch C aggregate with Wilson CIs and IQR; no inference."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from edgeforge.visualization.svg import headline
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=ROOT/'examples/batch_c_aggregate.json');p.add_argument('--out',type=Path,default=ROOT/'docs/assets/headline.svg');a=p.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(headline(json.loads(a.input.read_text(encoding='utf-8'))),encoding='utf-8',newline='\n')
