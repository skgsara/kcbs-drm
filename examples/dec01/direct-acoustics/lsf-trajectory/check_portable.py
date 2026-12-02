"""Compare the compact receiver bounds with stock endpoint traces and full public tables."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from prepare import CACHE, HERE, ROOT, digest, inputs, public_words, tables
from evs_lsf_endpoint_bounds import endpoint_bounds, export_endpoint_bounds


def compare(words, mask, coords, exact_study, truth=None):
    low,high,origin=endpoint_bounds(words,mask,coords)
    poisoned=words.copy()
    poisoned[~mask]^=255
    for actual,expected in zip(endpoint_bounds(poisoned,mask,coords),(low,high,origin),strict=True):
        np.testing.assert_array_equal(actual,expected)
    present=origin!=0
    if truth is not None and not np.all((low[present]<=truth[present]) & (truth[present]<=high[present])):
        raise ValueError('stock endpoint lies outside production interval')
    record=dict(frames=int(present.sum()),checked_coordinates=16*int(present.sum()),poison_unchanged=True,
                origin_counts=np.bincount(origin,minlength=4).tolist()[1:])
    if exact_study is not None:
        np.testing.assert_array_equal(origin,exact_study['reason'])
        bounds=exact_study['bounds'][present]
        if not np.all((low[present]<=bounds[:,0]+1e-8) & (bounds[:,2]<=high[present]+1e-8)):
            raise ValueError('portable bound excludes finer research interval')
        added=(high[present]-low[present])-(bounds[:,2]-bounds[:,0])
        record.update(median_width_inflation_hz=float(np.median(added)),mean_width_inflation_hz=float(added.mean()),
                      p95_width_inflation_hz=float(np.quantile(added,.95)),max_width_inflation_hz=float(added.max()),
                      median_total_low_width_hz=float(np.median((high[present]-low[present])[:,:8])),
                      median_total_high_width_hz=float(np.median((high[present]-low[present])[:,8:])))
    return record


def run(directory,output):
    previous=json.loads((directory/'physical.json').read_bytes())
    dev=[]
    for i,r in enumerate(previous['development']):
        stream=CACHE/r['source']/'speech.192'
        if digest(stream)!=r['stream_sha256']:
            raise ValueError('development stream mismatch')
        path=directory/(r['source']+'.npz')
        if digest(path)!=r['archive_sha256']:
            raise ValueError('stock endpoint archive mismatch')
        with np.load(path,allow_pickle=False) as z:
            study={k:z[k] for k in ('bounds','reason')}
            truth,coords=z['truth'],z['coords']
        w,mask=public_words(stream)
        direct=compare(w,mask,coords,study,truth)
        # Full words only occur in local, openly encoded source controls.
        raw=np.fromfile(stream,'<u2').reshape(-1,266)
        full=np.packbits(raw[:,2:]==0x81,axis=1)
        controls={}
        for n,present in enumerate((1.,.95,.8,.5)):
            random=np.random.default_rng([20261203,415,i,n])
            evidence=random.random(full.shape)<present
            gaps=coords+np.cumsum(random.random(len(coords))<.1)
            controls[str(present)]=compare(full,evidence,gaps,None,truth)
        dev.append(dict(source=r['source'],matching_stock_pcm=r['matching_stock_pcm'],direct=direct,
                        arbitrary_mask_with_coordinate_gaps=controls))
    radio={}
    with TemporaryDirectory() as temporary:
        tmp=Path(temporary)
        books=tables(tmp)
        for freq in ('3205','6140'):
            radio[freq]={}
            for assembly,sub in [('primary',''),('diversity','diversity')]:
                path=ROOT/'work/dec02-pitch'/('trajectory-'+freq+'-diversity')/sub/'transport/direct-slots.npz'
                with np.load(path,allow_pickle=False) as z:
                    ticks=z['ticks']
                    words,mask=(z[k].reshape(-1,33) for k in ('direct_octets','direct_octet_mask'))
                coords=(ticks[:,None]*20+np.arange(20)).ravel()
                study=inputs(words,mask,coords,books,False)
                shape=compare(words,mask,coords,study)
                archive=tmp/(freq+'-'+assembly+'.npz')
                meta=export_endpoint_bounds(path,archive)
                lower,upper,origin=endpoint_bounds(words,mask,coords)
                at=origin!=0
                with np.load(archive,allow_pickle=False) as z:
                    np.testing.assert_array_equal(20*z['ticks']+z['slots'],coords[at])
                    np.testing.assert_array_equal(z['mode_octets'],words[at,0])
                    np.testing.assert_array_equal(z['origin'],origin[at])
                    np.testing.assert_array_equal(z['lower_hz'],lower[at])
                    np.testing.assert_array_equal(z['upper_hz'],upper[at])
                assert meta['bounded_coordinates']==shape['checked_coordinates']
                radio[freq][assembly]=dict(projection_sha256=digest(path),archive_sha256=digest(archive),**shape)
    dep=[ROOT/'scripts'/n for n in ('evs_lsf_endpoint_bounds.py','evs_lsf_endpoint_limits.npz','evs_direct_lsf_residual.py')]
    dep+=[HERE/'build_bounds.py',HERE/'check_portable.py']
    with output.open('x') as dest:
        json.dump(dict(development=dev,radio=radio,physical_receipt_sha256=digest(directory/'physical.json'),
                       sha256={str(p.relative_to(ROOT)):digest(p) for p in dep}),dest,indent=2,allow_nan=False)
        dest.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    options=p.parse_args()
    run(options.inputs,options.output)
