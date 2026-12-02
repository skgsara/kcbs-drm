"""Native audio, current model identities and independent studio source inventory."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import study as s
import notes
from estimate_kcbs_speech import observed
import listen_kcbs_iq as listen

WORK = s.WORK/"mixed-waveform"
REG = "1117b2b471dbd8e8aa0fba42bdb39383e382fcbe5b23975e23432823f438750c"
ART = listen.MUSIC
HALF = ART/"half-hop"
HWORK = s.FIELD/"music-artist-diversity/half-hop"
MS = listen.playback_module("learned_tonal_carrier",HALF/"half_hop_runtime.py")


def register():
    s.checked(HERE/"protocol.md",REG)
    fit = s.read(s.HERE/"fit.json")
    assert fit["forecaster"]==s.digest(s.HERE/"notes.py") and fit["model"]=="b1edf2a6455b4def535e8ec46f2de38618fb27c20951e2ace05afb69a9cc79b5"


def assets():
    fit = s.read(s.HERE/"fit.json")
    with np.load(s.checked(s.HERE/"model.npz",fit["model"]),allow_pickle=False) as z:
        weights = dict(z)
    return (MS.load_models(),s.period.load_model(s.checked(s.ROOT/"models/kcbs-music-repeat-rate-v1.npz",s.PERIOD)),weights)


def inventory():
    out = s.read(s.HERE/"studio.json")["sources"]
    records = [dict(r,role="training" if r["part"]=="train" else "development") for r in out]
    seen = {r["artist"] for r in out}
    with ZipFile(s.ARCHIVE) as archive:
        members = sorted(n for n in archive.namelist() if n.startswith("test/") and n.endswith(".stem.mp4"))
    extra = []
    for member in members:
        artist = Path(member).name.split(" - ",1)[0].strip().casefold()
        if artist in seen:
            continue
        seen.add(artist)
        extra.append(dict(id=sha256(member.encode()).hexdigest()[:16],artist=artist,member=member,part="test",role="hold"))
        if len(extra)==16:
            break
    return records+extra
