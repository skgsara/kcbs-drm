"""Select one global strength on seven complete, source-excluded public recordings."""
import argparse
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import common as c
import forecast as fixed
import model

PROTOCOL = '56dea755ea77b5519f2992af3aa00038c94c5882a27cfe3edb3f207bf8f3c2df'
SOURCES = '9a9c5e675345bc1ff3e3abf91cc53a57f7c84ccac340686257cd7724484f6392'
DONOR_SEAL = '0b60dc60009197e9dd9d34fda6c8e3250a5abdc310ac387b0725f3abcb4896e2'
MODEL_SEAL = '9f040d4d95b372b09ae737a56600706b78a49980c83b450da141893837a84752'
OUT = c.WORK/'calibration'
STRENGTHS = (.25,.45,.65,.85,1.05,1.25,1.45)


def register():
    c.registrations()
    c.checked(HERE/'protocol.md',PROTOCOL)
    c.checked(HERE/'fresh-sources.json',SOURCES)
    return c.read(c.checked(c.WORK/'donors/manifest.json',DONOR_SEAL))['sources']


def controls(words,coords,bands,weights):
    prior = c.old.receiver.synthesize(bands,coords)
    existing = np.log1p(np.abs(c.old.analysis(prior.ravel()))[1::2,1:160]) @ c.old.COARSE
    cat, dense = model.features(words)
    predicted = model.predict(cat,dense,weights)
    increment = np.clip(predicted-existing,-np.log(4.),np.log(4.)) @ c.old.COARSE
    return prior, increment


def internal(name,record,arrays,output):
    donors = [key for key in c.ALL if key != name]
    fit = model.fit(arrays,donors)
    path = output/(name+'.npz')
    with path.open('xb') as handle:
        np.savez_compressed(handle,**fit)
    # The three previously evaluated A1 fits must also reproduce the parent's exact model.
    if name in c.A1:
        old_fit = c.read(c.checked(c.WORK/'models/manifest.json',MODEL_SEAL))['fits']
        c.checked(path,old_fit[f'{c.A1.index(name)}-candidate']['sha256'])
    with np.load(c.checked(c.WORK/'donors'/record['file'],record['sha256']),allow_pickle=False) as data:
        words, stock = data['words'], data['stock']
    coords = np.arange(len(words),dtype=np.int64)
    if name in c.A1:
        original_coordinates,original_words,bands,_,_,_ = fixed.input_for(name)
        np.testing.assert_array_equal(original_coordinates,coords)
        np.testing.assert_array_equal(original_words,words)
    else:
        bands = c.released._predict_bands(words,c.released.load_model())[1]
    prior, increment = controls(words,coords,bands,fit)
    estimates = {str(v):v*increment for v in STRENGTHS}
    active = np.mean((stock.astype(float)/32768.)**2,axis=1)>1.e-6
    magnitude = lambda pcm: 20*np.log10(1 + np.abs(np.fft.rfft(pcm.astype(np.float32)*np.hanning(640).astype(np.float32),axis=1))[:,1:160])
    target = magnitude(stock[active])
    rms = np.sqrt(np.mean(stock.astype(float)**2))
    rows = {}
    for key,wave in c.old.run_wave(prior,estimates):
        q = np.rint(wave)
        num = int(np.count_nonzero((q<-32768)|(q>32767)))
        delivered = np.clip(q,-32768,32767).astype('<i2')
        distance = float(np.sqrt(np.mean((magnitude(delivered[active])-target)**2,axis=1)).mean())
        db = float(20*np.log10(np.sqrt(np.mean(delivered.astype(float)**2))/rms))
        rows[key] = dict(distance_db=distance,level_db=db,clipped_samples=num,clipped_fraction=num/q.size,
                         signed_pcm_sha256=c.raw(delivered))
    return dict(held_out=name, training_donors=donors, weights_sha256=c.digest(path), words=len(words),
                active=int(active.sum()), arms=rows, source_sha256=record['sha256'])


def select(out):
    registered = register()
    arrays = {n:model.training_rows(c.checked(c.WORK/'donors'/r['file'],r['sha256'])) for n,r in registered.items()}
    out.mkdir(parents=True,exist_ok=True)
    table = {}
    for name in c.ALL:
        table[name]=internal(name,registered[name],arrays,out)
        print('Cross-validation completed',name,flush=True)
    eligible, means = [], {}
    for value in STRENGTHS:
        key = str(value)
        means[key]=float(np.mean([table[n]['arms'][key]['distance_db'] for n in c.ALL]))
        acceptable = all(abs(row['arms'][key]['level_db'])<=12 and row['arms'][key]['clipped_fraction'] <= .001+row['arms']['0.65']['clipped_fraction'] for row in table.values())
        if acceptable:
            eligible.append(value)
    if eligible:
        best=min(means[str(v)] for v in eligible)
        choice=min((v for v in eligible if means[str(v)]<=best+.01),key=lambda v:(abs(v-.65),v))
    else:
        choice=.65
    c.save(out/'selection.json',dict(protocol_sha256=PROTOCOL, source_roster_sha256=SOURCES, code_sha256=c.digest(Path(__file__)),
          donor_manifest_sha256=DONOR_SEAL, model_manifest_sha256=MODEL_SEAL, selected_strength=choice, eligible=eligible,
          mean_donor_distance_db=means, guard_failure=not bool(eligible), folds=table))
    print('Donor-only strength',choice,means,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT/'cv')
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        select(args.out)
