"""Replay the frozen alternate on direct packets from an independently run ordinary IQ listener."""
import argparse
from pathlib import Path
import numpy as np
import soundfile as sf

from harmonics import HERE, h, render
from estimate_kcbs_speech import observed
from hashlib import sha256

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("normal",type=Path,help="directory produced by the ordinary November 27 single-IQ listening command")
    args=parser.parse_args()
    out=args.normal
    rep=h.read(out/"report.json");wire=h.read(out/"radio/report.json")
    fit=h.read(HERE/"fit.json");seal=h.read(HERE/"forecasts.json")["cases"]["3205"]
    selected=wire.get("diversity",{})
    record=selected if selected.get("status")=="combined" else wire
    native=h.artist.checked(out/"radio"/record["direct_slots"]["file"],rep["music"]["projection_sha256"])
    ticks,words=observed(native)
    item,=rep["music"]["files"]
    baseline,rate=sf.read(h.artist.checked(out/item["file"],item["sha256"]),dtype="int16")
    baseline=baseline.reshape(-1,640)
    assert rate==32000 and rep["consumed_sample_pairs"]==360000
    assert item["received_ranges"]==[[0,len(words)]] and len(ticks)==len(baseline)==1320 and np.all(np.diff(ticks)==1)
    with np.load(h.artist.checked(HERE/"weights.npz",fit["weights"])) as z:
        candidate,info=render(baseline,words,dict(z),fit["strength"])
    fn=lambda y:sha256(np.asarray(y,dtype="<i2").tobytes()).hexdigest()
    outcomes={k:fn(y) for k,y in {"baseline":baseline,**candidate}.items()}
    assert outcomes==seal["signed"] and int(ticks[0])==seal["first"]
    excerpt=HERE/"nov27-pair-contrast.flac"
    signed=candidate["corrected"][120:720].ravel()
    sf.write(excerpt,signed,rate,subtype="PCM_16")
    test,sr=sf.read(excerpt,dtype="int16")
    np.testing.assert_array_equal(test,signed);assert sr==rate
    h.write(HERE/"iq-replay.json",dict(iq=rep["iq_sha256"],pairs=rep["consumed_sample_pairs"],
        native=h.digest(native),first=int(ticks[0]),direct_words=len(ticks),complete_evs=rep["verified_audio_words"],
        samples=baseline.size,signed=outcomes,analysis=info,excerpt=h.digest(excerpt),
        mode="independent ordinary IQ receiver followed by frozen reconstruction",code=h.digest(Path(__file__))))

if __name__=="__main__":
    main()
