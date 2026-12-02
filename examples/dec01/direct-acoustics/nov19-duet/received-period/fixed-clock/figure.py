"""Plot every registered broadband envelope from the held-out six-second duet."""
from pathlib import Path
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from study import WORK, checked, read


def main():
    panel=WORK/'fixed-clock'
    row=read(panel/'queries.json')['sources']['170940']
    ref=read(WORK/'references.json')['sources']['170940']
    source=read(panel/'result.json')['results']['170940']
    assert source['fixed_pass'] and source['timed_rhythm']
    with np.load(checked(panel/'170940/query.npz',row['query_sha256'])) as q:
        receive=q['rhythm'].copy();good=q['valid']
    with np.load(checked(WORK/'reference'/ref['file'],ref['sha256'])) as z:
        at=row['reference_start_word']
        target=z['rhythm'][at:at+len(good)].copy()
    rate=.02*np.arange(len(good))+.01
    names=('80–300 Hz','300–1,500 Hz','1,500–5,000 Hz','Positive attack')
    fig,axes=plt.subplots(4,1,sharex=True,figsize=(8,6.3))
    colors=('#0A5F9A','#B55D22')
    for col,ax in enumerate(axes):
        for signal,label,color in [(target,'Archived performance',colors[1]),(receive,'IQ estimate',colors[0])]:
            v=signal[:,col]
            y=np.full(len(v),np.nan)
            y[good]=(v[good]-v[good].mean())/v[good].std()
            ax.plot(rate,y,linewidth=1,color=color,alpha=.82,label=label)
        r=source['audible']['0']['rhythm_by_band_and_attack'][col]
        ax.set_ylabel(names[col],rotation=0,labelpad=16,ha='right',va='center',fontsize=9)
        ax.text(.99,.89,f'r = {r:.2f}',transform=ax.transAxes,ha='right',va='top',fontsize=8,
                bbox=dict(facecolor='white',alpha=.85,edgecolor='none',pad=1))
        ax.grid(axis='y',linewidth=.4,color='#cfd3d5');ax.margins(x=.005)
        ax.spines[['top','right']].set_visible(False)
    axes[0].legend(ncol=2,frameon=False,loc='upper left',bbox_to_anchor=(0,1.62),fontsize=9)
    axes[-1].set_xlabel('Seconds into the six-second IQ holdout')
    fig.suptitle('Duet dynamics at the predicted performance time',x=.04,ha='left',fontsize=14)
    fig.text(.04,.905,'Each trace is standardized within its 293 context-complete words. The archive starts at 43.96 s.',fontsize=8)
    fig.subplots_adjust(left=.19,right=.98,top=.82,bottom=.09,hspace=.41)
    fig.savefig(HERE/'duet-dynamics.png',dpi=135,metadata={'Software':'Matplotlib'})
    plt.close(fig)


if __name__=='__main__':main()
