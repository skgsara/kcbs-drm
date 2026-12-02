"""Validate the onset-delay forecast on new voices and both AM sidebands after sealing."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tarfile
from zipfile import ZipFile

import numpy as np

from fit import HERE, NEW, PIN, WORK, d, features, new_sources, predict
import validate as previous
from coverage import sideband_check
from read_continuous import AM


def labels():
    manifest=new_sources();gold={}
    with tarfile.open(d.raw.checked(d.CORPUS/'label.tgz',d.LABELS)) as tar, ZipFile(BytesIO(tar.extractfile('label-TextGrid.zip').read())) as archive:
        for who,src in manifest.items():
            stem=src['recording'];pin=sha256(archive.read(stem+'.TextGrid')).hexdigest()
            item=d.read_annotation(archive,who,dict(recording=stem,label_sha256=pin));item['label_sha256']=pin;gold[who]=item
    return gold


def donors(points,gold):
    rng=np.random.default_rng(20261205);false=np.zeros((199,3),int);speakers={};sec=0
    for who,lab in gold.items():
        zones=lab['regions'];secs=float(np.sum(zones[:,1]-zones[:,0]));sec+=secs;ref=lab['onset']
        raw=points[who+'_onset'];hyp=d.masked(raw,zones);old=d.masked(points[who+'_old'],zones)
        fixed=d.masked((np.arange(len(raw))+.5)*240/len(raw),zones)
        speakers[who]=dict(label_sha256=lab['label_sha256'],eligible_words=lab['eligible_words'],accepted_words=lab['accepted_words'],
            seconds=secs,matched=previous.measured(ref,hyp,.05),original=previous.measured(ref,old,.05),cadence=previous.measured(ref,fixed,.05))
        for i,offsets in enumerate(previous.local_shifts(rng,240)):
            shift=d.masked(previous.local_rotate(raw,240,offsets),zones);false[i]+=np.array([len(ref),len(shift),len(d.pairs(ref,shift,.05))])
    aggr={k:previous.aggregate([v[k] for v in speakers.values()]) for k in ('matched','original','cadence')}
    median=float(np.median([v['matched']['f1'] for v in speakers.values()]));null=2*false[:,2]/(false[:,0]+false[:,1]);true=aggr['matched']
    return dict(speakers=speakers,pooled=aggr,median_f1=median,valid_seconds=sec,maximum_null=float(np.max(null)),
           null_draws_at_least_matched=int(np.sum(null>=true['f1'])),null_f1=null.tolist(),
           passed=bool(true['reference']>=2000 and sec>=200 and median>=.55 and true['f1']>np.max(null)))


def run():
    d.raw.checked(HERE/'protocol.md',PIN)
    seal=d.strong.read(WORK/'seal.json')
    if seal['code']!=d.raw.digest(HERE/'fit.py') or seal['protocol']!=PIN:raise ValueError('Different predictor')
    fit=d.strong.read(d.raw.checked(WORK/'fit.json',seal['fit'])); c=fit['winner']
    with np.load(d.raw.checked(WORK/'events.npz',seal['events']),allow_pickle=False) as z:points={k:z[k] for k in z.files}
    donor=donors(points,labels())
    am=np.load(d.raw.checked(AM,d.raw.AM),allow_pickle=False); upper,lower,err=sideband_check(am)
    side={}
    for name,x in [('upper',upper),('lower',lower)]:
        f=features(d.envelope(x,12000));on=predict(f,c['kind'],c['value'],fit['model'],len(x)/12000)
        side[name]=dict(nucleus=f['nuc']+5.28546875,onset=on+5.28546875)
    np.savez_compressed(WORK/'sideband-events.npz',**{n+'_'+k:v for n,types in side.items() for k,v in types.items()})
    # Reuse the exact prior panel/circular-shift scorer. Verify its unchanged nucleus calculation end to end.
    previous_result=d.strong.read(d.WORK/'results.json')
    donors_for_radio=dict(pooled={'nucleus':previous_result['held']['pooled']['nucleus'],'onset':{'passed':donor['passed']}})
    radio=previous.broadcast(points,side,donors_for_radio)
    if radio['nucleus']!=previous_result['radio']['nucleus']:raise ValueError('Frozen radio nuclei or scoring changed')
    d.strong.save(WORK/'results.json',dict(protocol=PIN,code=d.raw.digest(Path(__file__)),seal=d.raw.digest(WORK/'seal.json'),
               predictor=seal['code'],settings=c,sideband_events=d.raw.digest(WORK/'sideband-events.npz'),
               sideband_reconstruction_maximum_error=err,previous_scorer=d.raw.digest(previous.__file__ and Path(previous.__file__)),
               held=donor,radio=radio['onset']))


if __name__=='__main__':run()
