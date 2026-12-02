"""Evaluate the corrected listener on two historically fixed supplementary native spans."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import halfhop as h
import additional as previous


def run():
    register = "50e0667f16a5b117825fd908f0a809c63fa24306dc40b5940d74a4c91f84a392"
    h.artist.checked(h.HERE/"compatibility.md",register)
    old = h.read(previous.HERE/"additional.json")
    ext = h.read(previous.EXTENDED/"results.json")
    with TemporaryDirectory() as tmp:
        truth = previous.load_historical(Path(tmp)/"historical.npz")
    row = h.read(h.HERE/"forecasts.json")["forecasts"]["3205"]
    arms = ("baseline","corrected","renderer","shuffle")
    with np.load(h.artist.checked(h.OUT/"forecasts"/row["file"],row["sha256"])) as z:
        waves = {k:z[k] for k in arms}
    panels = {}
    spans = [np.arange(a,b) for a,b in old["extra_spans"]]
    for j,ids in enumerate([*spans,np.concatenate(spans)]):
        name = "pooled" if j==len(spans) else f"{ids[0]}-{ids[-1]+1}"
        cal = ext["pooled_primary"]["3205"] if j==len(spans) else ext["primary_passages"][j]["receivers"]["3205"]
        ix = truth["ids"][ids]-row["first_native_word"]
        assert np.all(truth["good"][ids]) and min(ix)>=0 and max(ix)<row["words"]
        errors = previous.spectral_rows({k:y[ix] for k,y in waves.items()},truth["pcm"][ids])
        scores = {k:float(x.mean()) for k,x in errors.items()}
        assert abs(scores["baseline"]-old["extra"][name]["lsd_db"]["augmented_bass"])<.00001
        panels[name] = dict(words=len(ix),evidence=dict(Counter(truth["classes"][ids].tolist())),errors_db=scores,
                             threshold_25_db=cal["additional_erasure_calibration"]["25"]["mean_db"])
    h.write(h.HERE/"additional-spans.json",dict(protocol=register,scorer=h.digest(Path(__file__)),forecast=row["sha256"],
                           prior_selection=h.digest(previous.EXTENDED/"results.json"),earlier_waveform=h.digest(previous.HERE/"additional.json"),
                           panels=panels))


if __name__=="__main__":
    run()
