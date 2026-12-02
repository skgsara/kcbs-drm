"""Donor-only stock transform, delay and protected-waveform residual check on KCTV flats."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from check import WORK, STOCK, file_map, series, measure
from reader import digest

work=WORK/'speech-overlay/basis-check'
work.mkdir(parents=True,exist_ok=True)
source,pcm,_=file_map('flats')
protected=WORK.parent/'north-korean-narration/baseline/flats/protected.wav'
raw=work/'uncompensated.pcm'
subprocess.run([STOCK,'-q','-no_delay_cmp','32',source,raw],capture_output=True,check=True)
a=np.fromfile(raw,'<i2'); b=np.fromfile(pcm,'<i2')
np.testing.assert_array_equal(a[74:],b[:-74])
assert np.all(b[-74:]==0)
rate,h=wavfile.read(protected)
assert rate==32000 and len(h)==len(b)

basis=np.fromfile(WORK/'basis.f32','<f4').reshape(32,256)[16:]
reference=dct(np.eye(256)[16:32],type=4,norm='ortho',axis=1)
max_error=float(np.max(abs(basis-reference)))
assert max_error<5e-8
impulse=np.zeros(4000); impulse[1000]=1
pulse32=resample_poly(impulse,5,2)
assert np.argmax(abs(pulse32))==2500
assert np.argmax(abs(resample_poly(pulse32,2,5)))==1000
proj=series(source)
mask=proj['band1_signed_pulses'].any(axis=1)
rows=proj['row'][mask]
unit=proj['band1_signed_pulses'][mask]/np.linalg.norm(proj['band1_magnitudes'][mask],axis=1,keepdims=True)

def bands(y):
    trace=resample_poly(y.astype(float),2,5)
    return dct(trace.reshape(-1,256),type=4,norm='ortho',axis=1)[rows,16:32]

target,baseline=bands(b),bands(h)
core=np.zeros(len(b)//640*256)
core.reshape(-1,256)[rows]=unit@basis
up=resample_poly(core,5,2)
record=dict(donor='flats',g192_sha256=digest(source),compensated_stock_sha256=digest(pcm),
            uncompensated_stock_sha256=digest(raw),protected_sha256=digest(protected),
            stock_native_basis_sha256=digest(WORK/'basis.f32'),unit_basis_max_error=max_error,
            native_seconds_per_slot=.02,core_samples_per_slot=256,pcm_samples_per_slot=640,
            encoder_pre_read_samples_at_32k=310,decoder_comp_removed_and_zero_padded_at_32k=74,
            donor_compensated_pcm_matches_uncompensated_shift_all_samples=True,
            resample_impulse_location=[1000,2500,1000],signed_nonzero_donor_slots=len(rows),
            cosine_stock=measure(unit,target,True),cosine_protected=measure(unit,baseline,True),
            cosine_stock_minus_protected=measure(unit,target-baseline,True),
            residual_waveform_global_dot=float(up@(b.astype(float)-h.astype(float))),
            matches_true_up_down_sample_clock=len(up)==len(b))
s=json.dumps(record,indent=2,sort_keys=True)+'\n'
(HERE/'results.json').write_text(s)
(work/'results.json').write_text(s)
