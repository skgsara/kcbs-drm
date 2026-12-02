"""Repeat the eight-speaker fit and all projection-only waveforms, then compare bytes."""
import json
from pathlib import Path
from threadpoolctl import threadpool_limits
import study


def run():
    first=study.WORK
    with (first/'out/seal.json').open() as f:
        recorded=json.load(f)
    repeat=first/'replay'
    repeat.mkdir()
    (repeat/'prepared').symlink_to(first/'prepared', target_is_directory=True)
    study.WORK=repeat
    study.train()
    if study.digest(first/'weights.npz')!=study.digest(repeat/'weights.npz'):
        raise ValueError('Donor-only model differs in replay')
    study.forecast()
    result=json.loads((repeat/'out/seal.json').read_text())
    if result!=recorded:
        raise ValueError('Model or projections produced differing waveforms')
    for n,row in recorded['sources'].items():
        for arm,info in row['arms'].items():
            for parent in (first,repeat):
                study.checked(parent/'out'/n/(arm+'.wav'),info['sha256'])
    study.save(first/'replay.json',dict(model_sha256=study.digest(repeat/'weights.npz'),
               seal_sha256=study.digest(repeat/'out/seal.json'),identical_receipts=True,
               signed_wave_files=4*len(result['sources'])))
if __name__=='__main__':
    with threadpool_limits(limits=1):run()
