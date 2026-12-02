"""Verify every reported PVQ field against complete native observations and fixed-time outcomes."""
import json
import subprocess

import numpy as np
from scipy.fft import dct
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

from reader import HERE, ROOT, digest, extract, table

WORK=ROOT/'work/dec02-spectrum/gsc-spectral-pulses'
NORTH=WORK.parent/'north-korean-narration/prepared'
STOCK=ROOT/'work/evs_gcc_independent/EVS_dec'
BINARY=WORK/'build/observe'
NATIVE_CORE=12800
MASK=np.ones(33,bool)
MASK[1::3]=False
KNOWN=('hyun','noise','flats','factory','facilities','address','weather','snow')


def file_map(name):
    if name=='hyun':
        d=ROOT/'work/dec01-iq/issue4-acelp/run1/librivox-ko-hyun-01'
        return d/'speech.192',d/'clean.pcm',['32']
    if name=='noise':
        d=ROOT/'work/dec01-iq/observed-acoustics/gsc'
        return d/'authored-noisy.192',d/'authored-noisy.pcm',['-no_delay_cmp','16']
    d=NORTH/name
    return d/'speech.192',d/('stock.pcm' if (d/'stock.pcm').is_file() else 'evaluation-stock.pcm'),['32']


def series(stream):
    raw=np.fromfile(stream,'<u2').reshape(-1,266)
    assert np.all(raw[:,:2]==[0x6b21,264])
    words=np.zeros((len(raw),33),'B')
    words[:,MASK]=np.packbits(raw[:,2:][:,np.repeat(MASK,8)]==0x81,axis=1)
    return extract(words,np.broadcast_to(MASK,words.shape))


def native_observations(name,stream,options):
    trace=WORK/(name+'.trace')
    pcm=WORK/(name+'-stock.pcm')
    if not pcm.exists() or not trace.exists():
        with trace.open('w') as out:
            subprocess.run([BINARY,'-q',*options,stream,pcm],stdout=subprocess.DEVNULL,stderr=out,check=True)
    records={}
    for line in trace.read_text().splitlines():
        fields=line.split()
        if not fields or fields[0] not in ('B','V','M','E'):
            continue
        label,frame,*numbers=fields
        frame=int(frame)
        if label=='B':
            assert frame not in records
            records[frame]={'allocation':np.asarray(numbers[1:],int).reshape(-1,2)}
        elif label=='V':
            j,k,dim,rank,sign,*vector=map(int,numbers)
            records[frame][j]=(k,dim,rank,sign,np.array(vector))
        else:
            records[frame][label]=np.array(list(map(float.fromhex,numbers)))
    return records,pcm


def dot_measure(p,r,signed):
    if not len(p):
        return None
    # Equal weights per received word. Discard a zero-energy reference only for its orientation.
    pwr=np.linalg.norm(r,axis=1)*np.linalg.norm(p,axis=1)
    keep=pwr>1e-14
    if not keep.any():
        return None
    cosine=np.sum(p[keep]*r[keep],axis=1)/pwr[keep]
    return dict(words=int(keep.sum()),mean=float(np.mean(cosine if signed else cosine**2)))


def measure(p,r,signed):
    if len(p)<2:
        return dict(words=len(p))
    return dict(words=len(p),matched=dot_measure(p,r,signed),half_sequence_shift=dot_measure(np.roll(p,len(p)//2,axis=0),r,signed))


def comparisons(f):
    return [
        ('signed_0_400', f['band0_signed_mask'], f['band0_common_unit'], slice(0,16), True),
        ('signed_400_800', f['band1_signed_pulses'].any(axis=1), f['band1_signed_pulses'], slice(16,32), True),
        ('magnitude_support_400_800', f['band1_shape_mask'], f['band1_magnitudes'], slice(16,32), False),
    ]


def quality(rec,f,pcm):
    out={}
    for name,keep,p,sl,signed in comparisons(f):
        idx=f['row'][keep]
        q=p[keep]
        if len(idx):
            core=np.stack([rec[i]['E'][sl] for i in idx])
            raw=pcm[idx,sl]
            out[name]=dict(core=measure(q,core if signed else abs(core),signed),
                           stock_pcm=measure(q,raw if signed else abs(raw),signed))
        else:
            out[name]=dict(core=dict(words=0),stock_pcm=dict(words=0))
    return out


def fields(name, opposite=False):
    stream,baseline,options=file_map(name)
    f=series(stream)
    rec,pcm=native_observations(name,stream,options)
    assert digest(baseline)==digest(pcm),name
    np.testing.assert_array_equal(sorted(rec),f['row'])
    ranks=0
    signs=0
    fixed_shape=0
    max_projection_error=0.
    for i,k in enumerate(f['row']):
        r=rec[k]
        assert np.array_equal(r['allocation'][:2,0],[0,1]) and np.array_equal(r['allocation'][:,1],[80,80,80,80,88])
        assert [r[j][:2] for j in range(5)]==[(2,16)]*4+[(3,16)]
        for band in (0, 1):
            np.testing.assert_array_equal(r[band][4],table()[0][r[band][3],r[band][2]])
        if f['first_rank_mod64'][i]>=0:
            assert r[0][2]%64==f['first_rank_mod64'][i]
            ranks+=1
        if f['band0_signed_mask'][i]:
            assert 0 not in r['allocation'][2:,0]
            p=f['band0_common_unit'][i];v=r['M'][:16]/4
            err=abs((v-p)@p)
            max_projection_error=max(err,max_projection_error)
            assert err<2e-7
            signs+=1
        if f['band1_shape_mask'][i]:
            v=table()[0][r[1][3],r[1][2]]
            assert r[1][2]==f['band1_rank'][i]
            assert np.array_equal(r[1][4],v)
            assert np.array_equal(abs(v),f['band1_magnitudes'][i])
            mask=f['band1_signed_mask'][i]
            np.testing.assert_array_equal(r[1][4][mask],f['band1_signed_pulses'][i,mask])
            assert np.allclose(r['M'][16:32],4*r[1][4]/np.linalg.norm(v),atol=1e-6)
            fixed_shape+=1
    aligned=pcm
    if options!=['32']:
        aligned=WORK/(name+'-compensated.pcm')
        if not aligned.exists():
            subprocess.run([STOCK,'-q','32',stream,aligned],check=True,capture_output=True)
    waveform=resample_poly(np.fromfile(aligned,'<i2').astype(float),2,5)
    spec=dct(waveform.reshape(-1,256),type=4,norm='ortho',axis=1)
    result=dict(words=len(spec),mode_words=len(rec),certified_first_rank_residues=ranks,
                signed_0_400_words=signs,exact_400_800_magnitude_words=fixed_shape,
                signed_400_800_nonzero_words=int(f['band1_signed_pulses'].any(axis=1).sum()),
                maximum_signed_projection_orthogonality_error=max_projection_error,passive_pcm_sha256=digest(pcm),
                input_g192_sha256=digest(stream),metrics=quality(rec,f,spec))
    if opposite:
        eligible=np.flatnonzero(f['band1_signed_pulses'].any(axis=1) & f['band0_signed_mask'])
        i=int(eligible[0]);frame=int(f['row'][i])
        pair=np.fromfile(stream,'<u2').reshape(-1,266)
        pair[frame,233] ^= 0xfe  # G.192 symbols 0x7f and 0x81; word bit 231 plus two-word header
        second=WORK/'authored-opposite.192'
        pair.tofile(second)
        obs,other=native_observations('opposite',second,options)
        other_f=series(second)
        for key in f:
            np.testing.assert_array_equal(f[key],other_f[key])
        native=rec[frame][1][4].copy()
        first=np.flatnonzero(native)[0]
        native[first]*=-1
        np.testing.assert_array_equal(obs[frame][1][4],native)
        np.testing.assert_allclose(obs[frame]['M'][16:32],4*native/np.linalg.norm(native),atol=1e-6)
        assert obs[frame][1][2]==rec[frame][1][2]
        assert np.array_equal(obs[frame][0][4],rec[frame][0][4])
        mixed=np.fromfile(other,'<i2').astype(np.int32)-np.fromfile(pcm,'<i2').astype(np.int32)
        assert np.any(mixed)
        result['authored_opposite']=dict(frame=frame,word_bit=231,second_rank=int(rec[frame][1][2]),changed_bin=int(first+16),
                                          vector_before=rec[frame][1][4].tolist(),vector_after=obs[frame][1][4].tolist(),orientation=int(rec[frame][1][3]),
                                          other_orientation=int(obs[frame][1][3]),opposite_pcm_sha256=digest(other),
                                          changed_complete_pcm_samples=int(np.count_nonzero(mixed)),unchanged_all_visible_octets=True)
    return result


if __name__=='__main__':
    with threadpool_limits(1):
        native=np.fromfile(WORK/'both.i8','i1').reshape(2,256,16)
        np.testing.assert_array_equal(native,table()[0])
        basis=np.fromfile(WORK/'basis.f32','<f4').reshape(32,256)
        np.testing.assert_allclose(basis,dct(np.eye(256)[:32],type=4,norm='ortho'),atol=5e-8)
        study={n:fields(n,n=='hyun') for n in KNOWN}
    (WORK/'known.json').write_text(json.dumps(study,indent=2,sort_keys=True,allow_nan=False)+'\n')
