"""Plot matched Korean erasure curves, with utterance variation and the fixed IQ forecasts."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np


def main(results, dest):
    record=json.loads(results.read_text())
    fig,axes=plt.subplots(1,2,figsize=(8.4,3.7),sharey=True)
    for ax,(name,title) in zip(axes,[('kss','KSS · 32 readings'),('fleurs','Forced-SWB FLEURS · 24 readings')]):
        rows=[v for k,v in record['cohorts'][name].items() if k!='full_programme']
        points=record['loss_percents']
        curves=np.array([r['curve_mean'] for r in rows])
        lo,mid,hi=np.percentile(curves,[25,50,75],axis=0)
        ax.fill_between(points,lo,hi,color='#6699aa',alpha=.25,label='Middle 50% of readings')
        ax.plot(points,mid,'o-',color='#28556b',linewidth=2,label='Median stock decode')
        for arm,c,style in [('source','#707070','--'),('candidate','#b8521c','-')]:
            y=np.median([r['arms'][arm]['estoi'] for r in rows])
            label='Released IQ estimate' if arm=='source' else 'Protected IQ estimate'
            ax.axhline(y,color=c,linestyle=style,linewidth=1.6,label=label)
        ax.axvline(25,color='#666666',linestyle=':',linewidth=.9)
        ax.set_title(title,loc='left',fontsize=10);ax.set_xticks(points)
        ax.set_xlabel('Nominal erased EVS words (%)');ax.grid(axis='y',alpha=.17)
        ax.spines[['top','right']].set_visible(False)
    axes[0].set_ylabel('eSTOI vs complete stock decode')
    axes[0].set_ylim(.06,1.04)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,ncol=2,loc='lower center',frameon=False,fontsize=8)
    fig.tight_layout(rect=[0,.18,1,1]);fig.savefig(dest,dpi=160);plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('results',type=Path);p.add_argument('plot',type=Path)
    a=p.parse_args();main(a.results,a.plot)
