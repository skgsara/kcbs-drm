"""Independently recount every Hamming distance on the saved solo queries."""
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

from solo import HERE, OUT, PANELS, REGISTER, TARGET, checked_codes, fp, read_json
import independent


def run():
    result = read_json(OUT/"results.json")
    seal, queries = checked_codes()
    catalogue = read_json(OUT/"catalogue.json")
    if (result["queries"]!=fp.digest(OUT/"queries.json") or result["catalogue"]!=fp.digest(OUT/"catalogue.json")
        or result["protocol"]!=REGISTER or catalogue["queries"]!=result["queries"]):
        raise ValueError("The completed score and sealed files disagree")
    with np.load(fp.checked(OUT/"catalogue.npz",catalogue["fingerprints"]),allow_pickle=False) as data:
        refs = {k:data[k] for k in data}
    step = seal["clock"]["step_seconds"]
    rng = np.random.default_rng(20261202)
    results = {}
    with queries:
        for name,(a,b) in PANELS.items():
            tested = result["panels"][name]
            query = queries[name]
            sources = {k:f for k,f in refs.items() if len(f)>=len(query)}
            iq = independent.published_matches(query,sources,tested,step)
            if "shuffled_minimum_differing_bits" in tested:
                iq["shuffled"] = independent.shuffled(query,sources,tested["shuffled_minimum_differing_bits"],step,rng=rng)
            # Independently crop and telephone-filter the complete published
            # performance, using only the sealed, fixed frame mask for gap placement.
            at = 147.95+a
            path = fp.FIELD/"nov19-received-period/reference/173139-audio.wav"
            fp.checked(path,result["reference_performance_sha256"])
            sr = sf.info(path).samplerate
            wave, fs = sf.read(path,start=round(at*sr),frames=round((b-a)*sr),always_2d=True)
            assert fs==sr and len(wave)==(b-a)*sr
            y = sosfilt(butter(4,(300,3400),fs=sr,output="sos",btype="bandpass"),wave.mean(axis=1))
            # For 48k files, a 20 ms native word occupies exactly 960 samples.
            assert sr%50==0
            y[np.repeat(queries["gap-"+name],sr//50)] = 0
            positive = fp.fingerprint(samples=y*32768,sr=sr)
            pos = dict(target=TARGET,target_seconds=at,iq=tested["positive"])
            pos_refs = {k:f for k,f in refs.items() if len(f)>=len(positive)}
            control = independent.published_matches(positive,pos_refs,pos,step)
            results[name]=dict(iq=iq,telephone_positive=control)
    fp.write(OUT/"independent.json",dict(protocol=REGISTER,score_sha256=fp.digest(OUT/"results.json"),verifier=fp.digest(Path(__file__)),
        integer_search=fp.digest(Path(independent.__file__)),tested=results))


if __name__ == "__main__":
    run()
