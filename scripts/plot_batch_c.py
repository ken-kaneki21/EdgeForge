"""Plot measured Batch C aggregates only; no inference or downloads."""
import argparse,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    root=Path(__file__).resolve().parents[1]
    p.add_argument('--input',type=Path,default=root/'examples/batch_c_aggregate.json')
    p.add_argument('--out',type=Path,default=root/'docs/assets/batch_c.png')
    a=p.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    data=json.loads(a.input.read_text(encoding='utf-8'))
    configs=data.get('configs',{})
    if not any(c.get('combined',{}).get('attempted',0) for c in configs.values()):
        raise RuntimeError('No valid Batch C observations; chart blocked')
    fig,axes=plt.subplots(1,2,figsize=(10,4.8))
    for ax,metric,ci,scale,title in [(axes[0],'accuracy','wilson95',100,'Accuracy (%)'),(axes[1],'correct_per_resident_hour','resident_rate_ci95',1,'Correct answers / resident hour')]:
        for i,k in enumerate('ABC'):
            c=configs.get(k,{});s=c.get('combined',{});v=s.get(metric)
            if v is None:
                ax.text(i,.02,'BLOCKED',transform=ax.get_xaxis_transform(),ha='center',fontsize=8);continue
            v*=scale;interval=(s.get(ci) if ci=='wilson95' else c.get(ci))
            yerr=[[max(0,v-interval[0]*scale)],[max(0,interval[1]*scale-v)]] if interval else None
            ax.bar(i,v,width=.62,color='#087f8c' if k=='C' else '#64748b',alpha=1 if c.get('complete') else .48,yerr=yerr,capsize=4)
            ax.annotate(f'{v:.1f}\n{s.get("attempted",0)}/200',xy=(i,v),xytext=(0,6),textcoords='offset points',ha='center',fontsize=9)
        ax.set_xticks(range(3),['9B / 14','9B / 11','4B / safe']);ax.set_title(title,loc='left',weight='bold');ax.set_ylim(bottom=0);ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    axes[0].set_ylim(0,118)
    fig.suptitle('EdgeForge Batch C · one reference laptop',weight='bold')
    fig.text(.5,.035,'Pale bars = incomplete/descriptive; missing = blocked. Accuracy: Wilson 95%; rate: paired-block resampling. Startup excluded from resident rate.',ha='center',fontsize=8)
    fig.subplots_adjust(left=.08,right=.985,top=.83,bottom=.19,wspace=.27)
    a.out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(a.out,dpi=160,bbox_inches='tight',pad_inches=.2);plt.close(fig)

if __name__=='__main__':main()
