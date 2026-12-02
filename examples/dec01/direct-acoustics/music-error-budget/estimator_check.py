"""Compare independent fits, native-clock forecasts and the score-grid analysis/synthesis identity."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import estimator as model


def check(a,b):
    counts={}
    checks={}
    receipts=['manifest.json',*(f'fold-{i}.json' for i in range(4))]
    weights=[f'weights-{i}.npz' for i in range(4)]
    names=[*model.NAMES,*model.receiver.PROJECTIONS]
    forecasts=[name+'.npz' for name in names]
    for category,files in (('fit_and_master_receipts',receipts),('weight_archives',weights),('prediction_archives',forecasts)):
        for name in files:
            digest=model.digest(a/name)
            model.checked(b/name,digest)
            checks[name]=digest
        counts[category]=len(files)
    manifest=model.read(a/'manifest.json')
    if manifest['protocol_sha256']!=model.PROTOCOL or list(manifest['sources'])!=names:
        raise ValueError('Unregistered source order or protocol')
    for name,r in manifest['sources'].items():
        expected=model.NAMES if name in model.receiver.PROJECTIONS else tuple(x for x in model.NAMES if x!=name)
        if tuple(r['donors'])!=expected or checks[r['file']]!=r['sha256']:
            raise ValueError('Incorrect donor isolation or prediction file')
    # An arbitrary real signal must be exactly represented on the score grid.
    rng=np.random.default_rng(192872)
    errors={}
    for frames in (1,2,50):
        signal=rng.normal(120,2200,frames*model.WIDTH)
        spec=model.analysis(signal)
        norm=np.zeros((len(spec)+1)*model.STEP)
        w=model.WINDOW**2
        norm[:-model.STEP]=np.tile(w[:model.STEP],len(spec))
        norm[model.STEP:]+=np.tile(w[model.STEP:],len(spec))
        peak=float(np.max(np.abs(model.inverse(spec,norm)-signal)))
        if peak>2e-11:
            raise ValueError('Score-grid identity failed')
        errors[frames]=peak
    return dict(protocol_sha256=model.PROTOCOL,estimator_sha256=manifest['code_sha256'],
                original_and_replay_manifest_sha256=checks['manifest.json'],byte_identical=counts,
                all_files_compared_sha256=sha256(json.dumps(checks,sort_keys=True).encode()).hexdigest(),
                training_donor_splits_checked=True,score_grid_identity_max_abs_pcm_units=errors,
                mel_basis_in_low_band_rank=model.U.shape[1],
                fine_projector_max_abs_coarse_inner_product=float(np.max(np.abs(model.BASIS.T@model.FINE))),
                reproduced_prior_heldout_pcm_hashes={k:v['prior_scored_waveform_sha256'] for k,v in manifest['sources'].items()},
                audit_code_sha256=model.digest(Path(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('repeat',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    model.save(args.output,check(args.first,args.repeat))
