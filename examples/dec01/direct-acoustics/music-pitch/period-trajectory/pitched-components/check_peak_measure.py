"""Independent clean-tone positive controls for the published upper-partial score."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np

import partials
import score_partials as score

def sha(path):
    with path.open('rb') as f:return file_digest(f,'sha256').hexdigest()


def main(out):
    notes=np.array([440., 620., 1030.])
    t=np.arange(50*640)/32000.
    def chord(ratio):
        phases=np.arange(3)*.21
        return np.rint(np.sin(2*np.pi*t[:,None]*notes*ratio+phases)@np.array([4500.,3200.,1800.])).astype('<i2')
    actual=chord(1.)
    shifted=chord(2**(2/12))
    hz,amp=partials.peaks(actual)
    mid=hz[4:-4]
    deviation=abs(1200*np.log2(mid/notes))
    assert np.all(np.diff(amp[4:-4],axis=1)<0)
    assert deviation.max()<.1
    # Independently reconstruct frame-center FFT samples with explicit slicing
    # and direct time-domain exponentials instead of the module FFT.
    center=17*640+320
    wave=actual[center-1600:center+1600]*np.hanning(3200)
    bins=np.array([70,88,124,206,400])
    reference=wave@np.exp(-2j*np.pi*np.arange(3200)[:,None]*bins[None,:]/6400)
    ft=partials.spectrum(actual)
    max_error=float(np.max(np.abs(ft[17,bins]-reference)))
    assert max_error<1e-6
    observed=score.measure(dict(base=actual,candidate=actual.copy(),shifted=shifted),actual,stock=actual)
    exact=observed['arms']['candidate']
    lower=observed['arms']['shifted']
    assert exact['peaks']['f1']==1 and exact['peaks']['false_positive']==0
    assert exact['upper_lsd_db']==exact['full_stock_lsd_db']==0
    assert lower['peaks']['f1']<.03
    # No translated pitch grid, nearest integer rounding, or one output reused
    # twice. 60 cents is within a semitone but outside this registered tolerance.
    two=np.array([[440.,448.,0.],[880.,0.,0.]])
    one=np.array([[444.,0.,0.],[880*2**(60/1200),0.,0.]])
    pairs=score.peak_counts(two,one)
    assert np.array_equal(pairs[:,0],[1,0])
    doc=dict(protocol_sha256=score.PROTO,code_sha256=sha(Path(__file__)),model_measure_sha256=sha(Path(partials.__file__)),
             scorer_sha256=sha(Path(score.__file__)),known_tone_frequencies_hz=notes.tolist(),
             interior_rows=len(mid),max_error_cents=float(deviation.max()),explicit_dft_max_complex_error=max_error,
             exact_f1=exact['peaks']['f1'],displaced_two_semitone_f1=lower['peaks']['f1'],
             base_full_lsd=exact['full_stock_lsd_db'],reference_and_output_peaks=exact['peaks']['matches'],
             overlapping_sufficient_candidates_match_once=True)
    with out.open('x') as f:json.dump(doc,f,indent=2);f.write('\n')


if __name__=='__main__':main(Path(sys.argv[1]))
