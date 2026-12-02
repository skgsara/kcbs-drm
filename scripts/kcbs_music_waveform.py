"""Synthesize an estimated 32 kHz music waveform from one continuous 22-octet projection."""
from hashlib import file_digest
import json
from numbers import Integral
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.signal.windows import hann
from threadpoolctl import threadpool_limits

from evs_direct_acoustics import generic_midframe_pitch, scaled_innovation_energy
from evs_direct_tcx import tcx_envelope_fields


DEFAULT_MODEL = Path(__file__).resolve().parents[1] / 'models/kcbs-music-estimator-v1.npz'
MODEL_SHA256 = '5f19ee30099d7d9cc9637ed2feb30702b7b96d7d8beeb18b624e2d5c1eb8c01c'
RATE, HOP, STEP = 32000, 640, 320
GL_ITERATIONS = 12
HALO_FRAMES = 20
VISIBLE = np.arange(33)%3 != 1
SPECTRAL_WINDOW = np.sqrt(hann(2*HOP,sym=False))
SCORE_WINDOW = np.hanning(HOP)
BIN_MEL = 2595*np.log10(1+np.fft.rfftfreq(2*HOP,1/RATE)/700)
EDGES = np.linspace(BIN_MEL[0],BIN_MEL[-1],33)
CENTERS = (EDGES[1:]+EDGES[:-1])/2


def load_model(path=DEFAULT_MODEL):
    """Load the hash-verified donor coefficients. No training or reference files are used."""
    with Path(path).open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=MODEL_SHA256:
            raise ValueError('Incorrect KCBS music estimator checksum')
        f.seek(0)
        with np.load(f,allow_pickle=False) as z:
            meta=json.loads(str(z['metadata']))
            if meta['format']!='kcbs-music-estimator-v1' or meta['sample_rate']!=RATE:
                raise ValueError('Unexpected KCBS music estimator format')
            weights={k:z[k] for k in z.files if k!='metadata'}
    for array in weights.values():
        array.setflags(write=False)
    return weights


def _ridge_features(words,mask):
    mode=words[:,0].astype(np.int32)
    family=mode>>3
    columns=[]
    width=0

    def add(vals,count):
        nonlocal width
        columns.append(np.asarray(vals,dtype=np.int32)+width)
        width+=count

    add(mode,256)
    add(family,32)
    for col in np.flatnonzero(VISIBLE)[1:]:
        for nibble in (words[:,col]>>4,words[:,col]&15):
            add(nibble,16)
            add(16*family+nibble,512)
    energy,_=scaled_innovation_energy(words,mask)
    _,_,pitch=generic_midframe_pitch(words,mask)
    add(energy.astype(np.int32)+1,33)
    bucket=np.zeros(len(words),np.int32)
    ok=np.isfinite(pitch)
    bucket[ok]=1+np.clip(np.floor(6*np.log2(pitch[ok]/40)),0,47).astype(np.int32)
    add(bucket,49)
    current=np.stack(columns,axis=1)
    rows=np.arange(len(words))
    context=np.concatenate([current[np.clip(rows+d,0,len(words)-1)]+i*width
                            for i,d in enumerate((-1,0,1))],axis=1)
    ptr=np.arange(len(words)+1,dtype=np.int32)*context.shape[1]
    return sparse.csr_matrix((np.ones(context.size,np.float32),context.ravel(),ptr),shape=(len(words),3*width))


def _tcx_parameters(words,mask):
    modes=words[:,0]
    tcx=modes>=0xfc
    hq=(modes>=0xf8)&~tcx
    out=np.zeros((len(words),9),np.float32)
    out[:,0],out[:,1],out[:,2]=tcx,hq,~(tcx|hq)
    for row in np.flatnonzero(tcx):
        fields=tcx_envelope_fields(words[row],mask[row])
        g0,g1=fields['gain_index_low'],fields['gain_index_high']
        n0,n1=fields['noise_index_low'],fields['noise_index_high']
        flag=fields.get('ltp_enabled')
        out[row,3:]=[(g0+g1)/254,(g1-g0)/127,(n0+n1)/14,(n1-n0)/7,
                      0 if flag is None else flag,flag is not None]
    return out


def _predict_bands(words,model):
    mask=np.broadcast_to(VISIBLE,words.shape)
    ridge=_ridge_features(words,mask)[:,model['keep']]
    base=np.clip(ridge @ model['coefficients'].T + model['intercept'],model['low'],model['high'])
    bands=np.arange(32)
    ix=np.arange(len(words))
    near=base[np.clip(ix[:,None]+np.arange(-2,3),0,len(words)-1)]
    x=np.empty((len(words),32,19),np.float32)
    x[:,:,0]=bands/31.
    x[:,:,1]=base
    x[:,:,2]=base-base.mean(axis=1,keepdims=True)
    x[:,:,3]=base-base[:,np.maximum(bands-1,0)]
    x[:,:,4]=base-base[:,np.minimum(bands+1,31)]
    x[:,:,5]=base-near[:,1]
    x[:,:,6]=base-near[:,3]
    x[:,:,7]=near.mean(axis=1)-base
    x[:,:,8]=near.std(axis=1)
    x[:,:,9]=near[:,1:4].mean(axis=2).std(axis=1)[:,None]
    x[:,:,10:]=_tcx_parameters(words,mask)[:,None,:]
    x=np.clip((x-model['mean'])/model['scale'],-6,6)
    hidden=np.tanh(x @ model['candidate_0']+model['candidate_1'])
    shift=np.tanh((hidden @ model['candidate_2']+model['candidate_3'])/1.5)
    return base,base+1.5*shift


def _prior_wave(bands,coords):
    wave=np.zeros((len(bands)+1)*HOP)
    norm=np.zeros_like(wave)
    for i,(row,coord) in enumerate(zip(bands,coords,strict=True)):
        native=int(coord)
        rng=np.random.default_rng([20261212,native&0xffffffff,native>>32])
        phase=rng.uniform(-np.pi,np.pi,len(BIN_MEL))
        phase[[0,-1]]=np.where(phase[[0,-1]]>=0,0.,np.pi)
        mag=np.exp(np.interp(BIN_MEL,CENTERS,row))
        sl=slice(i*HOP,(i+2)*HOP)
        wave[sl]+=np.fft.irfft(mag*np.exp(1j*phase))*SPECTRAL_WINDOW
        norm[sl]+=SPECTRAL_WINDOW**2
    return wave[STEP:-STEP]/norm[STEP:-STEP]


def _analysis(wave):
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(wave,(STEP,STEP)),HOP)[::STEP]
    return np.fft.rfft(frames*SCORE_WINDOW,axis=1)


def _inverse(spectra,norm):
    local=np.fft.irfft(spectra,n=HOP,axis=1)*SCORE_WINDOW
    out=np.zeros(len(norm))
    out[:-STEP]+=local[:,:STEP].ravel()
    out[STEP:]+=local[:,STEP:].ravel()
    return out[STEP:-STEP]/norm[STEP:-STEP]


def _phase(spec):
    amplitude=np.abs(spec)
    unit=np.ones_like(spec)
    np.divide(spec,amplitude,out=unit,where=amplitude>0)
    return unit


def _render_block(words,coords,model):
    _,bands=_predict_bands(words,model)
    spectrum=_analysis(_prior_wave(bands,coords))
    magnitude=np.abs(spectrum)
    phase=_phase(spectrum)
    coarse=np.log1p(magnitude[:,1:160]) @ model['projector']
    # The interior half frames interpolate the neighboring 20 ms word spectra.
    # Keep the padded end half frames on their own level.
    coarse[2:-1:2]=(coarse[1:-2:2]+coarse[3::2])*.5
    magnitude[:,1:160]=np.maximum(0,np.expm1(coarse))
    w2=SCORE_WINDOW**2
    norm=np.zeros((len(spectrum)+1)*STEP)
    norm[:-STEP]=np.tile(w2[:STEP],len(spectrum))
    norm[STEP:]+=np.tile(w2[STEP:],len(spectrum))
    for _ in range(GL_ITERATIONS):
        phase=_phase(_analysis(_inverse(magnitude*phase,norm)))
    result=_inverse(magnitude*phase,norm)
    return np.clip(np.rint(result),-32768,32767).astype('<i2').reshape(-1,HOP)


def iter_run(words,coords,model,*,max_block_frames=512):
    """Yield successive signed PCM16 (frames, 640) arrays on one contiguous native timeline.

    Only columns 0, 2, 3, 5, …, 32 are observable. A gap must start another run.
    Peak synthesis memory scales with the requested block size and two fixed halos.
    """
    words=np.asarray(words)
    coords=np.asarray(coords)
    if (words.ndim!=2 or words.shape[1]!=33 or words.dtype!=np.uint8
            or coords.shape!=(len(words),) or coords.dtype!=np.int64
            or np.any(coords<0) or np.any(np.diff(coords)!=1)):
        raise ValueError('Expected uint8[N,33] words and contiguous nonnegative int64 native coordinates')
    if isinstance(max_block_frames,bool) or not isinstance(max_block_frames,Integral) or max_block_frames<1:
        raise ValueError('max_block_frames must be a positive integer')
    # Ridge and band estimation need three neighbors to either side in total.
    # Each GL update transmits at most one 10 ms hop. Prior and final window
    # overlaps and the interpolated half frame are also contained by 20 words.
    for start in range(0,len(words),max_block_frames):
        end=min(start+max_block_frames,len(words))
        lo=max(0,start-HALO_FRAMES); hi=min(len(words),end+HALO_FRAMES)
        with threadpool_limits(limits=1,user_api='blas'):
            wave=_render_block(words[lo:hi],coords[lo:hi],model)
        yield wave[start-lo:end-lo].copy()


def estimate_run(words,coords,model,*,max_block_frames=512):
    """Return one contiguous run as signed PCM16 (frames, 640)."""
    chunks=list(iter_run(words,coords,model,max_block_frames=max_block_frames))
    return np.concatenate(chunks) if chunks else np.empty((0,HOP),dtype='<i2')
