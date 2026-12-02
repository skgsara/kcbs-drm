"""Search for weaker voice and bass harmonics in the frozen signed mixture."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.fft import rfft
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import solo

CAL = solo.fp.FIELD/"music-period-trajectory/performance-stems"
REGISTER = "95464fc75948a5d2d19ab77dc739c5bf592686faa6c5eaba3ce0144d639464fb"
ROTATION = "1045ca294aeb9fbfdaf77ac2ed0ba6bac3ea93d12c5285fae2d81691c6f15653"
PROBES = "461b51e253bdb27980b07793f888e8a63e172780bd72ea184e0ae470847e7695"
KEY = "f2a73ac326715c602da2723b3b45a043af2b84bd4adb56b982e59b3f2ece4be0"
F0 = "c06bfb14a8ed6074bce3e25546856b763d15976d436e9b093077a4332b49b5ca"
SUBJECT = "42c385f896368bd26f89dbe9d79363479c4693bfafb0c887a016d6516e80362c"
STEM_PROTOCOL = "ba7dd365c7e47454e317d70ff3b315f48743b093e5bd175e13ee8d43a5bb72f7"
ROLES = ("voice","bass")
HALVES = ("first-half","second-half")


def pinned(path,pin):
    return json.loads(solo.fp.checked(path,pin).read_bytes())


def spectrum(x,mask):
    n = len(mask)
    if len(x)<320*n:
        raise ValueError("PCM is shorter than the reference pitch grid")
    x = x[:320*n].astype(np.float32)
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(x,864),2048)[::320]
    assert len(windows)==n
    hann = np.hanning(2048).astype("f4")
    mag = abs(rfft(windows*hann,n=4096,axis=1))/(hann.sum()/2)
    db = 20*np.log10(np.maximum(1e-7,mag))
    complete = np.convolve(mask.astype(int),np.ones(7,dtype=int),"same")==7
    audible = np.mean(windows**2,axis=1)>10**(-70/10)
    return db,complete&audible


def local_contrast(db,good,target,other):
    h = np.arange(2,11)
    f = target[:,None]*h
    near = np.maximum(1,np.rint(f/other[:,None]))*other[:,None]
    distance_cents = np.abs(1200*np.log2(f/near))
    use = good[:,None] & (f>=180) & (f<=4000) & (distance_cents>40)
    count = use.sum(axis=1)
    f = np.nan_to_num(f)
    rows = np.arange(len(target))[:,None]
    def peaks(offset):
        best = []
        for delta in (-15,0,15):
            index = np.clip(f*2**((offset+delta)/1200)*4096/16000,0,2047)
            lo = index.astype(int)
            t = index-lo
            best.append(db[rows,lo]*(1-t)+db[rows,lo+1]*t)
        return np.maximum.reduce(best)
    contrast = peaks(0)-.5*(peaks(-80)+peaks(80))
    value = np.sum(np.where(use,contrast,0),axis=1)/np.maximum(1,count)
    return np.where(count>=2,value,np.nan)


def test(db,good,f0,role,eligible):
    other = "bass" if role=="voice" else "voice"
    if eligible:
        indices = np.flatnonzero(np.isfinite(f0[role])&np.isfinite(f0[other]))
        cols = np.full((len(good),3),np.nan)
        if len(indices)<3:
            return cols
        step = len(indices)//3
    else:
        indices = np.arange(len(good))
        step = 100
    shifted = [np.roll(indices,delay) for delay in (0,-step,step)]
    columns = np.stack([local_contrast(db[indices],good[indices],f0[role][ix],f0[other][ix]) for ix in shifted],axis=1)
    columns[~np.isfinite(columns).all(axis=1)] = np.nan
    if eligible:
        cols[indices] = columns
        return cols
    return columns


def stats(columns):
    rows = columns[np.isfinite(columns).all(axis=1)]
    if not len(rows):
        return dict(words=0,correct=None,early=None,late=None,advantage=None)
    c,e,l = rows.mean(axis=0)
    return dict(words=len(rows),correct=float(c),early=float(e),late=float(l),advantage=float(c-max(e,l)))


def controls(eligible,dest):
    manifest = pinned(CAL/"probe-seal.json",PROBES)["rows"]
    truth = pinned(CAL/"probe-key.json",KEY)
    refs = pinned(CAL/"controls-target-seal.json",F0)["rows"]
    assert len(refs)==8 and len(truth)==len(manifest)==16
    rows = {}
    raw = {}
    for probe,entry in sorted(manifest.items()):
        ref = refs[truth[probe]["song"]]
        with np.load(solo.fp.checked(CAL/ref["file"],ref["sha256"]),allow_pickle=False) as z:
            f0 = {k:z[k] for k in ROLES}
        x = np.load(solo.fp.checked(CAL/(probe+"-probe.npy"),entry["pcm"]),allow_pickle=False)
        db,good = spectrum(x,np.ones(ref["words"],bool))
        raw[probe] = {role:test(db,good,f0,role,eligible) for role in ROLES}
        rows[probe] = dict(**truth[probe],scores={role:stats(raw[probe][role]) for role in ROLES})
    scores = {}
    for role in ROLES:
        matched = [key for key,v in truth.items() if v["role"]==role]
        other = [key for key,v in truth.items() if v["role"]!=role]
        ok = sum(s["words"]>=10 and s["correct"]>=.5 and s["advantage"]>=.25
                 for k in matched for s in [rows[k]["scores"][role]])
        true = stats(np.concatenate([raw[k][role] for k in matched]))
        false = stats(np.concatenate([raw[k][role] for k in other]))
        gap = true["correct"]-false["correct"] if min(true["words"],false["words"]) else None
        scores[role] = dict(passing_known_probes=ok,of=len(matched),known=true,opposite=false,
                            role_gap_db=gap,passed=bool(ok>=4 and gap is not None and gap>=.5))
    name = "eligible-controls.json" if eligible else "controls.json"
    solo.fp.write(dest/name,dict(protocol=REGISTER,rotation=ROTATION if eligible else None,code=solo.fp.digest(Path(__file__)),
                  probe_seal=PROBES,key=KEY,reference_tracks=F0,probes=rows,calibration=scores))


def interval(halves):
    rng = np.random.default_rng(2026120304)
    counts = np.zeros(2000,dtype=int)
    sums = np.zeros((2000,3))
    for data in halves:
        blocks = data.reshape(-1,50,3)
        selected = rng.integers(len(blocks),size=(2000,len(blocks)))
        sums += np.nansum(blocks,axis=1)[selected].sum(axis=1)
        counts += np.isfinite(blocks[:,:,0]).sum(axis=1)[selected].sum(axis=1)
    vals = sums[counts>0]/counts[counts>0,None]
    if not len(vals):
        return None
    return np.quantile(vals[:,0]-np.maximum(vals[:,1],vals[:,2]),[.025,.975]).tolist()


def radio(eligible,dest):
    calibration_name = "eligible-controls.json" if eligible else "controls.json"
    calibration = json.loads((dest/calibration_name).read_bytes())
    assert calibration["protocol"]==REGISTER and calibration["code"]==solo.fp.digest(Path(__file__))
    assert calibration["rotation"]==(ROTATION if eligible else None)
    seal = pinned(HERE.parent/"queries.json",SUBJECT)
    path = solo.fp.checked(HERE.parent/"mothers-voice-native-0-110s.flac",seal["panels"]["primary"]["flac_sha256"])
    x,sr = sf.read(path,dtype="int16")
    assert sr==32000 and x.shape==(3520000,)
    with np.load(solo.fp.checked(solo.OUT/"queries.npz",seal["all_queries"]),allow_pickle=False) as z:
        mask = ~z["gap-primary"]
    db,good = spectrum(resample_poly(x.astype(float)/32768,1,2),mask)
    stems = solo.OUT/"stems"
    target = json.loads((stems/"target.json").read_bytes())
    assert target["protocol"]==STEM_PROTOCOL
    native = json.loads((stems/"native.json").read_bytes())
    refs = pinned(stems/"reference.json",target["reference_seal"])
    assert refs["native_seal"]==solo.fp.digest(stems/"native.json")
    assert refs["reference_sha256"]=="201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be"
    assert native["mixed_sha256"] in seal["whole_listening_files"].values()
    panels = {}
    for role in ROLES:
        halves = []
        for i,name in enumerate(HALVES):
            segment = slice(i*2750,(i+1)*2750)
            with np.load(solo.fp.checked(stems/f"target-{name}.npz",target["rows"][name]),allow_pickle=False) as z:
                halves.append(test(db[segment],good[segment],{r:z[r] for r in ROLES},role,eligible))
        joint = stats(np.vstack(halves))
        split = {name:stats(data) for name,data in zip(HALVES,halves,strict=True)}
        ci = interval(halves)
        passed = (calibration["calibration"][role]["passed"] and joint["words"]>=75 and
                  all(s["words"]>=25 and s["advantage"]>0 for s in split.values()) and
                  joint["correct"]>=.5 and joint["advantage"]>=.25 and ci is not None and ci[0]>0)
        panels[role] = dict(halves=split,primary=joint,bootstrap_advantage_95_db=ci,passed=bool(passed))
    out = "eligible-results.json" if eligible else "results.json"
    solo.fp.write(dest/out,dict(protocol=REGISTER,rotation=ROTATION if eligible else None,code=solo.fp.digest(Path(__file__)),
            calibration=solo.fp.digest(dest/calibration_name),native_seal=SUBJECT,
            reference_target_seal=solo.fp.digest(stems/"target.json"),panels=panels))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("controls","radio"))
    parser.add_argument("--eligible",action="store_true",help="Rotate through jointly eligible reference notes")
    parser.add_argument("--out",type=Path,default=solo.OUT/"harmonics",help="Directory for fresh result receipts")
    solo.fp.checked(HERE/"protocol.md",REGISTER)
    args = parser.parse_args()
    if args.eligible:
        solo.fp.checked(HERE/"eligible-clock.md",ROTATION)
    args.out.mkdir(parents=True,exist_ok=True)
    {"controls":controls,"radio":radio}[args.action](args.eligible,args.out)
