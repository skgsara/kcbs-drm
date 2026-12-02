"""Create a compact training receipt from the four completed held-out folds."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(work,output):
    ridge_path=work/'ridge/manifest.json'
    ridge=json.loads(ridge_path.read_bytes())
    records=[]
    for f in range(4):
        receipt=work/'models'/f'fold-{f}.json'
        fit=json.loads(receipt.read_text())
        if fit['ridge_manifest_sha256']!=digest(ridge_path) or fit['protocol_sha256']!=digest(HERE/'protocol.md'):
            raise ValueError('fold provenance mismatch')
        if fit['weights_sha256']!=digest(work/'models'/f'fold-{f}-weights.npz'):
            raise ValueError('stored weights do not match their receipt')
        for name,v in fit['predictions'].items():
            if digest(work/'models'/(name+'.npz'))!=v['sha256']:
                raise ValueError('stored bands do not match their receipt')
        if len(fit['training'])!=18 or len(fit['donors'])!=15 or fit['target'] in fit['donors']:
            raise ValueError('incorrect training budget or held-out source')
        records.append(dict(target=fit['target'],training_receipt_sha256=digest(receipt),
              correction_donors={k:v['frames'] for k,v in fit['donors'].items()},weights_sha256=fit['weights_sha256'],
              epochs=fit['training'],gradient_check=fit['gradient_check'],predictions=fit['predictions']))
    paths=['protocol.md','prepare_ridge.py','objective.py','model.py','inputs.py','train.py','record_training.py']
    paths.append('correction_features.py')
    result=dict(ridge_manifest_sha256=digest(ridge_path),ridge_fits=len(ridge['fits']),
                initial_band_arrays=sum(len(f['outputs']) for f in ridge['fits']),
                external_cache_sha256=digest(work/'external/manifest.json'),
                source_sha256={p:digest(HERE/p) for p in paths},folds=records)
    with output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    run(a.work,a.output)
