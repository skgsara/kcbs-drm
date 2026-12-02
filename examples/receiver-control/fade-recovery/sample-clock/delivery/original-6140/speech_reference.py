"""Reconstruct station speech from a fresh research transport and compare every signed sample."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/"scripts/listen_kcbs_iq.py").is_file())
STUDY=ROOT/"examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer"


def synthesis(projection,temp):
    sys.path.insert(0,str(STUDY))
    from freeze_transfer import adjusted, design, digest, prep, station_baseline
    from estimate import observation
    reference=json.loads((HERE/"reference.json").read_bytes())
    delivery=json.loads((HERE/"results.json").read_bytes())
    assert digest(projection)==reference["native"]["hashes"]["direct-slots.npz"]
    origin=reference["audio"]["origin"]
    count=reference["audio"]["samples"]//640
    words,masks,_=observation(projection,origin,count)
    carrier,report=prep.carrier(temp,projection,words,masks,origin,station_baseline())
    x,active,pitch,_,base=design(carrier,projection,origin)
    restored,health=adjusted(x,active,pitch,base,"received")
    current=delivery["audio"]["speech"]
    path=ROOT/current["lossless_file"]
    assert digest(path)==current["lossless_sha256"]
    signed,rate=sf.read(path,dtype="int16")
    assert rate==32000 and len(signed)==count*640
    np.testing.assert_array_equal(restored,signed)
    assert sha256(signed.astype("<i2",copy=False)).hexdigest()==current["signed_pcm_sha256"]
    start=reference["audio"]["excerpt_start"]
    excerpt=signed[(start-origin)*640:(start+600-origin)*640]
    audio=HERE/"6140-restored-speech-12s.flac"
    sf.write(audio,excerpt,32000,subtype="PCM_16")
    comparison,rate=sf.read(audio,dtype="int16")
    assert rate==32000 and np.array_equal(comparison,excerpt)
    new=restored.reshape(-1,640)[np.asarray(reference["direct"]["extra_words"])-origin]
    results=dict(source=delivery["input_sha256"],native=reference["native"]["hashes"]["direct-slots.npz"],
        carrier=report,carrier_signed_wav_sha256=digest(carrier),station_health=health,first_word=origin,
        independently_matched_samples=len(restored),direct_word_gaps_silent=bool(not restored.reshape(-1,640)[masks.sum(1)<22].any()),
        new_words=len(new),new_word_mode_counts=delivery["new_word_modes"],restored_nonzero_samples=int(np.count_nonzero(new)),
        signed_pcm_sha256=current["signed_pcm_sha256"],excerpt_start=start,excerpt=audio.name,excerpt_sha256=digest(audio),
        reference_code=digest(Path(__file__)),full_station_transform=digest(STUDY.parents[1]/"envelope-diagnostic/station-adaptation/freeze_station.py"))
    assert results["direct_word_gaps_silent"]
    (HERE/"speech-reference.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    if len(sys.argv)==3:
        synthesis(Path(sys.argv[1]),Path(sys.argv[2]))
    else:
        from reference import CLOCK,independent_transport,pilot
        with TemporaryDirectory(dir=os.environ.get("TMPDIR")) as scratch:
            temp=Path(scratch)
            now,_,_,_=independent_transport(temp,pilot.read(CLOCK/"guard-harmonics/pilot-native.json"))
            subprocess.run([sys.executable,"-B",str(Path(__file__)),str(now/"direct-slots.npz"),str(temp)],check=True)
