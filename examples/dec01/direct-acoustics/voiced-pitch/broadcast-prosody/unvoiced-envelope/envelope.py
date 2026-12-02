"""Unvoiced FEC-zero word selection and an acoustic band-ratio correction."""
import io
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'generic-harmonics'))
import fit as harmonics
from forecast import AC, FIELD, ROOT, WORK, checked, read, save, sha
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_fec import generic_fec_class
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_lsf import midpoint_lsf_weights
from evs_generic_pitch import generic_pitch_pairs

PIN='36d480c6bf244d8315b28354ef488893e6fea15bbc2eb49f5294732484fe04f9'
OUT=WORK/'unvoiced-envelope'
OUT.mkdir(exist_ok=True)
BOUNDS=np.array([[300,1500],[1500,2300],[2300,3300],[3300,4800],[4800,7000],[7000,10000]])
HZ=np.fft.rfftfreq(640,1/32000)
WINDOW=np.hanning(640)
RAMP=np.sin(np.linspace(0,np.pi/2,96))**2
EDGE=np.r_[RAMP,np.ones(640-2*len(RAMP)),RAMP[::-1]]
LABEL_SHA='63c3f8ffa6976307a732689d6c5be7b2db4ec20f14bf276faf98c886add0d24b'


def source_fields(words,mask,coords):
    fec=generic_fec_class(words,mask)
    g=joint_gain_bounds(words,mask)
    _,energy=scaled_innovation_energy(words,mask)
    _,lsf=midpoint_lsf_weights(words,mask)
    raw=np.column_stack((energy,lsf,g.visible_bits,g.pitch_mean,g.pitch_min,g.pitch_max,
                         g.correction_mean,g.correction_min,g.correction_max,
                         *(fec==v for v in range(4)), mask[:,0]&((words[:,0]&252)==0x98)))
    raw=np.column_stack((np.nan_to_num(raw),np.isfinite(energy),np.isfinite(lsf[:,0])))
    equal=generic_pitch_pairs(words,mask)[:,:,1]
    old=np.isfinite(equal).all(axis=1)&(equal[:,0]==equal[:,1])
    new=np.zeros(len(words),bool)
    rows,_,_,features=harmonics.candidates(words,mask,coords)
    threshold=read(harmonics.HERE/'training.json')
    with np.load(checked(harmonics.HERE/'gain-calibration.npz',threshold['model'])) as params:
        new[rows]=harmonics.predict(features,params)>=float(params['cutoff'])
    idx=np.flatnonzero((fec==0)&~old&~new)
    left=np.maximum(idx-1,0)
    right=np.minimum(idx+1,len(words)-1)
    left=np.where(coords[idx]-coords[left]==1,left,idx)
    right=np.where(coords[right]-coords[idx]==1,right,idx)
    return idx,np.column_stack((raw[idx],.5*(raw[left]+raw[right])))


def ratios(frames):
    power=np.abs(np.fft.rfft(np.asarray(frames,dtype=float)*WINDOW,axis=1))**2
    band=np.column_stack([power[:,(HZ>=a)&(HZ<b)].sum(axis=1) for a,b in BOUNDS])
    eps=np.maximum(band.sum(axis=1)*1e-10,1e-30)
    return 10*np.log10((band[:,1:]+eps[:,None])/(band[:,0,None]+eps[:,None]))


def bands_from_pcm(pcm,idx):
    return ratios(pcm.reshape(-1,640)[idx])


def apply(pcm,rows,prediction,strength):
    windows=pcm.reshape(-1,640)
    recal=windows[rows].astype(float)
    delta=np.clip(prediction-ratios(recal),-8,8)*strength
    offsets=np.r_[1500,BOUNDS[1:].mean(axis=1),10000]
    weights=np.array([np.interp(HZ,offsets,row,left=0,right=0) for row in np.eye(7)[1:-1]])
    gains=10**((delta@weights)/20)
    shaped=np.fft.irfft(np.fft.rfft(recal,axis=1)*gains,axis=1)
    modified=recal+EDGE*(shaped-recal)
    peak=max(float(np.max(np.abs(windows.astype(np.int32)),initial=0)),
             float(np.max(np.abs(modified),initial=0)))
    gain=min(1.,31456/max(1.,peak))
    output=np.rint(windows*gain).astype('<i2')
    output[rows]=np.rint(modified*gain).astype('<i2')
    return output.ravel(),dict(gain=gain,peak=int(np.max(np.abs(output.astype(np.int32)),initial=0)),
              rails=int(((output==-32768)|(output==32767)).sum()),
              filled_silent_words=int((~np.any(windows,axis=1)&np.any(output,axis=1)).sum()))


def phone_archive():
    path=checked(ROOT/'work/dec01-iq/seoul-speech/label.tgz',LABEL_SHA)
    with tarfile.open(path) as tar:
        return ZipFile(io.BytesIO(tar.extractfile('label-TextGrid.zip').read()))


def phone_kind(archive,recording,clock):
    name=recording+'.TextGrid'
    tiers=[t for t in re.split(r'item \[\d+\]:',archive.read(name).decode('utf-16')) if 'name = "phoneme"' in t]
    if len(tiers)!=1:
        raise ValueError('Missing unique phoneme tier')
    intervals=re.findall(r'intervals \[\d+\]:\s*xmin = ([\d.]+)\s*xmax = ([\d.]+)\s*text = "([^"]*)"',tiers[0])
    starts,stops,labels=zip(*intervals)
    t=(clock+.5)/50
    i=np.searchsorted(np.asarray(starts,float),t,side='right')-1
    if (i<0).any() or (t>=np.asarray(stops,float)[i]).any():
        raise ValueError('Source clock outside annotated intervals')
    lab=np.asarray(labels)[i]
    return np.select([np.isin(lab,['s0','ss','hh']),np.isin(lab,['c0','cc','ch']),
                      np.char.startswith(lab,'<')| (lab=='')],[1,2,-1],default=0).astype(np.int8)


def predict(x,model):
    return ((x-model['mean'])/model['scale'])@model['coef']+model['intercept']
