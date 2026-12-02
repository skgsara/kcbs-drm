"""Repeat the fixed three-performance, twenty-track search on the revised production WAVs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[2]/"music-pitch/period-trajectory/pcm-fingerprints"
sys.path.insert(0,str(OLD))
import fingerprint as fp
import independent

PERC = fp.FIELD/"percussion/half-hop"
REGISTER = "50e0667f16a5b117825fd908f0a809c63fa24306dc40b5940d74a4c91f84a392"
MODEL = "704ad41d9ccd80068ddbc6d55f0481d67d5fff0ac21ecc5a25e9518490575b40"
PINS = {"instrumental":"60e66b97b7983faadcecb7b1376d2a83f6da27b9eb40b16cf42f31f752684068",
        "duet":"1880a697fd03507e540ee16cde1030d99b805b4ae64f3d4034577bc8f3ce97f9",
        "solo":"e9345ca1faace7fb011cf9c015571606e165ae9a601a9ea682a8bc8502c0fe25"}
PANELS = {"nov27-whole":("instrumental",0,1320),"nov19-duet":("duet",1000,2000),
          "nov27-first":("instrumental",120,600),"nov27-second":("instrumental",720,600),
          "primary":("solo",0,5500),"adjacent":("solo",5500,750),"first-half":("solo",0,2750),"second-half":("solo",2750,2750)}
OUT = fp.FIELD/"music-artist-diversity/half-hop/fingerprints"


def read(path):
    return json.loads(path.read_bytes())


def freeze():
    OUT.mkdir(parents=True,exist_ok=False)
    inputs,waves,masks = {},{},{}
    for key,pin in PINS.items():
        folder = PERC/(key+"-production")
        report = read(folder/"report.json")
        item, = report["files"]
        path = fp.checked(folder/item["file"],pin)
        wave,sr = sf.read(path,dtype="int16")
        assert item["sha256"]==pin and sr==32000 and len(wave)==item["timeline_slots"]*640
        waves[key] = wave
        mask = np.zeros(item["timeline_slots"],dtype=bool)
        for start,n in item["received_ranges"]:
            mask[start:start+n] = True
        assert mask.sum()==report["received_slots"] and not wave.reshape(-1,640)[~mask].any()
        inputs[key] = dict(wav=pin,report=fp.digest(folder/"report.json"),projection=report["projection_sha256"],
                           native_first=item["first_native_tick"]*20+item["first_slot"],words=len(mask),received=int(mask.sum()))
        masks[key] = mask
    arrays,rows = {},{}
    for name,(key,lo,n) in PANELS.items():
        y = waves[key][lo*640:(lo+n)*640]
        gaps = ~masks[key][lo:lo+n]
        prior = fp.OUT/("solo" if key=="solo" else "")/"queries.npz"
        with np.load(prior,allow_pickle=False) as z:
            np.testing.assert_array_equal(gaps,z["gap-"+name])
        codes = fp.fingerprint(samples=y)
        arrays[name],arrays["gap-"+name] = codes,gaps
        rows[name] = dict(seconds=n/50,received=int((~gaps).sum()),gap=int(gaps.sum()),codes=len(codes),
                         native_first=inputs[key]["native_first"]+lo,pcm=sha256(y.tobytes()).hexdigest(),
                         fingerprint=sha256(codes.tobytes()).hexdigest())
    np.savez(OUT/"queries.npz",**arrays)
    report = dict(protocol=REGISTER,model=MODEL,code=fp.digest(Path(__file__)),inputs=inputs,panels=rows,
                  clock=fp.clock(),arrays=fp.digest(OUT/"queries.npz"))
    fp.write(OUT/"queries.json",report)
    (HERE/"fingerprint-queries.json").write_bytes((OUT/"queries.json").read_bytes())


def score():
    native = read(OUT/"queries.json")
    assert native["protocol"]==REGISTER and native["clock"]==fp.clock()
    cat_seal = read(OLD/"solo/catalogue.json")
    with np.load(fp.checked(fp.OUT/"solo/catalogue.npz",cat_seal["fingerprints"]),allow_pickle=False) as z:
        refs = dict(z)
    prior = read(OLD/"results.json")
    solo = read(OLD/"solo/results.json")
    paths = fp.sources()
    for label,arr in refs.items():
        assert sha256(arr.tobytes()).hexdigest()==prior["references"][label]["fingerprint_sha256"]
        fp.checked(paths[label],prior["references"][label]["source_sha256"])
    assert len(refs)==20
    led = {}
    rng = np.random.default_rng(20261202)
    step = native["clock"]["step_seconds"]
    with np.load(fp.checked(OUT/"queries.npz",native["arrays"]),allow_pickle=False) as data:
        for name,(key,lo,n) in PANELS.items():
            if name=="primary":
                rng = np.random.default_rng(20261202)
            old = solo["panels"][name] if key=="solo" else prior["results"][name]
            track,t = old["target"],old["target_seconds"]
            q,gaps = data[name],data["gap-"+name]
            allowed = {k:r for k,r in refs.items() if len(r)>=len(q)}
            cat = fp.Catalogue(allowed)
            native_score = fp.compare(q,cat,track,t,step)
            with sf.SoundFile(paths[track]) as handle:
                sr = handle.samplerate
                handle.seek(round(t*sr))
                reference = handle.read(round(n*sr/50),always_2d=True).mean(1)
            val = sosfilt(butter(4,[300,3400],btype="bandpass",fs=sr,output="sos"),reference)
            val[gaps[np.minimum(np.arange(len(val))*50//sr,len(gaps)-1)]] = 0
            positive = fp.fingerprint(samples=32768*val,sr=sr)
            control = fp.compare(positive,cat,track,t,step)
            assert control==old["positive"]
            rec = dict(target=track,target_seconds=t,iq=native_score,positive=control)
            rec["independent"] = independent.published_matches(q,allowed,rec,step)
            rec["control_independent"] = independent.published_matches(positive,allowed,dict(target=track,target_seconds=t,iq=control),step)
            passed = native_score["correct_within_half_second"] and control["correct_within_half_second"]
            primary = name in ("nov27-whole","nov19-duet","primary","adjacent")
            if primary and passed:
                length = round(2/step)
                blocks = [q[j:j+length] for j in range(0,len(q),length)]
                null = []
                for _ in range(99):
                    shuffled = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
                    null.append(min(int(v.min()) for v in cat.errors(shuffled).values()))
                rec["shuffled_best_differing_bits"] = null
                passed = native_score["best"]["differing_bits"]<min(null)
            rec["passes_registered_clock_and_controls"] = bool(passed)
            led[name] = rec
    obj = dict(protocol=REGISTER,model=MODEL,queries=fp.digest(OUT/"queries.json"),catalogue=cat_seal["fingerprints"],
               old_studies=[fp.digest(OLD/"results.json"),fp.digest(OLD/"solo/results.json")],code=fp.digest(Path(__file__)),
               integer_verifier=fp.digest(Path(independent.__file__)),panels=led)
    fp.write(OUT/"results.json",obj)
    (HERE/"fingerprint-results.json").write_bytes((OUT/"results.json").read_bytes())


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("freeze","score"))
    fp.checked(HERE/"compatibility.md",REGISTER)
    {"freeze":freeze,"score":score}[p.parse_args().stage]()
