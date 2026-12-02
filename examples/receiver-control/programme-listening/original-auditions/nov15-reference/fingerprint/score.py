"""Search the complete registered clock windows with exact integer Hamming distance."""
import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from seal import AC, HERE, OLD, PROTOCOL, fp, raw, read, save

PRIOR = AC/"music-donor-spectrum/artist-diversity/half-hop"
PRIOR_SCORE = "2e76dc047ed971bdb0a5b6e25fefef5ca4b1bb68c0f3524654d569ca72180b9a"
MEDIA = fp.FIELD/"original-nov15-reference"


def hamming(q, ref):
    placements = np.lib.stride_tricks.sliding_window_view(ref,len(q))
    distances = np.empty(len(placements),np.int32)
    for i in range(0,len(placements),256):
        part = placements[i:i+256]
        distances[i:i+len(part)] = np.bitwise_count(part ^ q).sum(axis=1)
    return distances


def search(q, refs, query_start, origins, step):
    bits = len(q)*32
    by_reference = {k:hamming(q,r) for k,r in refs.items()}
    def row(k,i):
        when = float(i*step)
        err = int(by_reference[k][i])
        return dict(window=k, index=int(i), clip_seconds=when, daily_media_seconds=origins[k]+when,
                    implied_native_zero_clip_seconds=when-query_start,
                    implied_native_zero_media_seconds=origins[k]+when-query_start,
                    differing_bits=err, bit_error=err/bits)
    def best(items):
        return min(items,key=lambda x:(x["differing_bits"],x["window"],x["index"]))
    local = {k:row(k,int(values.argmin())) for k,values in by_reference.items()}
    chosen = best(local.values())
    displacements = []
    for k,scores in by_reference.items():
        avoid = np.abs(np.arange(len(scores))-local[k]["index"])*step < 5.
        eligible = np.flatnonzero(~avoid)
        runner = row(k,int(eligible[scores[eligible].argmin()]))
        displacements.append(runner if k == chosen["window"] else local[k])
        local[k] = dict(best=local[k],best_displaced_5s=runner,placements=len(scores))
    rival = best(displacements)
    margin = (rival["differing_bits"]-chosen["differing_bits"])/bits
    return dict(bits=bits,query_start=query_start,best=chosen,best_competing_placement=rival,
                margin=margin,passes_error=chosen["bit_error"]<.44,passes_margin=margin>=.015,
                by_window=local)


def control():
    native = read(HERE/"queries.json")
    assert native["protocol"]==PROTOCOL and native["clock"]==fp.clock()
    fp.checked(HERE/"queries.npz",native["arrays"])
    old = read(fp.checked(PRIOR/"fingerprint-results.json",PRIOR_SCORE))["panels"]["nov19-duet"]
    old_seal = read(PRIOR/"fingerprint-queries.json")
    item = old_seal["panels"]["nov19-duet"]
    folder = fp.FIELD/"percussion/half-hop/duet-production"
    source = read(folder/"report.json")["files"][0]
    path = fp.checked(folder/source["file"],old_seal["inputs"]["duet"]["wav"])
    sr, signed = wavfile.read(path)
    y = signed[20*32000:60*32000]
    assert sr==32000 and len(y)==40*sr and raw(y)==item["pcm"]
    q = fp.fingerprint(samples=y)
    assert raw(q)==item["fingerprint"]
    known = read(OLD/"solo/catalogue.json")
    with np.load(fp.checked(fp.OUT/"solo/catalogue.npz",known["fingerprints"])) as z:
        refs = dict(z)
    assert len(refs)==20
    result = search(q,refs,0,{k:0 for k in refs},native["clock"]["step_seconds"])
    b, r = result["best"],result["best_competing_placement"]
    assert (b["window"],b["differing_bits"]) == (old["iq"]["best"]["track"],old["iq"]["best"]["differing_bits"])
    assert (r["window"],r["differing_bits"]) == (old["iq"]["best_incorrect_track"]["track"],
                                                old["iq"]["best_incorrect_track"]["differing_bits"])
    passed = (b["window"]=="170940" and abs(b["clip_seconds"]-3.96)<=.5 and
              result["passes_error"] and result["passes_margin"])
    if not passed:
        raise ValueError("Independent duet control failed the registered fingerprint criteria")
    save(HERE/"control.json",dict(passed=passed,model="Longing Is My Happiness, published archive 170940",
         expected_seconds=3.96,query_sha256=raw(q),source_wav_sha256=fp.digest(path),catalogue=known["fingerprints"],
         original_query_seal=fp.digest(HERE/"queries.json"),code=fp.digest(Path(__file__)),receipt=PRIOR_SCORE,
         result=result))


def evaluate(which):
    control_result = read(HERE/"control.json")
    assert control_result["passed"] and control_result["code"] == fp.digest(Path(__file__))
    fp.checked(HERE/"queries.json",control_result["original_query_seal"])
    native = read(HERE/"queries.json")
    assert native["protocol"]==PROTOCOL and native["clock"]==fp.clock()
    ledger = read(MEDIA/"reference.json")
    labels = ("utc","kst") if which=="primary" else ("utc-hourly","kst-hourly")
    if which!="primary" and not (HERE/"primary.json").is_file():
        raise ValueError("Complete and seal primary scoring before the hourly sensitivity")
    origins, refs, checks = {}, {}, {}
    for k in labels:
        entry = ledger["windows"][k]
        spec = entry["stereo"]
        assert (spec["rate"],spec["channels"],spec["sample_frames"]) == (48000,2,19200000)
        ref = fp.checked(MEDIA/spec["file"],spec["sha256"])
        codes = fp.fingerprint(path=ref)
        origins[k],refs[k] = entry["media_seconds"][0],codes
        checks[k] = dict(file=spec["file"],sha256=spec["sha256"],media_start=origins[k],
                         fingerprint=raw(codes),codes=len(codes))
    panels = {}
    with np.load(fp.checked(HERE/"queries.npz",native["arrays"])) as z:
        for key, row in native["queries"].items():
            q = z[key]
            assert raw(q)==row["fingerprint_sha256"]
            result = search(q,refs,row["start_seconds"],origins,native["clock"]["step_seconds"])
            result["best"]["seconds_from_nominal_native_zero"] = result["best"]["implied_native_zero_clip_seconds"]-100
            panels[key]=result
    pairs = []
    for a,b in combinations(panels,2):
        x,y = panels[a],panels[b]
        same = x["best"]["window"]==y["best"]["window"]
        separation = abs(x["best"]["implied_native_zero_media_seconds"]-y["best"]["implied_native_zero_media_seconds"])
        pairs.append(dict(queries=[a,b],same_window=same,implied_offset_difference_seconds=separation,
                     qualifies=bool(same and separation<=.5 and all(
                         p["passes_error"] and p["passes_margin"] for p in (x,y)))))
    save(HERE/(which+".json"),dict(protocol=PROTOCOL,query_seal=fp.digest(HERE/"queries.json"),
          control=fp.digest(HERE/"control.json"),references=checks,reference_manifest=fp.digest(MEDIA/"reference.json"),
          code=fp.digest(Path(__file__)),panels=panels,pairs=pairs,fingerprint_confirmation=any(p["qualifies"] for p in pairs)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("control","primary","sensitivity"))
    stage = parser.parse_args().stage
    fp.checked(HERE.parent/"comparison-protocol.md",PROTOCOL)
    if stage=="control":
        control()
    else:
        evaluate(stage)
