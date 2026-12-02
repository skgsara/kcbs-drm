"""Exercise the uncommon AUDIO / FD-BWE branch on a wholly authored programme."""
import json
import subprocess
import sys
import numpy as np
from measure import validate
from observe import HERE, WORK, ROOT, digest
sys.path.insert(0,str(ROOT/"examples/nov27/validation/swb-gsc/sender-control"))
from waveform import waveform


def run(exe,args,log):
    with log.open("w") as f:
        subprocess.run([exe,*args],stdout=f,stderr=f,check=True)


def main():
    build = ROOT/"work/evs_gcc_independent"
    pcm = WORK/"authored-source.pcm"
    pcm.write_bytes(waveform())
    assert digest(pcm)=="f91d847d3fb1ee0a208d27d4011a03c60e0c21e12926cb06b33f7dce51d49961"
    stream = WORK/"authored-audio.192"
    run(build/"EVS_cod",["-q","-no_delay_cmp","-max_band","SWB","13200","32",pcm,stream],WORK/"authored-encoder.log")
    assert digest(stream)=="aefe48d266f8c0a4fb1bef3717d5bc9ef18b30bc77ec0c8b5c6db232be4b7010"
    raw=np.fromfile(stream,"<u2").reshape(-1,266)
    words=np.packbits(raw[:,2:]==129,axis=1)
    eligible=np.isin(words[:,0]&252,[0x6c,0x74])
    mode=(words[:,29]>>5)&3
    synthetic=raw.copy()
    # Deliberate class-3 control on otherwise complete authored nontransient
    # words. Stock syntax and field widths are identical for classes 0, 2, 3.
    stationary=eligible & (mode!=1)
    synthetic[stationary,235:237]=129  # G.192 sync and bit-count precede bit data
    variant=WORK/"authored-harmonic.192"
    synthetic.tofile(variant)
    from evs_direct_fd_bwe import load_levels
    studies={}
    for name,path in (("authored-audio",stream),("authored-harmonic",variant)):
        w=np.packbits(np.fromfile(path,"<u2").reshape(-1,266)[:,2:]==129,axis=1)
        stock=WORK/f"{name}-stock.pcm"
        options=["-q","32",path]
        run(build/"EVS_dec",[*options,stock],WORK/f"{name}-stock.log")
        run(WORK/"observer",[*options,WORK/f"{name}.pcm"],WORK/f"{name}.log")
        res=validate(name,path,digest(stock),load_levels(),WORK)
        studies[name]=dict(classes=res["classes"],stock_sha256=digest(stock),
            trace_sha256=res["trace_sha256"],stream_sha256=digest(path),
            audio_words=int(((w[:,0]&252)==0x6c).sum()), inactive_words=int(((w[:,0]&252)==0x74).sum()))
    (HERE/"authored-audio.json").write_text(json.dumps(studies,indent=2)+"\n")


if __name__=="__main__":
    main()
