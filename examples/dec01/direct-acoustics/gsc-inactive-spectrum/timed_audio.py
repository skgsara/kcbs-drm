"""Sonify native 57–76 s IQ-only INACTIVE pulses at a fixed unit level."""
import json
import numpy as np
from scipy.fft import dct
from scipy.io import wavfile

from receive import HERE,WORK,digest

seal=WORK/'sealed.json'
assert digest(seal)=='236b68d71b7dd217858549fc4e61c90ff2ef8b2a798aa4a06cbd20ea895d2ffe'
item=json.loads(seal.read_bytes())['sources']['nov28-cf32']
forecast=WORK/'nov28-cf32.npz'
assert digest(forecast)==item['output_sha256']
with np.load(forecast) as f:
    origin=item['native_origin']
    first=origin+57*50
    local=f['native']-first
    include=(local>=0)&(local<950)&(f['pulse']!=0)&(f['physical_bin']>=112)&(f['physical_bin']<144)
    shape=np.zeros((950,256))
    shape[local[include],f['physical_bin'][include]]=f['pulse'][include]
    n=int(include.sum())
wave=.8*32767*dct(shape,type=4,norm='ortho',axis=1)
assert np.max(abs(wave))<32767 and n==130
path=HERE/'nov28-57-76-signed-innovation.wav'
wavfile.write(path,12800,np.rint(wave).astype('<i2').ravel())
report=dict(native_start=first,source_sha256=item['source_sha256'],source_projection_sha256=item['projection_sha256'],
            seconds=[57,76],rate=12800,samples=wave.size,active_words=n,silent_words=950-n,
            fixed_scale=.8,peak_s16=int(np.max(np.abs(np.rint(wave)))),output_sha256=digest(path),
            inputs='only sealed IQ-derived native words and coordinates; absolute EVS unit shape; no reference level')
(HERE/'timed-audio.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
