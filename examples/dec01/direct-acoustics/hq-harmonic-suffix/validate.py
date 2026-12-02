"""Exercise the visible four-bit suffix, then measure each eligible receiver slot."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import subprocess

import numpy as np

from census import BASE,sha
from fields import GAIN,suffix

HERE=Path(__file__).resolve().parent
DIRECT=np.arange(33)%3!=1


def read_observer(path):
    out={}
    for line in path.read_text().splitlines():
        fields=line.split()
        if not fields or fields[0] not in ('L','G'):
            continue
        if fields[0]=='L':
            _,num,end,band,val=fields
            assert int(end)==261+int(band)
            out.setdefault(int(num),{})['lag_'+band]=int(val)
        else:
            _,num,end,index,g=fields
            assert end=='264'
            out[int(num)].update(gain_index=int(index),noise_amplitude_gain=float.fromhex(g))
    return out


def validate(stock,control):
    # Keep the stock encoder's mode, spectrum and every other field. These are
    # wholly authored test words and only their directly visible final nibble is varied.
    original=stock/'authored.192'
    assert sha(original)=='9b57f161b64acdcb86bc3061fdcb803c6b576c03189fec0fb455ae520103c345'
    raw=np.fromfile(original,'<u2').reshape(-1,266)
    modes=np.packbits(raw[:,2:10]==0x81,axis=1)[:,0]
    which=np.flatnonzero(modes==0xf9)
    for i,frame in enumerate(which):
        raw[frame,-4:]=0x7f+2*((i%16>>np.arange(3,-1,-1))&1)
    control.mkdir(exist_ok=False)
    path=control/'visible-grid.192'
    raw.tofile(path)
    decs=[(BASE.parents[1]/'work/evs_gcc_independent/EVS_dec','stock'),(stock/'observer','observed')]
    for dec,name in decs:
        with (control/(name+'.log')).open('w') as log:
            subprocess.run([dec,'-q','-no_delay_cmp','32',path,control/(name+'.s16')],stdout=log,stderr=subprocess.STDOUT,check=True)
    assert sha(control/'stock.s16')==sha(control/'observed.s16')
    actual=read_observer(control/'observed.log')
    assert set(which)==set(actual)
    words=np.packbits(raw[:,2:]==0x81,axis=1)
    mismatch=0
    mask_tests=Counter()
    hist=Counter()
    for i in which:
        value=suffix(words[i],DIRECT)
        mismatch+=value!=actual[i]
        hist[int(words[i,-1])&15]+=1
        # Independently perturb all unknown octets of each authored example.
        other=words[i].copy();other[~DIRECT]^=255
        assert suffix(other,DIRECT)==value
        for octet in [0,32]:
            m=DIRECT.copy();m[octet]=False
            assert suffix(words[i],m) is None
        mask_tests['hidden_filler_invariant']+=1
        mask_tests['mask_withdrawals']+=2
    assert mismatch==0 and len(hist)==16
    return dict(authored_f9_words=len(which),source_stream_sha256=sha(original),
                varied_authored_stream_sha256=sha(path),stock_and_observer_pcm_sha256=sha(control/'stock.s16'),
                nibble_histogram=dict(sorted(hist.items())),all_three_indices_and_gain_mismatches=mismatch,
                gain_float32=list(GAIN),mask_checks=dict(mask_tests))


def sources(census):
    out={}
    for n,rec in census['sources'].items():
        passes={}
        for name,s in rec['passes'].items():
            root=BASE/rec['receiver']
            path=root/('diversity/transport/direct-slots.npz' if name=='combined' else 'transport/direct-slots.npz')
            assert sha(path)==s['projection_sha256']
            with np.load(path,allow_pickle=False) as z:
                t,w,m=z['ticks'],z['direct_octets'],z['direct_octet_mask']
            observed=[]
            for row in s['f9_coordinates']:
                i=int(np.searchsorted(t,row['tick']));j=row['slot']
                assert int(t[i])==row['tick']
                val=suffix(w[i,j],m[i,j])
                if val is not None:observed.append(val)
            counts=Counter(x['gain_index'] for x in observed)
            pairs=Counter(f"{x['lag_0']}{x['lag_1']}" for x in observed)
            passes[name]=dict(observed_modes=s['observed_mode_slots'],ordinary_harmonic_modes=len(s['f9_coordinates']),
                              exact_suffixes=len(observed),gain_counts={i:counts[i] for i in range(4)},lag_pairs=dict(sorted(pairs.items())))
        out[n]=passes
    return out


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('stock',type=Path);ap.add_argument('new_control',type=Path);ap.add_argument('census',type=Path)
    a=ap.parse_args()
    d=validate(a.stock.resolve(),a.new_control.resolve())
    r=dict(census_sha256=sha(a.census),reader_sha256=sha(HERE.parents[3]/'scripts/evs_direct_hq_harmonic.py'),
           engineered_visible_only_control=d,broadcast=sources(json.loads(a.census.read_bytes())))
    (a.new_control/'validated.json').write_text(json.dumps(r,indent=2)+'\n')
