"""Plot the received envelope at the independently confirmed native slots."""
import json
import matplotlib.pyplot as plt
import numpy as np
from compare_radio import HERE, records
from measure import BANDS_HZ


def main():
    rec=json.loads((HERE/"paired.json").read_bytes())["member_peer"]["sonification"]
    start,end=rec["native_inclusive"]
    coord,a=records("nov28-long")
    chosen=(coord>=start)&(coord<=end)
    x=(coord[chosen]-start)/50
    levels=a["spectral_levels_q1"][chosen]
    fig,ax=plt.subplots(figsize=(7.7,3.5),layout="constrained")
    for i,(lo,hi) in enumerate(BANDS_HZ):
        ax.step(x,20*np.log10(levels[:,i].astype(float)/levels.max()),where="post",
                lw=1.6,color=("#186a77","#bd5a36","#66539a")[i],label=f"{lo/1000:.2f}–{hi/1000:.2f} kHz")
    ax.legend(ncol=3,frameon=False,loc="lower center",bbox_to_anchor=(.5,1))
    ax.set(xlabel="Time from first shared slot (seconds)",ylabel="Level (dB relative to common peak)",
           xlim=(0,len(x)/50))
    ax.spines[["right","top"]].set_visible(False)
    ax.grid(axis="y",alpha=.2)
    fig.savefig(HERE/"received-envelope.png",dpi=155)
    plt.close(fig)


if __name__=="__main__":
    main()
