"""Stream three 20 ms Hann powers from the whole private archive with bounded memory."""
from pathlib import Path
import subprocess
import argparse

import numpy as np
from scipy.fft import rfft

from search import HERE, OUT, REG, high

PIN="53ca50936ea5d5d3bdae71e2600a88840f8a285573a4b1d25076f8879e3f96f4"
FS=48000
N=960
PAIRS=3924203520
ORIGIN=480
CHUNK=1024


def bandpowers(words):
    taper=np.hanning(N)
    z=rfft(words*taper,axis=1)
    scale=2/(N*np.sum(taper**2))
    values=[]
    for low,high_ in high.BANDS_HZ:
        local=z[:,int(low//50):int(high_//50)]
        values.append((local.real**2+local.imag**2).sum(axis=1)*scale)
    return np.column_stack(values)


def main(resume_word):
    assert high.a.digest(HERE/"protocol.md")==REG
    ctrl=high.a.json.loads((HERE/"control.json").read_bytes())
    assert ctrl["protocol"]==REG and ctrl["code"]==high.a.digest(HERE/"search.py")
    src=high.a.ARCHIVE/"kcbs2.2026-11-15.04_15_01.complete.m4a"
    assert high.a.digest(src)==PIN
    if not ctrl["passed"]:
        raise ValueError("Signed full-stock positive control failed")
    OUT.mkdir(exist_ok=True)
    target=OUT/"upper-powers.npy"
    partial=OUT/"upper-powers.partial.npy"
    count=(PAIRS-ORIGIN)//N
    if resume_word:
        if not CHUNK*4<resume_word<count-CHUNK:
            raise ValueError("Resume point outside archive")
        output=np.load(partial,mmap_mode="r+")
        if output.shape!=(count,3) or output.dtype!=np.float32:
            raise ValueError("Partial energy geometry differs")
        # Decode an earlier point, discard four seconds of HE-AAC history, then
        # require exact float32 agreement for over 40 seconds across all bands.
        begin=resume_word-2*CHUNK
        seek=ORIGIN/FS+begin/50-4
        discard=4*FS
    else:
        output=np.lib.format.open_memmap(partial,mode="w+",dtype="<f4",shape=(count,3))
        begin,seek,discard=0,0,ORIGIN
    end=PAIRS/FS-seek
    args=["ffmpeg","-nostdin","-v","error","-threads","1","-ss",f"{seek:.6f}","-i",str(src),"-t",f"{end:.6f}",
          "-map","0:a:0","-af","pan=mono|c0=0.5*c0+0.5*c1","-ar","48000","-f","f32le","pipe:1"]
    with subprocess.Popen(args,stdout=subprocess.PIPE) as proc:
        assert len(proc.stdout.read(4*discard))==4*discard
        for lo in range(begin,count,CHUNK):
            n=min(CHUNK,count-lo)
            data=proc.stdout.read(4*n*N)
            if len(data)!=4*n*N:
                raise ValueError("Truncated archive PCM stream")
            wave=np.frombuffer(data,"<f4").reshape(n,N)
            powers=bandpowers(wave)
            if lo==0:
                direct=high.energy(wave.ravel(),FS,np.arange(n),0)
                np.testing.assert_allclose(powers,direct,rtol=1e-7,atol=1e-18)
            if lo<resume_word:
                np.testing.assert_array_equal(output[lo:lo+n],powers.astype("<f4"))
            else:
                output[lo:lo+n]=powers
            if lo and lo%(CHUNK*500)==0:
                print("Extracted daily energy words",lo,flush=True)
        remaining=proc.stdout.read()
        if len(remaining) != 4*(PAIRS-ORIGIN-count*N) or proc.wait()!=0:
            raise ValueError("Archive duration differs from registered sample clock")
    output.flush()
    del output
    partial.replace(target)
    high.a.record(HERE/"energy-seal.json",dict(protocol=REG,source=PIN,source_frames=PAIRS,source_rate=FS,
        first_sample=ORIGIN,hop=N,bands=high.BANDS_HZ,words=count,bytes=target.stat().st_size,
        energy_sha256=high.a.digest(target),control_sha256=high.a.digest(HERE/"control.json"),code=high.a.digest(Path(__file__)),
        resumed_at_word=resume_word,verified_overlap_words=resume_word-begin))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--resume-word",type=int,default=0)
    main(cli.parse_args().resume_word)
