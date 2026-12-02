"""Compare runtime packaging to all sealed numerical forecasts without any score references."""
import argparse
import json
from pathlib import Path

import numpy as np

import runtime as rt
from estimate_kcbs_speech import digest,observed


def main(work, output, forecasts, weights):
    export=json.loads((work/'reference/export.json').read_bytes())
    if digest(weights)!=export['model_sha256']:raise ValueError('Exported model differs')
    model=rt.load_model(weights)
    rows={}
    for name,meta in export['observations'].items():
        projection=rt.ROOT/meta['input']
        if digest(projection)!=meta['projection_sha256']:raise ValueError('Changed registered single-IQ projection')
        coords,words=observed(projection)
        first,n=meta['first'],meta['words']
        keep=(coords>=first)&(coords<first+n)
        np.testing.assert_array_equal(coords[keep],np.arange(first,first+n))
        words=words[keep]
        source=forecasts/(name+'.npz')
        if digest(source)!=meta['original_npz_sha256']:raise ValueError('Reference forecast changed')
        with np.load(source, allow_pickle=False) as z:
            frame,seq,support,pcm=(z[k] for k in ('frame','sequence','support','waveform'))
        with np.load(work/'reference'/(name+'.npz'),allow_pickle=False) as z:
            true_x,true_scores=z['x'],z['scores']
        x,s,_=rt.design(words)
        np.testing.assert_array_equal(x,true_x)
        np.testing.assert_array_equal(s,support)
        predicted=np.concatenate([v for _,v,_ in rt.scores(words,model)])
        max_delta=float(abs(predicted-true_scores).max())
        # Only distribution values are rounded (float64 -> float32). An average
        # of positive terms preserves the per-value float32 relative accuracy.
        relative=float(np.max(np.abs(predicted-true_scores)/np.maximum(true_scores,1e-14)))
        if max_delta>1e-7 or relative>1e-6:raise ValueError('Leaf representation changed scores')
        s0,s1,sc=rt.infer(words,model)
        np.testing.assert_array_equal(rt.HZ[s1],frame)
        np.testing.assert_array_equal(rt.HZ[s0],seq)
        np.testing.assert_array_equal(sc,support)
        sound=np.concatenate([a.ravel() for _,a in rt.sonification(s0)])
        np.testing.assert_array_equal(sound,pcm)
        import hashlib
        rows[name]=dict(words=n,max_score_abs_difference=max_delta,max_score_relative_difference=relative,
                        full_design_identical=True,frame_and_sequence_identical=True,support_identical=True,
                        signed_pcm_sha256=hashlib.sha256(sound.tobytes()).hexdigest(),
                        all_signed_samples_identical=True)
    with output.open('x') as f:f.write(json.dumps(dict(export=export,score_comparisons=rows),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--forecasts',type=Path,default=rt.ROOT/'work/dec02-spectrum/music-period-trajectory/forecast')
    p.add_argument('--weights',type=Path,default=rt.HERE/'period-forest.npz')
    a=p.parse_args();main(a.work,a.output,a.forecasts,a.weights)
