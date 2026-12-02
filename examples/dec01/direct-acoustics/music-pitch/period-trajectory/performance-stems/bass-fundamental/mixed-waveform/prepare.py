"""Prepare same-clock default signed waveforms and known studio harmonics at training time."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

import common as c
from common import s

ASSETS = None
DEC = "e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184"


def prepare(row,targets=False):
    global ASSETS
    out = c.WORK/("targets" if targets else "inputs")
    key = row["id"]
    with TemporaryDirectory(dir=c.WORK) as tmp, ZipFile(s.ARCHIVE) as archive:
        d = Path(tmp)
        mp4 = d/"source.mp4"
        mp4.write_bytes(archive.read(row["member"]))
        mixed = s.read_audio(mp4,0)
        n = len(mixed)*50//44100
        m = resample_poly(mixed,320,441)[:n*640]
        pcm = np.clip(np.rint(m*32768),-32768,32767).astype("<i2")
        pcm.tofile(d/"mix.pcm")
        codec = s.ROOT/"work/evs_gcc_independent"
        enc = s.checked(codec/"EVS_cod",s.ENC)
        subprocess.run([enc,"-q","-max_band","SWB","13200","32",d/"mix.pcm",d/"mix.192"],check=True,capture_output=True)
        if "encoded" in row:
            s.checked(d/"mix.192",row["encoded"])
        arrays = {}
        if targets or row["role"]!="hold":
            dec = s.checked(codec/"EVS_dec",DEC)
            subprocess.run([dec,"-q","32",d/"mix.192",d/"stock.pcm"],check=True,capture_output=True)
            arrays["stock"] = np.fromfile(d/"stock.pcm","<i2").reshape(n,640)
            bass = s.read_audio(mp4,2)
            arrays["true_bass"] = (resample_poly(bass,320,441)[:n*640]*32768).astype("f4")
            arrays["mix_reference"] = pcm
            if targets:
                arrays["bass_hz"] = s.pitches(s.mono16(bass),0.,n,"bass",s.mono16(mixed))
        if not targets:
            if ASSETS is None:
                ASSETS = c.assets()
            g = np.fromfile(d/"mix.192","<u2").reshape(n,266)
            words = np.zeros((n,33),np.uint8)
            words[:,s.period.VISIBLE] = np.packbits(g[:,2:][:,np.repeat(s.period.VISIBLE,8)]==0x81,axis=1)
            pred = c.notes.predict(words,*ASSETS[1:])
            signed = np.concatenate(list(c.MS.synthesize(words,np.arange(n,dtype="i8"),ASSETS[0])))
            arrays.update(signed=signed,words=words,hz=pred["new"],earlier_hz=pred["original"])
        path = out/(key+".npz")
        np.savez_compressed(path,**arrays)
        return dict(id=key,artist=row["artist"],member=row["member"],role=row["role"],source=s.digest(mp4),encoded=s.digest(d/"mix.192"),
                  words=n,file=path.name,sha256=s.digest(path))


def run(targets):
    c.register()
    rows = c.inventory()
    if targets:
        s.read(c.HERE/"forecasts.json")
        rows = [r for r in rows if r["role"]=="hold"]
    out = c.WORK/("targets" if targets else "inputs")
    out.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(partial(prepare,targets=targets),rows))
    report = dict(protocol=c.REG,preparer=s.digest(Path(__file__)),current_music=c.MS.WEIGHTS_SHA,records=results)
    if targets: report["forecast"]=s.digest(c.HERE/"forecasts.json")
    s.save(c.HERE/("targets.json" if targets else "inputs.json"),report)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--targets",action="store_true")
    with threadpool_limits(limits=1):
        run(p.parse_args().targets)
