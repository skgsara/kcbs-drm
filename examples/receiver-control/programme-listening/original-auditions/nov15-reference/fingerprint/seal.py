"""Seal four unedited single-IQ Chromaprint queries and both waveform clocks."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
AC = ROOT/"examples/dec01/direct-acoustics"
OLD = AC/"music-pitch/period-trajectory/pcm-fingerprints"
sys.path.insert(0,str(OLD))
import fingerprint as fp

PROTOCOL = "a7b2f325e89f4725684669144fc6815ce4db11b61c1f2f33cdb63332aee56363"
ORIGINAL = fp.FIELD/"broadcast-prosody/current-3205"
REPLAY = HERE.parents[1]/"current/replays.json"
MUSIC = "7e2d1b57b0cdc2fd2b88244ff41d5035fe9d7ef98446f1431bf0ab101844cea8"


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n")


def raw(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def main():
    fp.checked(HERE.parent/"comparison-protocol.md",PROTOCOL)
    old = read(REPLAY)["3205"]
    report = read(fp.checked(ORIGINAL/"report.json",old["report_sha256"]))
    assert old["iq"] == report["iq_sha256"] and old["whole_wavs"]["music"]["wav_sha256"] == MUSIC
    waves, checks = {}, {}
    for key in ("music","speech"):
        item, = report[key]["files"]
        path = fp.checked(ORIGINAL/item["file"], old["whole_wavs"][key]["wav_sha256"])
        rate,y = wavfile.read(path)
        assert y.dtype == np.int16 and y.ndim == 1 and len(y)==9840*640 and rate==32000
        assert old["whole_wavs"][key]["signed_pcm_sha256"] == raw(y)
        waves[key] = y
        checks[key] = dict(file=item["file"], wav=fp.digest(path), pcm=raw(y))
    music,speech = [report[k]["files"][0] for k in ("music","speech")]
    assert music["received_ranges"] == speech["received_ranges"]
    valid = np.zeros(music["timeline_slots"],bool)
    for lo,n in music["received_ranges"]:
        valid[lo:lo+n] = True
    assert valid.sum()==8368 and all(not v.reshape(-1,640)[~valid].any() for v in waves.values())
    first = music["first_native_tick"]*20 + music["first_slot"]
    assert first == speech["first_native_tick"]*20 + speech["first_slot"]
    rows, arrays = {}, {"received":valid}
    for start in (0,40,80,120):
        audio = waves["music"][start*32000:(start+40)*32000]
        codes = fp.fingerprint(samples=audio)
        key = f"q{start}"
        cover = valid[start*50:(start+40)*50]
        rows[key] = dict(start_seconds=start,seconds=40,first_native_word=first+start*50,
                         received_words=int(cover.sum()),gap_words=int((~cover).sum()),
                         fingerprint_codes=len(codes),fingerprint_sha256=raw(codes),signed_pcm_sha256=raw(audio))
        arrays[key] = codes
    np.savez(HERE/"queries.npz",**arrays)
    save(HERE/"queries.json",dict(protocol=PROTOCOL,code=fp.digest(Path(__file__)),receiver_report=old["report_sha256"],
         iq_sha256=old["iq"],waveforms=checks,clock=fp.clock(),algorithm=1,first_native_word=first,
         words=len(valid),received=int(valid.sum()),queries=rows,arrays=fp.digest(HERE/"queries.npz")))


if __name__=="__main__":
    main()
