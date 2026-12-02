"""Fixed source identities, original clocks and isolated-stem label extraction."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = BASE.parents[5]
FIELD = ROOT/"work/dec02-spectrum"
EARLIER = FIELD/"music-period-trajectory/performance-stems"
WORK = EARLIER/"bass-fundamental"
ARCHIVE = EARLIER/"controls.zip"
PROTO = "586d44dcfaa865431a9c66d3a08810fb459b27c2265b6d0994b647d69c9ba903"
ENC = "3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7"
PERIOD = "92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053"
sys.path[:0] = [str(BASE),str(ROOT/"scripts")]
from pitches import pitches,mono16
import kcbs_music_repeat_rate as period

def digest(path):
    with path.open("rb") as fd:
        return file_digest(fd,"sha256").hexdigest()

def checked(path,pin):
    if digest(path)!=pin:
        raise ValueError(f"Changed file: {path}")
    return path

def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def save(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def inventory():
    checked(HERE/"protocol.md",PROTO)
    with ARCHIVE.open("rb") as f:
        assert file_digest(f,"md5").hexdigest()=="dc2bdfac5b46ce742bd60009866758a5"
    with ZipFile(ARCHIVE) as z:
        all_members = sorted(v for v in z.namelist() if v.endswith(".stem.mp4"))
    outputs = []
    seen = set()
    for part in ("train","test"):
        records = []
        for member in all_members:
            if member.split("/")[0]!=part:
                continue
            artist = Path(member).name.split(" - ",1)[0].strip().casefold()
            if artist in seen:
                continue
            seen.add(artist)
            name = sha256(member.encode()).hexdigest()[:16]
            records.append(dict(id=name,member=member,artist=artist,part=part))
            if part=="test" and len(records)==16:
                break
        outputs += records
    return outputs

def read_audio(path,channel):
    b = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-threads","1","-i",str(path),
             "-map",f"0:a:{channel}","-t","7","-ac","2","-ar","44100","-f","f32le","-"])
    signal = np.frombuffer(b,"<f4").reshape(-1,2).mean(axis=1)
    assert 44100<=len(signal)<=7*44100 and np.isfinite(signal).all()
    return signal

def prepare_record(item,targets=False):
    dest = WORK/("studio-held-targets" if targets else "studio-inputs")
    with TemporaryDirectory(dir=WORK) as tmp,ZipFile(ARCHIVE) as archive:
        d = Path(tmp)
        container = d/"original.mp4"
        container.write_bytes(archive.read(item["member"]))
        mix = read_audio(container,0)
        n = min(350,len(mix)*50//44100)
        arrays = {}
        if targets or item["part"]=="train":
            bass = read_audio(container,2)
            arrays["bass"] = pitches(mono16(bass),0.,n,"bass",mono16(mix))
        if targets:
            voice = read_audio(container,4)
            arrays["voice"] = pitches(mono16(voice),0.,n,"voice",mono16(mix))
        if not targets:
            audio = resample_poly(mix,320,441)[:n*640]
            assert len(audio)==n*640
            pcm = np.clip(np.rint(audio*32768),-32768,32767).astype("<i2")
            pcm.tofile(d/"mix.pcm")
            enc = checked(ROOT/"work/evs_gcc_independent/EVS_cod",ENC)
            stream = d/"mix.192"
            subprocess.run([enc,"-q","-max_band","SWB","13200","32",d/"mix.pcm",stream],check=True,capture_output=True)
            g = np.fromfile(stream,"<u2").reshape(n,266)
            assert np.all(g[:,:2]==[0x6b21,264])
            direct = np.zeros((n,33),np.uint8)
            bits = g[:,2:][:,np.repeat(period.VISIBLE,8)]
            assert np.isin(bits,[0x7f,0x81]).all()
            direct[:,period.VISIBLE] = np.packbits(bits==0x81,axis=1)
            arrays.update(words=direct)
        path = dest/(item["id"]+".npz")
        np.savez_compressed(path,**arrays)
        return dict(**item,source=digest(container),file=path.name,sha256=digest(path),words=n,
                    **({"encoded":digest(stream),"mixture_pcm":raw(pcm)} if not targets else {}),
                    **({"reliable_bass_words":int(np.isfinite(arrays["bass"]).sum())} if "bass" in arrays else {}))
