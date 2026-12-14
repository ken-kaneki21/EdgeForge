"""Render historical placement measurements; no inference."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument('--input', type=Path, default=root/'examples/phase0_aggregate.json')
    parser.add_argument('--out', type=Path, default=root/'docs/assets/placement.png')
    args = parser.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    rows = json.loads(args.input.read_text(encoding='utf-8'))
    med = [r['median_decode_tps'] for r in rows]
    low = [m-r['q1_decode_tps'] for m,r in zip(med,rows)]
    high = [r['q3_decode_tps']-m for m,r in zip(med,rows)]
    fig, ax = plt.subplots(figsize=(9,4.8))
    fig.subplots_adjust(left=.09,right=.985,top=.88,bottom=.19)
    bars = ax.bar([r['configuration'] for r in rows], med, yerr=[low,high], capsize=5,
                  color=['#64748b' if r['configuration']!='14' else '#087f8c' for r in rows], width=.62)
    ax.set_ylim(0,10.6)
    ax.set_ylabel('Median decode tokens / second')
    ax.set_xlabel('Requested GPU layers (auto = 11 actual)')
    ax.set_title('More GPU layers, faster decoding on one GTX 1650',loc='left',weight='bold')
    for bar,m,h in zip(bars,med,high):
        ax.text(bar.get_x()+bar.get_width()/2,m+h+.12,f'{m:.3f}',ha='center',fontsize=10)
    ax.text(.98,.96,'+9.7% vs 11 (historical)',transform=ax.transAxes,ha='right',va='top',color='#087f8c',weight='bold')
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',alpha=.18); ax.set_axisbelow(True)
    fig.text(.5,.035,'Five distinct prompts per configuration · whiskers: Q1–Q3 (inclusive) · historical Phase 0',ha='center',fontsize=9)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.out,dpi=160,bbox_inches='tight',pad_inches=.2)
    plt.close(fig)


if __name__ == '__main__':
    main()
