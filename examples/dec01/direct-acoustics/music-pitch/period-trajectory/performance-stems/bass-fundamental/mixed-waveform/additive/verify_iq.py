"""Compare the independently acquired IQ rendering with every sealed signed sample."""
from pathlib import Path
import numpy as np
import soundfile as sf

import partial as a
from partial import s,c
import access


def main():
    root=a.WORK/"fresh-3205"
    data=s.read(root/"report.json")
    r=access.cases()["3205"]
    assert data["iq"]==r["iq"] and data["pairs"]==r["pairs"]==360000
    assert data["direct_projection"]==r["source"]
    row,=data["files"]
    samples,fs=sf.read(s.checked(root/row["file"],row["sha256"]),dtype="int16")
    sealed,mask=access.waves(r,["candidate"])
    assert fs==32000 and row["first"]==r["first"] and row["words"]==len(mask) and row["received_ranges"]==[[0,1320]]
    np.testing.assert_array_equal(samples,sealed["candidate"].ravel())
    s.save(a.HERE/"fresh-iq.json",dict(protocol=a.REG,source=data["iq"],pairs=data["pairs"],native=data["direct_projection"],
       verified_complete_evs_words=data["verified_evs_words"],words=row["words"],samples=len(samples),
       independent_signed_wav=row["sha256"],sealed_signed_sample_digest=s.raw(samples),
       original_signed_wav=row["prior"],report=s.digest(root/"report.json"),entry=s.digest(a.HERE/"receive.py"),
       verifier=s.digest(Path(__file__))))


if __name__=="__main__":
    main()
