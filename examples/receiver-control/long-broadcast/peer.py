"""Join two independently demodulated RF captures at original service counter coordinates."""
from pathlib import Path
import json
import sys

import numpy as np
import soundfile as sf

from verify import FIELD, ROOT, digest, read
from project_evs_group import checked_units, DIRECT_COLUMNS

MEMBER = FIELD/'nov28-3205-long'
PEER = FIELD/'edogawa-6140'
ARCHIVES = {
    'member': ('examples/nov28/member-3205-20min/member-dus.npz',
               '5be01db5e77f42b5b6ddd05fec8d0dee146f48356cdc7d89dd98edc8a04bae5f'),
    'peer': ('examples/nov27/validation/swb-gsc/edogawa-data-units.npz',
             '99461ed346d48900aed781d6af9eb6ebac891af1a0302a85aecdfcf9a81ff7ac'),
}


def load_units(path):
    return {(c,p):unit for c,p,unit in checked_units(path)}


def compare_units(left,right):
    shared=left.keys() & right.keys()
    return dict(left=len(left),right=len(right),shared=len(shared),
                disagreements=sum(left[k]!=right[k] for k in shared))


def receiver(folder,pin):
    out=folder/'receiver'
    report=read(out/'report.json')
    source=Path(report['source'])
    if digest(source)!=pin or report['consumed_sample_pairs']!=sf.info(source).frames:
        raise ValueError('incomplete/different IQ')
    assembly=report['diversity']
    if assembly['status']!='combined':
        raise ValueError('missing receiver assembly')
    units=load_units(out/assembly['transport_directory']/'data_units.npz')
    with np.load(out/assembly['direct_slots']['file'],allow_pickle=False) as d:
        rows,slots=np.nonzero(d['direct_octet_mask'][...,DIRECT_COLUMNS].all(axis=-1))
        coords=d['ticks'][rows].astype(np.int64)*20+slots
        words=d['direct_octets'][rows,slots][:,DIRECT_COLUMNS]
    if len(coords)==0 or (np.diff(coords)<=0).any():
        raise ValueError('empty or unordered word clock')
    return out,report,units,coords,words


def indexed_pcm(out,report,coords,arm):
    path=out/report[arm]['report_file']
    files=read(path)['files']
    samples=np.empty((len(coords),640),dtype=np.int16)
    seen=np.zeros(len(coords),bool)
    for item in files:
        audio=path.parent/item['file']
        if digest(audio)!=item['sha256']:
            raise ValueError('different listening file')
        with sf.SoundFile(audio) as f:
            if f.samplerate!=32000 or f.subtype!='PCM_16' or f.channels!=1:
                raise ValueError('different PCM format')
            origin=item['first_native_tick']*20+item['first_slot']
            for start,n in item['received_ranges']:
                idx=int(np.searchsorted(coords,origin+start))
                if not np.array_equal(coords[idx:idx+n],origin+start+np.arange(n)) or seen[idx:idx+n].any():
                    raise ValueError('receiver playback range differs from word coordinates')
                f.seek(start*640)
                samples[idx:idx+n]=f.read(n*640,dtype='int16').reshape(n,640)
                seen[idx:idx+n]=True
    if not seen.all():
        raise ValueError('missing playback range')
    return samples


def metrics(a,b):
    if not len(a):
        return dict(words=0)
    x=a.astype('f8').ravel()
    y=b.astype('f8').ravel()
    diff=x-y
    return dict(words=len(a),seconds=len(a)/50,identical_samples=int(np.count_nonzero(x==y)),
                samples=len(x),whole_words_identical=int(np.all(a==b,axis=-1).sum()),
                waveform_correlation=float(np.corrcoef(x,y)[0,1]),rms_difference_pcm=float(np.sqrt(np.mean(diff**2))),
                relative_rms_error=float(np.linalg.norm(diff)/np.linalg.norm(x)))


def interior(coords,margin):
    ok=np.zeros(len(coords),bool)
    for run in np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1):
        if len(run)>2*margin:
            ok[run[margin:-margin]]=True
    return ok


def main():
    left=receiver(MEMBER,'bda3f500aaab2032de0e93c493e87650767be1504b29085679cf7082e4b5b952')
    right=receiver(PEER,'e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df')
    archive={}
    for name,(file,pin) in ARCHIVES.items():
        path=ROOT/file
        if digest(path)!=pin:
            raise ValueError('incorrect independent archive')
        units=load_units(path)
        archive[name]={k:compare_units(units,r[2]) for k,r in [('member',left),('peer',right)]}
    coords,i,j=np.intersect1d(left[3],right[3],assume_unique=True,return_indices=True)
    different=int(np.any(left[4][i]!=right[4][j],axis=1).sum())
    if different:
        raise ValueError(f'{different} common native words differ in received fields')
    keep=interior(coords,50)
    common=coords[keep]
    shifted=np.intersect1d(common+250,right[3][interior(right[3],50)])
    lidx=np.searchsorted(left[3],shifted-250)
    ridx=np.searchsorted(right[3],shifted)
    measures={}
    for arm in ('estimated_speech','estimated_music'):
        x=indexed_pcm(*left[:2],left[3],arm)
        y=indexed_pcm(*right[:2],right[3],arm)
        measures[arm]=dict(all=metrics(x[i],y[j]),interior=metrics(x[i[keep]],y[j[keep]]),
                           matched_on_shiftable_subset=metrics(x[lidx],y[np.searchsorted(right[3],shifted-250)]),
                           peer_shifted_5s=metrics(x[lidx],y[ridx]))
    return dict(archives_vs_receivers=archive,receiver_common_units=compare_units(left[2],right[2]),
                services=[r[1]['services'] for r in (left,right)],
                shared_complete_direct_words=len(coords),shared_differing_words=different,
                duration_seconds=len(coords)/50,interior_margin_slots=50,
                estimates=measures)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('supply a new JSON output filename')
    result=main()
    with Path(sys.argv[1]).open('x') as f:
        json.dump(result,f,allow_nan=False,indent=2)
        f.write('\n')
