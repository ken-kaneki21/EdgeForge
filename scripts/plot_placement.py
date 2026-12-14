"""Render historical and replication placement aggregates; no inference."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from edgeforge.visualization.svg import placement
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--historical',type=Path,default=ROOT/'examples/phase0_aggregate.json');p.add_argument('--replication',type=Path,default=ROOT/'examples/placement_replication.json');p.add_argument('--out',type=Path,default=ROOT/'docs/assets/placement.svg');a=p.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(placement(json.loads(a.historical.read_text(encoding='utf-8')),json.loads(a.replication.read_text(encoding='utf-8'))),encoding='utf-8',newline='\n')
