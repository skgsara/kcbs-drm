"""Freeze lower-band signed residue directions from every supplied native direct projection."""
import json
import sys

import numpy as np
from scipy.fft import dct
from scipy.io import wavfile

from build import HERE, OUT, LAYOUT, SIZES, PROTOCOL, digest
from receive import STREAMS
from read import read


def summarize_layout(k,width):
    full = np.memmap(OUT/f'k{k}.i8',dtype=np.int8,mode='r',shape=(2,SIZES[k],16))
    classes = 1<<width
    columns = (2,classes,16)
    mean,power,affine = (np.empty(columns) for _ in range(3))
    fixed = np.zeros(columns,np.int8)
    longest = 0.
    for sign in (0,1):
        empty = full[sign,0].astype(float)/k
        for residue in range(classes):
            vec = full[sign,residue::classes].astype(float)
            assert (abs(vec).sum(axis=1)==k).all()
            unit = vec / np.linalg.norm(vec,axis=1,keepdims=True)
            mean[sign,residue] = unit.mean(axis=0)
            power[sign,residue] = np.square(unit).mean(axis=0)
            # Include the possible stock BER substitute at rank zero in every exact statement.
            difference = unit-empty
            _,directions = np.linalg.eigh(difference.T@difference)
            kernel = np.max(abs(difference@directions),axis=0)<1e-7
            v = directions[:,kernel] @ (directions[:,kernel].T@empty)
            v[abs(v)<1e-7] = 0
            affine[sign,residue] = v
            fixed[sign,residue] = (vec==full[sign,0]).all(axis=0)*full[sign,0]
            violation = max(np.max(abs(unit@v-v@v)),abs(empty@v-v@v))
            assert violation < 1e-6
            longest = max(longest,float(violation))
    return dict(mean=mean,power=power,affine=affine,fixed=fixed),longest


def tables():
    out,record = {},{}
    for start,group,k,sign_pos,width in LAYOUT:
        table,err = summarize_layout(k,width)
        out[start,group] = table
        record[f'{start}-{group}'] = dict(table_sha256=digest(OUT/f'k{k}.i8'),classes=2*(1<<width),
                signed_nonzero_mean_classes=int((np.linalg.norm(table['mean'],axis=-1)>1e-7).sum()),
                certified_shared_nonzero_classes=int((np.linalg.norm(table['affine'],axis=-1)>1e-7).sum()),
                certified_fixed_nonzero_classes=int((table['fixed']!=0).any(axis=-1).sum()),
                max_affine_inner_product_residual=err)
    return out,record


def project(words,known,coords,library):
    layout = read(words,known)
    bits = np.unpackbits(words,axis=1)
    present = np.repeat(known,8,axis=1)
    packed = {}
    for start,group,k,pos,width in LAYOUT:
        target = np.arange(pos-width,pos)
        assert np.all(target//8%3!=1) and pos//8%3!=1
        rows = layout['row'][layout['start']==start]
        rows = rows[present[rows,pos] & present[rows[:,None],target].all(axis=1)]
        lead = bits[rows,pos]
        residue = bits[rows[:,None],target] @ (1<<np.arange(width-1,-1,-1))
        table = library[start,group]
        packed[f'{start}_{group}'] = dict(native=coords[rows],lead=lead,residue=residue.astype(np.int16),
                  mean=table['mean'][lead,residue],power=table['power'][lead,residue],
                  fixed=table['fixed'][lead,residue],affine=table['affine'][lead,residue])
    return packed


def freeze():
    assert digest(HERE/'protocol.md')==PROTOCOL
    library,meta = tables()
    sources = {}
    renders = {}
    for name, folder in STREAMS.items():
        report=json.loads((folder/'report.json').read_bytes())
        desc=report.get('diversity',{}).get('direct_slots') or report['direct_slots']
        projection=folder/desc['file']
        with np.load(projection) as z:
            w,m=z['direct_octets'],z['direct_octet_mask']
            coord=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
        packed=project(w.reshape(-1,33),m.reshape(-1,33),coord,library)
        path=OUT/(name+'.npz')
        np.savez_compressed(path,**{f'{layout}_{k}':v for layout,fields in packed.items() for k,v in fields.items()})
        sources[name]=dict(projection_sha256=digest(projection),archive_sha256=digest(path),origin=int(coord[0]),
                            counts={a:len(f['native']) for a,f in packed.items()})
        if name=='nov28-cf32':
            for a,b in ((57,76),(95,114)):
                wave=np.zeros(((b-a)*50,256))
                for tag,f in packed.items():
                    g=int(tag.split('_')[1])
                    r=f['native']-coord[0]-a*50
                    keep=(r>=0)&(r<len(wave))
                    wave[r[keep],16*g:16*g+16]=f['mean'][keep]
                # One stock mid-frame DCT per word with a fixed common .8FS gain for this unit-prior audition.
                samples=np.rint(.8*32767*dct(wave,type=4,norm='ortho',axis=1))
                assert np.max(abs(samples))<32768
                trial=HERE/f'nov28-{a}-{b}-prior.wav'
                wavfile.write(trial,12800,samples.astype('<i2').ravel())
                renders[trial.name]=dict(sha256=digest(trial),peak=int(abs(samples).max()))
    seal=dict(protocol_sha256=PROTOCOL,freeze_sha256=digest(HERE/'freeze.py'),stock_geometry_sha256=digest(HERE/'geometry.c'),
              stock_class_checks=meta,sources=sources,render=renders)
    (HERE/'sealed.json').write_text(json.dumps(seal,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    freeze()
