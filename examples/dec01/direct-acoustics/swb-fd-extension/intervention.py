"""Physically intervene on the three directly signalled gains in authored words."""
import json
import os
import subprocess
import numpy as np

from measure import BANDS_HZ, statistic, energy
from observe import HERE, STOCK, ROOT, WORK, digest, sources

REGISTER = "df8c6a4dc3ce896d1a5af9252d225d26c011044d0e78d54dce303f5e3cd2ba13"


def build(out):
    source = STOCK/"lib_dec/swb_bwe_dec.c"
    raw = source.read_text()
    end = "    return mode;\n}\n\n/*-------------------------------------------------------------------*\n * swb_bwe_dec()"
    if raw.count(end) != 1:
        raise ValueError("public decoder changed")
    changed = out/"decoder-intervention.c"
    condition = ("core == ACELP_CORE && st->extl == SWB_BWE && st->total_brate == ACELP_13k20 "
                 "&& !st->bfi && !st->rf_flag")
    changed.write_text((HERE/"intervention.c").read_text() + "\nextern long frame;\n" + raw.replace(end,
            "    if ("+condition+") envelope_control(frame,mode,SWB_fenv,SWB_tenv);\n"+end))
    units = [changed if p == source else p for sub in ("lib_com","lib_dec")
             for p in sorted((STOCK/sub).glob("*.c"))]
    executable = out/"decoder-intervention"
    subprocess.run(["gcc","-std=gnu99","-O0","-fno-strict-aliasing",*["-I"+str(STOCK/sub) for sub
                   in ("lib_com","lib_dec","lib_enc")],*units,"-lm","-o",executable],check=True)
    return executable


def control(executable, name, stream, native_pcm_hash):
    rows, classes, true = [], [], []
    for l in (WORK/(name+".log")).read_text().splitlines():
        if not l.startswith("FDENV "):
            continue
        p = l.split()
        row, cls, bws = int(p[1]), int(p[4]), int(p[5])
        if cls == 1:
            values = (2.**np.array(p[6:9],float)).astype(np.float32)
            if bws: values *= np.float32(bws/20)
        else:
            values = [float.fromhex(p[15+i]) for i in (0,2,4)]
        rows.append(row)
        classes.append(cls)
        true.append(values)
    words = np.packbits(np.fromfile(stream,"<u2").reshape(-1,266)[:,2:]==129,axis=1)
    selected = np.isin(words[rows,0]&252,[0x6c,0x74])
    rows, classes, true = np.array(rows),np.array(classes),np.array(true)
    perm = np.arange(len(rows))
    for mode in range(4):
        ids=np.flatnonzero(selected & (classes==mode))
        perm[ids] = np.roll(ids,max(1,len(ids)//4))
    for arm, index in (("null",np.arange(len(rows))),("shift",perm)):
        schedule = WORK/f"{name}-{arm}.txt"
        with schedule.open("w") as f:
            for n,(r,v) in enumerate(zip(rows,true[index],strict=True)):
                print(r,classes[n],*map(float,v),file=f)
        pcm_path = WORK/f"{name}-{arm}.pcm"
        with (WORK/f"{name}-{arm}.log").open("w") as log:
            subprocess.run([executable,"-q","32",stream,pcm_path], env=dict(os.environ,FD_BWE_OVERRIDE=str(schedule)),
                           stdout=log, stderr=log, check=True)
        if arm == "null" and digest(pcm_path) != native_pcm_hash:
            raise ValueError("reinjecting original fields changed stock PCM "+name)
    pcm = np.fromfile(WORK/(name+".pcm"),"<i2").reshape(-1,640)
    shifted = np.fromfile(pcm_path,"<i2").reshape(-1,640)
    difference = shifted.astype(float)-pcm
    delta = np.sum(difference**2)
    spectrum = np.abs(np.fft.rfft(difference*np.hanning(640),axis=1))**2
    hz = np.fft.rfftfreq(640,1/32000)
    total = spectrum.sum()
    steady = selected & (classes!=1)
    idx = rows[steady]
    corr=[]
    for i,band in enumerate(BANDS_HZ):
        vals=true[steady,i]
        corr.append(dict(original=statistic(vals,energy(pcm[idx],band)),
                         shifted=statistic(vals,energy(shifted[idx],band))))
    return dict(frames=len(pcm),intervention_eligible=int(selected.sum()),
                control_vectors_changed=int(np.any(true!=true[perm],axis=1).sum()),
                stock_sha256=native_pcm_hash, null_pcm_sha256=digest(WORK/f"{name}-null.pcm"),
                shift_pcm_sha256=digest(pcm_path),different_samples=int((difference!=0).sum()),
                full_output_rms_difference_pcm=float(np.sqrt(delta/pcm.size)),
                hann_difference_power_fraction_above_6khz=float(spectrum[:,hz>=6000].sum()/total) if total else None,
                direct_level_vs_pcm_correlation=corr)


def main():
    if digest(HERE/"waveform-protocol.md") != REGISTER:
        raise ValueError("registration changed")
    binary = build(WORK)
    results = {name:control(binary,name,stream,pin) for name,stream,pin in sources()}
    (HERE/"intervention.json").write_text(json.dumps(dict(protocol_sha256=REGISTER,sources=results),
                                                      indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
