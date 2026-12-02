"""Plot the frozen donor direction in its native third-octave coordinates."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

here=Path(__file__).resolve().parent
f=json.loads((here/'training.json').read_bytes())
centres=np.array(f['band_centres_hz'])
direction=np.array(f['direction'])
fig,ax=plt.subplots(figsize=(7.5,3.7))
ax.axhline(0,color='#8c9396',linewidth=1)
ax.plot(centres,direction*20/np.log(10),color='#125f71',lw=2.5,marker='o',ms=4)
ax.set_xscale('log')
ax.set_xticks([150,300,600,1200,2400,3810],['150','300','600','1,200','2,400','3,810'])
ax.set_xlabel('Third-octave centre (Hz)')
ax.set_ylabel('Gain for unit scalar (dB)')
ax.set_title('Largest moving low-band error component',loc='left')
ax.grid(axis='y',alpha=.16)
ax.spines[['right','top']].set_visible(False)
fig.tight_layout()
fig.savefig(here/'frequency-direction.png',dpi=150)
