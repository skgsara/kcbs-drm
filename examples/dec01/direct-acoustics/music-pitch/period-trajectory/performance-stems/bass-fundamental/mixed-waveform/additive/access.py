"""Recover signed mixed PCM from a sealed int32 difference and the incumbent signed waveform."""
import numpy as np

import partial as a
from partial import c,s


def cases():
    own = s.read(a.HERE/"forecasts.json")
    before = s.read(c.HERE/"forecasts.json")["cases"]
    assert set(own["cases"])==set(before)
    return {name:dict(row,baseline_archive=before[name]["file"],baseline_archive_sha256=before[name]["sha256"])
            for name,row in own["cases"].items()}


def waves(row,which=a.ARMS):
    with np.load(s.checked(c.WORK/"forecasts"/row["baseline_archive"],row["baseline_archive_sha256"])) as z:
        base = z["baseline"]
    assert s.raw(base)==row["original_pcm"]
    result = {"baseline":base} if "baseline" in which else {}
    with np.load(s.checked(a.WORK/"forecasts"/row["file"],row["sha256"])) as z:
        mask = z["received"]
        for k in which:
            if k=="baseline":continue
            restored = base.astype(np.int32)+z[k]
            assert (restored>=-32768).all() and (restored<=32767).all() and not restored[~mask].any()
            result[k] = restored.astype("<i2")
    return result,mask
