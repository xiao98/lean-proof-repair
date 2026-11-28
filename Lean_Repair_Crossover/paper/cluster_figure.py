"""Show all twelve theorem-level paired differences for each primary intervention."""
import csv
from collections import Counter,defaultdict
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
def main():
    with (ROOT/'results/analysis/paired_results.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['cohort']=='holdout']
    fig,axes=plt.subplots(2,1,figsize=(6.45,2.38),sharex=True)
    colors=['#24716d','#955b2c']
    for ax,cell,title,color in zip(axes,('DP','PD'),('Change selector','Change executor'),colors):
        by_theorem=defaultdict(int)
        for r in rows:by_theorem[r['theorem']]+=int(r[cell])-int(r['PP'])
        counts=Counter(by_theorem.values())
        for gain,n in sorted(counts.items()):
            # Vertically center each column. Every dot represents one whole theorem.
            ys=[i-(n-1)/2 for i in range(n)]
            ax.scatter([gain]*n,ys,s=17,color=color,edgecolors='white',linewidths=.35,zorder=3)
        peak=max(counts.values());ax.set_ylim(-peak/2-.5,peak/2+.5)
        ax.axvline(0,color='#739090',lw=.8,zorder=1)
        ax.set_yticks([]);ax.set_xlim(-4.45,4.45);ax.set_xticks(range(-4,5))
        ax.grid(axis='x',color='#dfe6e6',linewidth=.6)
        ax.set_ylabel(title,rotation=0,ha='right',va='center',labelpad=6,fontsize=9,color='#233f41')
        ax.tick_params(axis='x',labelsize=8,length=0,color='#667878')
        for s in ax.spines.values():s.set_visible(False)
    axes[-1].set_xlabel('Change in successful repairs per theorem (four paired attempts)',fontsize=8.5,labelpad=3)
    fig.subplots_adjust(left=.215,right=.985,top=.96,bottom=.235,hspace=.22)
    fig.savefig(ROOT/'paper/theorem_effects.pdf',metadata={'Title':'Theorem-level paired changes','CreationDate':None})
    plt.close(fig)
if __name__=='__main__':main()
