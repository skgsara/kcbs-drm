"""Recreate the current signed receiver carrier from masked station archive encodings."""
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from screen import AC, DAY, FIELD, HERE, OUT, ROOT, SPARSE, digest, pcm, save

EST = HERE.parent/"estimator"
sys.path[:0] = [str(ROOT/"scripts"),str(AC/"intelligibility-training"),str(EST)]
from estimate import design, levels, powers
from kcbs_harmonic_speech import synthesize
from listen_kcbs_iq import prepare_speech, GRAPH
from voiced import frequencies_from_words

CODEC = ROOT/"work/evs_gcc_independent"
G192 = "speech.192"
COLUMNS = np.arange(33)%3 != 1


def rawhash(a):
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(a,dtype="<i2").tobytes()).hexdigest()


def state():
    module, params = prepare_speech(GRAPH)
    return module,params


def carrier(temp, native, words, mask, phase_origin, props):
    module,params=props
    subprocess.run([sys.executable,"-B",ROOT/"scripts/estimate_kcbs_speech.py",native,temp/"released","--waveform-speech"],check=True,stdout=subprocess.DEVNULL)
    info = json.loads((temp/"released/report.json").read_bytes())
    rec, = info["files"]
    rate,raw = wavfile.read(temp/"released"/rec["file"])
    assert rate==32000 and raw.size==len(words)*640
    contextual = module.equalize_range(raw,*params)
    dry=temp/"context.wav"
    wavfile.write(dry,32000,contextual)
    local=temp/"clock.npz"
    np.savez(local,words=words,observed=mask,coords=np.arange(len(words))+phase_origin)
    phase,pitch=frequencies_from_words(local)
    target=temp/"carrier.wav"
    synthesize(dry,target,pitch,phase,temp/"samples.raw")
    return target,dict(released=rawhash(raw),context=rawhash(contextual),harmonic_words=int(np.isfinite(pitch).sum()))


def parity(props):
    spec=json.loads((EST/"studio.json").read_bytes())["sources"]["s05"]
    path=ROOT/spec["direct"]["path"]
    assert digest(path)==spec["direct"]["sha256"]
    with np.load(path,allow_pickle=False) as z:
        w,m=(z[k].reshape(-1,33) for k in ("direct_octets","direct_octet_mask"))
    with TemporaryDirectory(dir=OUT) as scratch:
        p,meta=carrier(Path(scratch),path,w,m,spec["harmonic_phase_origin"],props)
        _,ref=wavfile.read(ROOT/spec["carrier"]["path"])
        _,new=wavfile.read(p)
        assert len(ref)==len(new)
        receipt=dict(signed_identical=int(np.count_nonzero(ref==new)),samples=len(new),
                     maximum_difference=int(np.max(np.abs(ref.astype(int)-new.astype(int)))),
                     held_studio=spec["carrier"]["sha256"],created=digest(p),**meta)
        print(receipt,flush=True)
        return receipt


def prepare(row,temp,props):
    day=row["day"]
    source=DAY if day==15 else next(SPARSE.glob(f"kcbs2.2026-11-{day}.*.m4a"))
    wave=pcm(source,row["t"])
    assert rawhash(wave)==row["pcm"]
    wave.tofile(temp/"source.pcm")
    stream=temp/G192
    subprocess.run([CODEC/"EVS_cod","-q","-max_band","SWB","13200","32",temp/"source.pcm",stream],check=True,capture_output=True)
    subprocess.run([CODEC/"EVS_dec","-q","32",stream,temp/"stock.pcm"],check=True,capture_output=True)
    stock=np.fromfile(temp/"stock.pcm",dtype="<i2")
    records=np.fromfile(stream,"<u2").reshape(-1,266)
    assert len(stock)==len(wave)==len(records)*640 and len(records)%20==0
    assert (records[:,:2]==[0x6b21,264]).all() and np.isin(records[:,2:],[0x7f,0x81]).all()
    bits=records[:,2:]; words=np.zeros((len(records),33),np.uint8)
    words[:,COLUMNS]=np.packbits(bits[:,np.repeat(COLUMNS,8)]==0x81,axis=1)
    mask=np.broadcast_to(COLUMNS,words.shape)
    native=temp/"direct.npz"
    np.savez_compressed(native,ticks=np.arange(len(words)//20),direct_octets=words.reshape(-1,20,33),direct_octet_mask=mask.reshape(-1,20,33))
    carrier_path,meta=carrier(temp,native,words,mask,0,props)
    x,active,pitch,en,base=design(carrier_path,native,0)
    curve=np.clip(levels(powers(stock))-levels(en),-18.,18.)
    table=(ROOT/"work/ref/evs/src/c-code/lib_com/rom_com.c").read_text().split("ACELP_13k20, 5,",1)[1].split("ACELP_32k, 4,",1)[0]
    tags=re.findall(r"SIG2IND\(\s*(\w+),\s*(\w+),\s*([01]),\s*([01])\)",table)
    assert len(tags)==32
    names,counts=np.unique([tags[v>>3][1] for v in words[:,0]],return_counts=True)
    data=dict(x=x,active=active,pitch=pitch,carrier=np.array(base),stock=stock,residual=curve)
    identity=dict(day=day,t=row["t"],role=row["role"],source=row["pcm"],encoded=digest(stream),
                  masked=digest(native),receiver=rawhash(base),stock=rawhash(stock),
                  signalled_bandwidth=dict(zip(names.tolist(),counts.tolist())),**meta)
    return data,identity


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    result=parity(state())
    save(HERE/"carrier-check.json",result)
