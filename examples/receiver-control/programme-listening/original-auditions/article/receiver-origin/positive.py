"""Verify sensitivity on an unchanged 3205 rendition passed through MP3 encoding."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from active import active, measure
from evaluate import FIELD, HERE, FS, Search, digest, features, panel, pcm


def main():
    target = FIELD / "fade-recovery/delivered/3205/music-001.wav"
    assert digest(target) == "de2338815a93f5684fb77b390c91738eda925b76a0adbed496c0f2ef39eb88af"
    with TemporaryDirectory() as tmp:
        excerpt = Path(tmp) / "control.mp3"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-ss","109.18","-i",str(target),
                        "-t","79.60","-ar","44100","-ac","1","-c:a","libmp3lame","-b:a","64k",
                        "-map_metadata","-1",str(excerpt)],check=True)
        raw_target = features(pcm(target,FS))
        raw_excerpt = features(pcm(excerpt,FS))
        rows = {m:panel(Search(v,m),raw_excerpt[m]) for m,v in raw_target.items()}
        shape = measure(active(excerpt),active(target))
        doc=dict(software_positive_only=True,code=digest(Path(__file__)),target=digest(target),
                 offset_seconds=109.18,encoded_sha256=digest(excerpt),
                 summary={k:{label:row[label] for label in ("local_offset_s","qualified","discovery_tiles","held_tiles")}
                          for k,row in rows.items()}, active_shape=shape)
        assert rows["wave"]["qualified"] and abs(rows["wave"]["local_offset_s"]-109.18)<.001
        assert shape["qualified"]
    (HERE/"positive-results.json").write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
