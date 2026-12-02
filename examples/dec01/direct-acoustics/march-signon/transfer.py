"""Validation-only stock EVS and frozen renderer test on a separate 2016 aircheck."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.io import wavfile
from analysis import HERE, WORK, ROOT, digest, read, reference, save

sys.path.insert(0,str(ROOT/"scripts"))
from estimate_kcbs_music import render
from listen_kcbs_iq import playback_module, MUSIC


def stock_control(pcm, dest):
    """Run the known-source 13.2 kb/s codec and the shipped masked music renderer."""
    dest.mkdir(exist_ok=True, parents=True)
    pcm.tofile(dest/"source.pcm")
    with (dest/"encode.log").open("w") as log:
        subprocess.run([ROOT/"work/evs_gcc_independent/EVS_cod","-q","-max_band","SWB","13200","32",
                        dest/"source.pcm",dest/"encoded.192"],stdout=log,stderr=log,check=True)
    serial=np.fromfile(dest/"encoded.192","<u2").reshape(-1,266)
    if not np.all(serial[:,:2]==[0x6b21,264]) or not np.isin(serial[:,2:],[127,129]).all():
        raise ValueError("invalid generated stock output")
    full=np.packbits(serial[:,2:]==129,axis=1)
    mask=np.broadcast_to(np.arange(33)%3!=1,full.shape)
    words=np.where(mask,full,0).astype(np.uint8)
    # The encoder's frame count depends on its final flush. Pad only reception
    # validity, without ever creating an extra observed frame.
    ticks=np.arange((len(words)+19)//20,dtype=np.int64)
    ww=np.zeros((len(ticks)*20,33),np.uint8)
    mm=np.zeros_like(ww,bool)
    ww[:len(words)]=words; mm[:len(words)]=mask
    proj=dest/"projected.npz"
    np.savez_compressed(proj,ticks=ticks,direct_octets=ww.reshape(-1,20,33),direct_octet_mask=mm.reshape(-1,20,33))
    artist=playback_module("signon_positive_artist",MUSIC/"artist_runtime.py")
    models=(artist.refine.baseline.load_model(),artist.model(),artist.bass_models())
    out=dest/"rendered"
    result=render(proj,out,models,artist.synthesize,artist.refine.baseline.MODEL_SHA256,refinement_sha256=artist.ARTIST_SHA)
    files=result["files"]
    assert len(files)==1 and files[0]["first_native_tick"]==files[0]["first_slot"]==0
    rate,p=wavfile.read(out/files[0]["file"])
    assert rate==32000 and len(p)==640*len(full)
    return dict(source_pcm_sha256=digest(dest/"source.pcm"),
                 stock_sha256=digest(dest/"encoded.192"),projection_sha256=digest(proj),nwords=len(full),
                 renderer_music_sha256=digest(out/files[0]["file"]),file=str((out/files[0]["file"]).relative_to(WORK)))


def main():
    frozen=read(WORK/"frozen.json")
    if digest(WORK/"frozen.npz")!=frozen["frozen_sha256"]:
        raise ValueError("radio not closed")
    refs=read(HERE/"reference/templates.json")
    item=refs["sources"]["reiff"]
    ref=WORK/"references"/item["file"]
    if digest(ref)!=item["sha256"]:
        raise ValueError("reference changed")
    pcm=np.clip(np.rint(reference(ref,32000,150)*32768),-32768,32767).astype("<i2")
    if len(pcm)!=150*32000:
        raise ValueError("test duration differs")
    result=stock_control(pcm,WORK/"positive")
    save(WORK/"positive.json",dict(reference_sha256=digest(ref),**result))


if __name__=="__main__":
    main()
