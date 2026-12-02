"""Verify every sealed waveform before opening either independent listening reference."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"estimator"))
from score import checked, held_scores, radio_scores, read, save, sha, verified_waves

def main():
    manifest=HERE/"forecasts.json"
    digest=sha(manifest)
    seal=read(manifest)
    for item,pin in (("model.npz","model"),("forecast_fields.py","code"),("protocol.md","protocol")):
        checked(HERE/item,seal[pin])
    waves,levels=verified_waves(seal)
    cohorts={k:held_scores(k,waves[k]) for k in ("kss","fleurs")}
    radio,refs=radio_scores(waves["nov28"])
    gates=dict(
        positive_held_medians=all(v["paired_median"]>0 for v in cohorts.values()),
        both_primary_beat_both=all(v["primary_beats_both"] for v in radio.values()),
        mean_primary_gain=all(v["primary_mean_gain"]>=.005 for v in radio.values()),
        held_clock_transfer=all(v["secondary_duration_weighted_gain"]>0 for v in radio.values()),
        silent_words_and_headroom=all(a["filled_silent_words"]==a["rails"]==0 and a["peak"]<=31456
              for s in levels.values() for k,a in s.items() if k!="baseline"))
    checked(manifest,digest)
    save(HERE/"results.json",dict(seal=digest,scorer=sha(Path(__file__)),references=refs,levels=levels,
        cohorts=cohorts,radio=radio,gates=gates,qualified=all(gates.values())))

if __name__=="__main__":
    main()

