"""Seal the current single-IQ speech estimate and apply the registered recognizers."""
import argparse
import hashlib
from pathlib import Path
import sys

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import recognize as core
import score as stats

PROTO = "52cbebfe5e5a56b7a22e541a010c648a466eca2b5884356f774e6f49c981e58c"
REPORT = "d772c433cd117c90c5e26e3c27bda5538e2bbcb8f64da323848d9aa955b8f336"
BASE = core.FIELD / "narrow-runtime/original-3205"
WORK = core.WORK / "narrow-lines"


def run():
    report = core.read(core.checked(BASE / "report.json", REPORT))
    prior = core.read(core.checked(core.FIELD / "broadcast-prosody/current-3205/report.json", core.REPORT))
    assert report["iq_sha256"] == prior["iq_sha256"]
    current, = report["speech"]["files"]
    old, = prior["speech"]["files"]
    assert (current["first_native_tick"], current["first_slot"]) == (old["first_native_tick"], old["first_slot"])
    previous = core.read(core.HERE / "query.json")
    original_raw = core.read(core.checked(core.WORK / "query.json", previous["raw_sha256"]))
    def received(item):
        return {i for start,n in item["received_ranges"] for i in range(start,start+n)}
    before, after = received(old), received(current)
    assert before <= after and len(after) == 8376
    source = core.checked(BASE / current["file"], current["sha256"])
    wave, rate = sf.read(source,dtype="int16")
    old_wave, _ = sf.read(core.checked(core.FIELD/"broadcast-prosody/current-3205"/old["file"], old["sha256"]),dtype="int16")
    assert wave.shape == old_wave.shape == (6297600,) and rate == 32000
    x = resample_poly(wave.astype(float)/32768,1,2)
    decode, signatures = core.models()
    chunks, comparisons = {}, {}
    for i in range(8):
        start = i * core.DURATION
        left = max(0, start-core.CONTEXT)
        right = min(len(x), start+core.DURATION+core.CONTEXT)
        segment = x[left:right]
        gain = min(.1/max(1e-12,np.sqrt(np.mean(segment**2))),.95/max(1e-12,np.max(abs(segment))))
        pcm = np.rint(32768*gain*segment).astype("<i2")
        tokens = decode(pcm)
        record = dict(left=left/core.RATE, right=right/core.RATE, center=[start/core.RATE,(start+core.DURATION)/core.RATE],
                      pcm=hashlib.sha256(pcm.tobytes()).hexdigest(),tokens=tokens)
        chunks[i] = record
        baseline = original_raw["chunks"][str(i)]
        comparisons[i] = dict(changed_signed_samples=int(np.count_nonzero(wave[2*start:2*(start+core.DURATION)] != old_wave[2*start:2*(start+core.DURATION)])),
                              same_pcm=record["pcm"] == baseline["pcm"],same_ctc=tokens["ctc"] == baseline["tokens"]["ctc"],
                              same_vosk=tokens["vosk"] == baseline["tokens"]["vosk"],same_ctc_labels=tokens["ctc_labels"] == baseline["tokens"]["ctc_labels"])
        print("sealed current core",i,flush=True)
    WORK.mkdir(exist_ok=True)
    core.save(WORK/"query.json",dict(chunks=chunks))
    core.save(HERE/"query.json",dict(protocol=core.PROTO,current_protocol=PROTO,code=core.digest(Path(__file__)),
              source=current["sha256"],iq=report["iq_sha256"],report=REPORT,models=signatures,
              raw_sha256=core.digest(WORK/"query.json"),chunk_pcm={i:r["pcm"] for i,r in chunks.items()},
              first_native_word=current["first_native_tick"]*20 + current["first_slot"],added_word_offsets=sorted(after-before),
              received_ranges=current["received_ranges"],compared_to_previous=comparisons))


def score():
    checked = core.read(core.HERE/"archive.json")
    assert checked["query_seal"] == core.digest(core.HERE/"query.json")
    receiver, _ = stats.load("query", HERE, WORK)
    archive, _ = stats.load("archive")
    panels = {}
    for lo,hi in stats.HALVES:
        off = {}
        for shift in stats.OFFSETS:
            indexes = {"r-"+m:stats.index(receiver[m],lo,hi,0) for m in ("ctc","vosk")}
            indexes.update({"a-"+m:stats.index(archive[m],lo,hi,shift) for m in ("ctc","vosk","whisper")})
            corroboration = [("r-ctc","r-vosk","a-whisper","a-"+m) for m in ("ctc","vosk")]
            pairs = {(a,b) for a in ("r-ctc","r-vosk") for b in ("a-ctc","a-vosk","a-whisper")}
            off[shift] = dict(strict=stats.summary(stats.match(indexes,corroboration)),
                              paired={','.join(pair):len(stats.match(indexes,[pair])) for pair in sorted(pairs)})
            if shift == 0:
                off[0]["receiver_pair"] = stats.summary(stats.match(indexes,[("r-ctc","r-vosk")]))
                off[0]["receiver_eligible"] = {m:sum(map(len,indexes["r-"+m].values())) for m in ("ctc","vosk")}
        passed = stats.gated(off[0]["strict"],[off[s]["strict"]["events"] for s in stats.OFFSETS[1:]],2)
        panels[f"{lo:g}-{hi:g}"] = dict(clocks=off,passes=passed)
    core.save(HERE/"results.json",dict(protocol=PROTO, code=core.digest(Path(__file__)), scorer=core.digest(Path(stats.__file__)),
              query=core.digest(HERE/"query.json"), archive=core.digest(core.HERE/"archive.json"), panels=panels))
    for k,v in panels.items():
        print(k,v["clocks"][0],v["passes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["query","compare"])
    core.checked(HERE/"protocol.md",PROTO)
    if parser.parse_args().stage == "query":
        run()
    else:
        score()
