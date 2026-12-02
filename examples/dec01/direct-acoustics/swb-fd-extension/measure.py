"""Check the direct reader against the stock trace, PCM and named real-IQ receivers."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from observe import HERE, ROOT, STOCK, WORK, digest, sources
from table import make_levels
from evs_direct_fd_bwe import BANDS_HZ, BWE_CLASS, LUT_FILE, fd_bwe_fields as fields

DIRECT = np.arange(33) % 3 != 1
TAG = "d2b0b7c9aefdda2b2e9e79b37b9b211666ecabb0a9b589965b14fdb6fb984498"
REGISTER = "830335ad59b70c4392240d20eaa986624c5ff4ebd73c8e490fa3076aff14dada"


def statistic(x, y):
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return float(spearmanr(x,y).statistic)


def energy(frames, band):
    size = frames.shape[-1]
    hz = np.fft.rfftfreq(size,1/32000)
    selected = (hz >= band[0]) & (hz < band[1])
    fft = np.fft.rfft(frames * np.hanning(size),axis=-1)
    return (np.abs(fft[...,selected]) ** 2).mean(axis=-1)


def acoustic(levels, pcm, classes):
    rng = np.random.default_rng(2026120204)
    steady = (classes >= 0) & (classes != 1)
    permutation = np.arange(len(classes))
    for group in range(4):
        ids = np.flatnonzero(classes == group)
        permutation[ids] = rng.permutation(ids)
    stock = pcm.reshape(-1,640).astype(float) / 32768.0
    active = np.mean(stock**2,axis=1) > 1e-6
    output = {}
    for name, keep in (("all", steady),("broadband_above_minus_60_dbfs",steady & active)):
        out = {"words": int(keep.sum()), "bands": []}
        for b, edges in enumerate(BANDS_HZ):
            y = energy(stock[keep], edges) if keep.any() else np.empty(0)
            x = levels["spectral_levels_q1"][:,b]
            out["bands"].append(dict(ordered=statistic(x[keep],y), shuffled=statistic(x[permutation][keep],y)))
        output[name] = out
    transient = classes == 1
    if transient.any():
        y = energy(stock[transient].reshape(-1,4,160)[:,:3,:], (6150,14000)).ravel()
        x = levels["time_indices"]
        output["transient_5ms"] = dict(words=int(transient.sum()), samples=len(y),
            ordered=statistic(x[transient].ravel(),y), shuffled=statistic(x[permutation][transient].ravel(),y))
    return output


def validate(name, stream, pcm_pin, lut, out):
    word16 = np.fromfile(stream, "<u2").reshape(-1,266)
    if np.any(word16[:,0] != 0x6b21) or np.any(word16[:,1] != 264) or not np.isin(word16[:,2:],[127,129]).all():
        raise ValueError("unexpected authored frame format")
    words = np.packbits(word16[:,2:] == 129,axis=1)
    mask = np.broadcast_to(DIRECT, words.shape)
    forseed = np.random.default_rng(2026120204)
    censored = np.where(mask, words, np.uint8(0))
    got = fields(censored,mask,lut)
    changed = np.where(mask,words,forseed.integers(0,256,words.shape,dtype=np.uint8))
    poisoned = fields(changed,mask,lut)
    for key in got:
        np.testing.assert_array_equal(got[key],poisoned[key])
    for absent in (0,29,30):
        weak = mask.copy()
        weak[:,absent] = False
        result = fields(words,weak,lut)
        if absent in (0,29):
            assert np.all(result["bwe_class"] == -1) and np.all(result["time_indices"] == -1)
        if absent == 30:
            np.testing.assert_array_equal(result["bwe_class"],got["bwe_class"])
            np.testing.assert_array_equal(result["time_indices"][:,0],got["time_indices"][:,0])
            assert np.all(result["time_indices"][:,1:] == -1)
        assert np.all(result["spectral_levels_q1"] == -1)
    tested = np.zeros(len(words),bool)
    class_counts = np.zeros(4,int)
    attenuation = 0
    for line in (out/(name+".log")).read_text().splitlines():
        if not line.startswith("FDENV "):
            continue
        tokens = line.split()
        row, begin, end, cls, bws1 = map(int,tokens[1:6])
        if not got["eligible"][row]:
            continue
        if tested[row] or (begin,end) != (233,264) or got["bwe_class"][row] != cls:
            raise ValueError(f"invalid stock location or class in {name}/{row}")
        tested[row] = True
        class_counts[cls] += 1
        time_idx = list(map(int,tokens[6:10]))
        codebooks = list(map(int,tokens[10:15]))
        fenv = [float.fromhex(x) for x in tokens[15:]]
        if cls == 1:
            np.testing.assert_array_equal(got["time_indices"][row],time_idx[:3])
            attenuation += int(bws1 > 0)
        else:
            np.testing.assert_array_equal((got["codebook0"][row],got["codebook1"][row]),codebooks[:2])
            np.testing.assert_array_equal(got["spectral_levels_q1"][row],np.array(fenv[:6:2])*2)
    np.testing.assert_array_equal(tested,got["eligible"])
    pcm = out/(name+".pcm")
    if digest(pcm) != pcm_pin:
        raise ValueError("instrumentation changed stock audio")
    return dict(frames=len(words), classes=class_counts.tolist(), transient_attenuation_frames=attenuation,
                stock_pcm_sha256=pcm_pin,stream_sha256=digest(stream),trace_sha256=digest(out/(name+".log")),
                acoustics=acoustic(got,np.fromfile(pcm,"<i2"),got["bwe_class"]))


def projections():
    base = ROOT/"work/dec02-spectrum"
    radio = ROOT/"work/dec01-iq/nov27-research"
    paths = {name:base/"receiver"/(name+"-transition")/"diversity"/"transport" for name in ("3205","6140","nov19")}
    paths["nov28"] = base/"receiver/nov28-transition/transport"
    paths.update({name:base/directory/"receiver/diversity/transport" for name,directory in (
        ("nov19-170052","nov19-170052"),("nov19-170940","nov19-duet"),
        ("nov27-long","long-broadcast"),("nov28-long","nov28-3205-long"))})
    paths.update({f"nov27-{k}":radio/f"rf-{k}"/"transport" for k in ("3205","6140")})
    return {name:path/"direct-slots.npz" for name,path in paths.items()}


def radio(name,path,lut,out):
    with np.load(path,allow_pickle=False) as archive:
        ticks, words, mask = (archive[k] for k in ("ticks","direct_octets","direct_octet_mask"))
    if np.any(np.diff(ticks.astype(np.int64)) <= 0) or words.shape != (len(ticks),20,33) or np.any(mask[...,~DIRECT]):
        raise ValueError("invalid native projection")
    obs = fields(words,mask,lut)
    rows,slots = np.nonzero(obs["eligible"])
    record = {"ticks":ticks[rows],"slots":slots,"mode":words[rows,slots,0]}
    for key,val in obs.items():
        if key != "eligible":
            record[key] = val[rows,slots]
    target = out/(name+"-fields.npz")
    np.savez_compressed(target,**record)
    cls = record["bwe_class"]
    spectral = record["spectral_levels_q1"]
    time = record["time_indices"]
    return dict(input=str(path.relative_to(ROOT)), projection_sha256=digest(path), export_sha256=digest(target),
                observed_modes=int(mask[...,0].sum()), selected=len(rows), unavailable_class=int(sum(cls<0)),
                classes=[int(sum(cls == i)) for i in range(4)], spectral_triplets=int(sum(spectral[:,0]>=0)),
                positive_in_any_of_three=int(np.any(spectral>0,axis=1).sum()), transient_gain_samples=int((time>=0).sum()),
                by_core={core:int(sum((record["mode"]>>3) == idx)) for idx,core in ((13,"audio"),(14,"inactive"))})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,default=WORK)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    if digest(HERE/"protocol.md") != TAG or digest(HERE.parent/"transition-tbe/stock.json") != REGISTER:
        raise ValueError("registration changed")
    with np.load(LUT_FILE,allow_pickle=False) as data:
        lut = data["q1"]
    np.testing.assert_array_equal(lut,make_levels())
    res = dict(protocol_sha256=TAG, lookup_sha256=digest(LUT_FILE), classes=BWE_CLASS, frequency_bands_hz=BANDS_HZ,
               stock_source_sha256={f:digest(STOCK/f) for f in ("lib_dec/swb_bwe_dec.c","lib_dec/decision_matrix_dec.c",
                   "lib_com/gs_bitallocation.c","lib_com/rom_com.c","lib_com/basop_util.c")},
               authored={n:validate(n,pin,pcm,lut,args.work) for n,pin,pcm in sources()})
    res["radio"] = {n:radio(n,p,lut,args.work) for n,p in projections().items()}
    args.out.write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
