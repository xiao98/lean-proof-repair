"""Draw an exportable point-and-interval figure from the actual paired estimates."""
import argparse
import json
from pathlib import Path


def draw(summary, output, png=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    rows=[('Selector only','S10_minus_S00'),('Executor only','S01_minus_S00'),('Both channels','S11_minus_S00')]
    y=[2,1,0]; values=[]; lows=[]; highs=[]
    for _,key in rows:
        effect=summary['effects'][key]
        values.append(100*effect['mean']);lo,hi=effect['theorem_bootstrap_95'];lows.append(100*lo);highs.append(100*hi)
    plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.right':False,'axes.spines.top':False,
                         'pdf.fonttype':42,'svg.fonttype':'none','font.size':10})
    fig,ax=plt.subplots(figsize=(6.55,1.95));ax.axvline(0,color='#86949b',lw=1,ls='--',zorder=0)
    for yy,point,low,high in zip(y,values,lows,highs):
        ax.plot([low,high],[yy,yy],color='#2a7782',lw=2.1,solid_capstyle='round');ax.scatter(point,yy,s=42,color='#124957',zorder=3)
    extent=max(2,max(abs(x) for x in lows+highs)*1.12)
    ax.set_xlim(-extent,extent);ax.set_ylim(-.5,2.5);ax.set_yticks(y,[v[0] for v in rows]);ax.tick_params(axis='y',length=0,pad=8)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=7,symmetric=True,integer=True));ax.set_xlabel('Change in verification rate (percentage points)',fontsize=9)
    ax.grid(axis='x',alpha=.15);ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color('#aab7bf')
    fig.subplots_adjust(left=.21,right=.98,bottom=.32,top=.95)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output,metadata={'Title':'Paired change in verified proof-repair success'})
    if png:fig.savefig(output.with_suffix('.png'),dpi=210,facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--summary',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--png',action='store_true')
    args=ap.parse_args();draw(json.loads(args.summary.read_text()),args.out,args.png)
