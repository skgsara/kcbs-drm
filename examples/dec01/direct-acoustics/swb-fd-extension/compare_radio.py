"""Measure independently received high-band fields at common native coordinates."""
from hashlib import sha256
import json
import sys

import numpy as np
from scipy.io import wavfile

from measure import BANDS_HZ, LUT_FILE, radio
from observe import ROOT, HERE, WORK, digest

NOV = ROOT/"examples/nov27"
PEER = ROOT/"work/dec02-spectrum/edogawa-6140/receiver/diversity/transport/direct-slots.npz"
sys.path.insert(0,str(NOV/"validation"))
from score_iq_projection import read_programme


def records(name):
    with np.load(WORK/(name+"-fields.npz"),allow_pickle=False) as z:
        coords = 20*z["ticks"].astype(np.int64)+z["slots"]
        if not (np.diff(coords)>0).all():
            raise ValueError("bad native slot order")
        return coords,{k:z[k] for k in ("bwe_class","spectral_levels_q1","time_indices")}


def demonstration(left, right, coord):
    if not np.array_equal(left,right):
        raise ValueError("independent inputs differ")
    ok = (left>0).all(axis=1)
    keep = np.flatnonzero(ok)
    if not len(keep):
        return dict(common_positive_words=0)
    runs = np.split(keep,np.where(np.diff(coord[keep])!=1)[0]+1)
    run = max(runs,key=len)
    if len(run)<3:
        return dict(common_positive_words=len(keep),longest_run=len(run))
    fs, n = 32000,640
    t=np.arange(n)/fs
    carriers=[]
    for lo,hi in BANDS_HZ:
        bins = np.arange(lo+50,hi,50)
        carrier = np.sin(2*np.pi*bins[:,None]*t).sum(axis=0)
        carriers.append(carrier/np.sqrt(np.mean(carrier**2)))
    waves=[]
    for series in (left,right):
        wave = (series[run].astype(float)/2)@np.array(carriers)
        scale = 0.6*32767/np.abs(wave).max()
        waves.append(np.rint(scale*wave).astype("<i2"))
    if not np.array_equal(*waves):
        raise ValueError("independent render mismatch")
    output=HERE/"received-envelope.wav"
    wavfile.write(output,fs,waves[0].ravel())
    coefficients = np.fft.rfft(waves[0].astype(float),axis=1)
    hz=np.fft.rfftfreq(n,1/fs)
    relative_db=[]
    for i,(lo,hi) in enumerate(BANDS_HZ):
        bins=(hz>=lo)&(hz<hi)
        rms=np.sqrt(2*np.sum(np.abs(coefficients[:,bins])**2,axis=1))/n
        expected=left[run,i]*.5*scale
        relative_db.append(float(np.max(np.abs(20*np.log10(rms/expected)))))
    return dict(common_positive_words=len(keep),longest_run=len(run),native_inclusive=[int(coord[run[0]]),int(coord[run[-1]])],
                seconds=len(run)/50, unique_triplets=len(np.unique(left[run],axis=0)),
                native_q1_min=left[run].min(axis=0).tolist(),native_q1_max=left[run].max(axis=0).tolist(),
                integer_amplitude_per_native_level=float(scale),max_abs_rms_error_db=relative_db,
                pcm_sha256=sha256(waves[0].tobytes()).hexdigest(),wav_sha256=digest(output))


def matched_peer():
    c1,member=records("nov28-long")
    c2,peer=records("edogawa")
    same, mi,pi = np.intersect1d(c1,c2,return_indices=True)
    counts={}
    for field in member:
        a,b=member[field][mi],peer[field][pi]
        known=(a>=0)&(b>=0)
        mismatch=int(np.count_nonzero((a!=b)&known))
        if mismatch: raise ValueError("independent receivers disagree")
        shifted=np.roll(b,1,axis=0)
        null=(a>=0)&(shifted>=0)
        counts[field]=dict(shared_values=int(known.sum()),mismatch=mismatch,wrong_row_values=int(null.sum()),
                           wrong_row_mismatch=int(np.count_nonzero(null & (a!=shifted))))
    a,b=member["spectral_levels_q1"][mi],peer["spectral_levels_q1"][pi]
    visible=(a>=0).all(axis=1)&(b>=0).all(axis=1)
    return dict(member_eligible=len(c1),peer_eligible=len(c2),common_eligible=len(same),fields=counts,
                sonification=demonstration(a[visible],b[visible],same[visible]))


def focused_cd():
    registration=json.loads((NOV/"validation/iq-projection-score.json").read_bytes())
    ledger,stream=NOV/"frames.csv",NOV/"programme.192.gz"
    if digest(ledger)!=registration["ledger"]["sha256"] or digest(stream)!=registration["stream"]["sha256"]:
        raise ValueError("historical recording registration changed")
    positions,words,supplied=read_programme(ledger,stream)
    eligible = np.isin(words[:,0]&252,[0x6c,0x74]) & supplied
    counts={}
    for k in ("3205","6140"):
        path=ROOT/registration["receivers"][k]["input"]["file"]
        if digest(path)!=registration["receivers"][k]["input"]["sha256"]: raise ValueError("IQ changed")
        with np.load(path,allow_pickle=False) as z:
            native=z["ticks"].astype(np.int64)[:,None]*20+np.arange(20)
            received=native[z["direct_octet_mask"][:,:,0]]
        ref=np.array([positions[divmod(int(c),20)] for c in received])
        coord,_ = records("nov27-"+k)
        comparable=eligible[ref]
        counts[k]=dict(direct_modes=len(ref),supplied_in_overlap=int(supplied[ref].sum()),
                       historical_erasures_in_overlap=int((~supplied[ref]).sum()),
                       native_eligible=len(coord),historically_eligible_in_overlap=int(comparable.sum()))
        if len(coord) or comparable.any():
            raise ValueError("new eligible focused words require the registered field-to-trace comparison")
    return dict(ledger_sha256=digest(ledger),stream_sha256=digest(stream),frames=len(positions),
                supplied=int(supplied.sum()),eligible_in_supplied=int(eligible.sum()),receivers=counts)


def main():
    with np.load(LUT_FILE,allow_pickle=False) as z:
        lut=z["q1"]
    receipt=json.loads((HERE/"results.json").read_bytes())
    for name in ("nov28-long","nov27-3205","nov27-6140"):
        if digest(WORK/(name+"-fields.npz"))!=receipt["radio"][name]["export_sha256"]:
            raise ValueError("previously sealed IQ inference changed")
    unit=radio("edogawa",PEER,lut,WORK)
    result=dict(protocol_sha256=digest(HERE/"paired-protocol.md"),waveform_protocol_sha256=digest(HERE/"waveform-protocol.md"),
                edogawa=unit,member_peer=matched_peer(),nov27_focused=focused_cd())
    (HERE/"paired.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
