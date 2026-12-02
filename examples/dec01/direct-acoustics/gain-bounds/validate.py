"""Check the joint-gain constraints against stock acoustic values; census the two IQs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_gain_bounds import joint_gain_bounds


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def stock_decoder(work):
    source=ROOT/'work/ref/evs/src/c-code'
    path=source/'lib_dec/gain_dec.c'
    marker='        *gain_code = qua_table[index * 2 + 1] * gcode0;'
    text=path.read_text()
    assert text.count(marker)==1
    probe='''        if (core_brate == ACELP_11k60 && L_frame == L_FRAME &&
            (coder_type == VOICED || coder_type == GENERIC) && nBits == 6)
            fprintf(stderr,"G6 %ld %d %d %d %.9g %.9g\\n",frame,i_subfr/L_SUBFR,
                    st->next_bit_pos-nBits,nBits,*gain_pit,qua_table[index * 2+1]);'''
    modified=work/'gain_dec_probe.c'
    modified.write_text('#include <stdio.h>\nextern long frame;\n'+text.replace(marker,marker+'\n'+probe))
    sources=[p for d in ('lib_com','lib_dec') for p in sorted((source/d).glob('*.c')) if p!=path]
    binary=work/'stock-observe'
    subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',
        *['-I'+str(source/d) for d in ('lib_com','lib_dec','lib_enc')],*sources,modified,'-lm','-o',binary],check=True)
    return binary


def census(words,mask,bounds):
    families={0x50:'generic',0x98:'generic_unsharpened',0x58:'voiced'}
    table={}
    for family,name in families.items():
        selected=mask[...,0] & ((words[...,0]&0xfc)==family)
        table[name]=dict(words=int(selected.sum()),bits_per_subframe=[
            np.bincount(bounds.visible_bits[...,sf][selected].ravel(),minlength=7).tolist() for sf in range(4)])
    widths={}
    for bits in range(1,7):
        at=bounds.visible_bits==bits
        if at.any():
            pg=bounds.pitch_max[at]-bounds.pitch_min[at]
            fc=20*np.log10(bounds.correction_max[at]/bounds.correction_min[at])
            widths[str(bits)]=dict(subframes=int(at.sum()),median_pitch_width=float(np.median(pg)),
                median_fixed_correction_width_db=float(np.median(fc)),
                pitch_width_10_90=np.percentile(pg,[10,90]).tolist(),fixed_db_width_10_90=np.percentile(fc,[10,90]).tolist())
    return dict(by_family=table,by_visible_bits=widths)


def run(work,dest):
    work.mkdir(parents=True,exist_ok=False)
    decoder=stock_decoder(work)
    ref=ROOT/'examples/dec01/direct-acoustics/speech-endpoint-control/receipt.json'
    report=dict(controls={},received={},hashes={str(p.relative_to(ROOT)):digest(p) for p in (
        Path(__file__),HERE/'protocol.md',ROOT/'scripts/evs_direct_gain_bounds.py',ROOT/'scripts/evs_direct_gains.py',
        ROOT/'work/ref/evs/src/c-code/lib_dec/gain_dec.c',ROOT/'work/ref/evs/src/c-code/lib_com/rom_com.c',ref)})
    folders=ROOT/'work/dec01-iq/issue4-acelp/run1'
    for source in json.loads(ref.read_bytes())['folds']:
        name=source['target']
        stream=folders/name/'speech.192'
        assert digest(stream)==source['stream_sha256']
        audio=work/f'{name}.pcm'
        out=subprocess.run([decoder,'-q','32',stream,audio],check=True,capture_output=True,text=True)
        assert digest(audio)==source['pcm_sha256']
        g192=np.fromfile(stream,'<u2').reshape(-1,266)
        assert np.all(g192[:,0]==0x6b21) and np.all(g192[:,1]==264)
        words=np.packbits(g192[:,2:]==0x81,axis=1)
        mask=np.broadcast_to(np.arange(33)%3!=1,words.shape)
        received=np.where(mask,words,0)
        direct=joint_gain_bounds(received,mask)
        full=joint_gain_bounds(words,np.ones_like(words,bool))
        ref_values=np.full((len(words),4,2),np.nan,np.float32)
        for line in out.stderr.splitlines():
            if line.startswith('G6 '):
                _,f,s,offset,width,g,p=line.split()
                f,s=int(f),int(s)
                if full.visible_bits[f,s]==0:
                    continue
                assert not np.isfinite(ref_values[f,s]).any()
                starts=(91,139,179,227) if (words[f,0]&0xfc)==0x58 else (93,134,178,227)
                assert (int(offset),int(width)) == (starts[s],6)
                ref_values[f,s]=[float(g),float(p)]
        np.testing.assert_array_equal(np.isfinite(ref_values[...,0]),full.visible_bits==6)
        for j,ref_gain in enumerate(np.moveaxis(ref_values,2,0)):
            mn,mx=(full.pitch_min,full.pitch_max) if j==0 else (full.correction_min,full.correction_max)
            np.testing.assert_equal(mn,ref_gain)
            np.testing.assert_equal(mx,ref_gain)
            mn,mx=(direct.pitch_min,direct.pitch_max) if j==0 else (direct.correction_min,direct.correction_max)
            valid=direct.visible_bits>0
            assert np.all((mn[valid]<=ref_gain[valid]) & (ref_gain[valid]<=mx[valid]))
        teacher=work/f'{name}.npz'
        np.savez_compressed(teacher,pitch=ref_values[...,0],correction=ref_values[...,1])
        report['controls'][name]=dict(frames=len(words),stock_pcm_sha256=digest(audio),stream_sha256=digest(stream),
            stock_gain_sha256=sha256(ref_values.astype('<f4').tobytes()).hexdigest(),
            full_stock_gain_pairs=int((full.visible_bits==6).sum()),**census(received,mask,direct))
    for band in (3205,6140):
        source=ROOT/f'work/dec01-iq/spectrum-{band}/diversity/transport/direct-slots.npz'
        with np.load(source,allow_pickle=False) as data:
            words,mask=data['direct_octets'],data['direct_octet_mask']
        direct=joint_gain_bounds(words,mask)
        poisoned=np.where(mask,words,words^255)
        for x,y in zip(direct,joint_gain_bounds(poisoned,mask),strict=True):
            np.testing.assert_array_equal(x,y)
        report['received'][str(band)]=dict(source_sha256=digest(source),**census(words,mask,direct))
    with dest.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    run(args.work,args.output)
