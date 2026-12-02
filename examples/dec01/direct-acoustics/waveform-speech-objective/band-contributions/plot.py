"""Plot signed differences in the eSTOI contributions from the pinned score table."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np


def plot(result, output):
    data = json.loads(result.read_bytes())
    recordings = {**data['authored'],**data['broadcast']['intervals']}
    frequencies = data['nominal_centers_hz']
    shifts = np.array([row['fixed']['waveform_minus_baseline']['by_center'] for row in recordings.values()])
    peak = np.abs(shifts).max()
    fig, ax = plt.subplots(figsize=(10.1,4.95),layout='constrained')
    chart = ax.imshow(shifts,aspect='auto',cmap='RdBu',norm=TwoSlopeNorm(0,-peak,peak),interpolation='none')
    ax.set_yticks(range(len(shifts)),[*data['authored'],'AM 57–76 s','AM 95–114 s'])
    ax.set_xticks(range(15),[f'{round(f)}' for f in frequencies],rotation=35,ha='right')
    ax.set_xlabel('Third-octave center frequency (Hz)')
    ax.set_title('Waveform-trained minus duration-trained eSTOI contribution',loc='left',pad=10)
    for x in (4.5,9.5):
        ax.axvline(x,color='black',linewidth=.8)
    ax.axhline(7.5,color='black',linewidth=1.4)
    fig.colorbar(chart,ax=ax,shrink=.87,pad=.02,label='Change in whole-score eSTOI units')
    fig.savefig(output,dpi=150)
    plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('result',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    plot(args.result,args.output)
