"""Seal single-radio signed partial-frame estimates before opening the other radio's audio."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from gaps import BANDS_HZ, digest, fields, projection, read, save


def carriers(words, mask):
    pulses, known, lag, bands = fields(words,mask)
    raw = resample(pulses.reshape(-1,256).astype(float),640,axis=-1)
    phase = (2*np.pi*12800/32000)*np.arange(160)
    f0 = np.where(np.isfinite(lag)[...,None],np.sin(phase/lag[...,None]),0.).reshape(-1,640)
    t = np.arange(640)/32000
    basis = np.array([np.sin(2*np.pi*np.arange(a+50,b,50)[:,None]*t).sum(axis=0) for a,b in BANDS_HZ])
    basis /= np.sqrt(np.mean(basis**2,axis=1))[:,None]
    hi = np.where(np.all(bands>=0,axis=1)[:,None],bands/2,0) @ basis
    return np.stack([raw,f0,hi],axis=2)


def predict(carriers_train, target, pressure):
    x = np.fft.rfft(carriers_train,axis=1)
    y = np.fft.rfft(pressure,axis=1)
    sc = np.sqrt(np.mean(abs(x)**2,axis=0))
    # A structurally zero DFT coefficient can have finite floating-point roundoff.
    # Suppress that numerical residue before whitening the active frequency bins.
    good = sc > np.max(sc,axis=0,keepdims=True)*1.e-10
    sc = np.where(good,sc,1.)
    x = np.where(good,x/sc,0.)
    q = np.where(good,np.fft.rfft(target,axis=0)/sc,0.)
    n = len(x)
    gram = np.einsum('nfk,nfl->fkl',x.conj(),x)/n
    rhs = np.einsum('nfk,nf->fk',x.conj(),y)/n
    h = np.linalg.solve(gram+.1*np.eye(3)[None],rhs[...,None])[...,0]
    return np.fft.irfft(np.sum(q*h,axis=-1),n=640)


def run(delivery, partial_dir, out):
    rec,_,all_coords,all_words,all_mask = projection(delivery)
    sealed = read(partial_dir/'receipt.json')
    assert sealed['input']==rec['iq_sha256'] and sealed['fields']==digest(partial_dir/'fields.npz')
    with np.load(partial_dir/'fields.npz',allow_pickle=False) as z:
        coords,words,mask = z['native_words'],z['direct_octets'],z['direct_columns']
    file, = rec['speech']['files']
    assert digest(delivery/file['file'])==file['sha256']==sealed['speech_wav']
    pressure,sr = sf.read(delivery/file['file'],dtype='int16')
    assert sr==32000
    first=file['first_native_tick']*20+file['first_slot']
    pcm=pressure.reshape(-1,640)
    fully=(all_mask.sum(axis=1)==22)&(all_coords>=first)&(all_coords<first+len(pcm))
    target = carriers(words,mask)
    has = np.any(target!=0,axis=(1,2))
    output = np.zeros((len(coords),640),np.int16)
    donors = np.zeros(len(coords),int)
    rails = 0
    for i in np.flatnonzero(has):
        available = np.flatnonzero(fully & (all_coords//60!=coords[i]//60) &
                       ((all_words[:,0]&252)==(words[i,0]&252)))
        if len(available)>1024:
            available=available[np.linspace(0,len(available)-1,1024).astype(int)]
        donors[i]=len(available)
        if donors[i]<32:
            continue
        masked=np.broadcast_to(mask[i],(len(available),33))
        source=carriers(all_words[available],masked)
        wave=predict(source,target[i],pcm[all_coords[available]-first].astype(float))
        rails+=int(np.sum(np.abs(wave)>=32767.5))
        output[i]=np.clip(np.rint(wave),-32767,32767).astype(np.int16)
    out.mkdir(parents=True,exist_ok=True)
    path=out/'signed.npz'
    np.savez_compressed(path,native_words=coords,signed=output,input_fields=has,donor_counts=donors)
    active=np.any(output!=0,axis=1)
    info=dict(input=rec['iq_sha256'],projection=rec['speech']['projection_sha256'],
              source_speech=file['sha256'],partial_seal=sealed['fields'],signed_sha256=digest(path),
              script=digest(Path(__file__)),protocol=digest(HERE/'protocol.md'),partial_words=len(coords),
              physical_active=int(has.sum()),estimated_nonzero_words=int(active.sum()),
              rails_before_saturation=rails,training_counts_at_active=donors[has].tolist())
    if active.any():
        # Preserve the source word clock. Intervening observed complete words remain
        # silent in this monitoring excerpt, as in the unfiltered field demonstration.
        center=int(coords[np.flatnonzero(active)[0]])
        start,stop=max(first,center-25),min(first+len(pcm),center+26)
        demonstration=np.zeros((stop-start,640),np.int16)
        use=(coords>=start)&(coords<stop)
        demonstration[coords[use]-start]=output[use]
        file=out/'partial-waveform.flac'
        sf.write(file,demonstration.ravel(),32000,subtype='PCM_16')
        back,sr=sf.read(file,dtype='int16')
        np.testing.assert_array_equal(back,demonstration.ravel())
        assert sr==32000
        info['excerpt']=dict(sha256=digest(file),first_native_word=start,end_word_exclusive=stop,
            maximum_signed_magnitude=int(np.abs(back.astype('i4')).max()))
    save(out/'seal.json',info)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('delivery','partial_directory','output'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    run(args.delivery,args.partial_directory,args.output)
