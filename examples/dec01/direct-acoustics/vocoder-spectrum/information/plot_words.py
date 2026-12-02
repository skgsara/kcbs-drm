"""Plot exact word recall for registered time-aligned and within-mode oracle controls."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
SERIES = [('coarse12','Coarse DCT, 0–11'),('fine12','Fine DCT, 12–99'),
          ('coarse24','Coarse DCT, 0–23'),('fine24','Fine DCT, 24–99'),
          ('low','Mel centers below 1 kHz'),('mid','Mel centers 1–4 kHz'),
          ('high','Mel centers above 4 kHz'),('full','All stock mel channels')]


def draw(data,path):
    fig,axes = plt.subplots(1,2,figsize=(10,4.7),sharey=True,sharex=True,layout='constrained')
    for ax,(cohort,label) in zip(axes,[('kss','KSS · 181 reference words'),('fleurs','FLEURS · 345 reference words')],strict=True):
        arms = data['arms'][cohort]
        y = np.arange(len(SERIES))[::-1]
        good = [100*arms[a]['recall'] for a,_ in SERIES]
        wrong = [100*arms[a+'_shuffle']['recall'] for a,_ in SERIES]
        ax.hlines(y,np.minimum(good,wrong),np.maximum(good,wrong),color='#92a4b3',linewidth=2.4)
        ax.scatter(wrong,y,facecolors='white',edgecolors='#92611e',marker='o',s=52,zorder=3,label='Within-mode shuffle')
        ax.scatter(good,y,color='#276578',marker='D',s=40,zorder=4,label='Correct timing')
        ax.axvline(100*arms['predicted']['recall'],color='#777777',ls='--',lw=1,label='IQ estimate alone')
        ax.set_title(label,fontsize=12,loc='left',pad=9)
        ax.grid(axis='x',alpha=.18)
        ax.set_axisbelow(True)
        ax.spines[['top','right','left']].set_visible(False)
        ax.tick_params(axis='y',length=0)
        ax.set_xlabel('Exact ordered words (%)')
        ax.set_xlim(left=-.8)
    axes[0].set_yticks(y,[b for _,b in SERIES])
    axes[1].legend(loc='lower right',bbox_to_anchor=(1.0,-.43),ncol=2,frameon=False,fontsize=9)
    fig.suptitle('Recognition with fixed IQ-derived phase',x=.015,ha='left',fontsize=15)
    fig.savefig(path,dpi=150,bbox_inches='tight')
    plt.close(fig)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result',type=Path,default=HERE/'result.json')
    p.add_argument('--output',type=Path,default=HERE/'word-recall.png')
    a = p.parse_args()
    draw(json.loads(a.result.read_bytes()),a.output)
