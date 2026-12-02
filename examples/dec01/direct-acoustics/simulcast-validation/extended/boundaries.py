"""Check two cropped intervals with AM reference filtering isolated from the excluded passage."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt
import soundfile as sf

from check_pcm import waveform_quality
from freeze import HERE, NATIVE_ORIGIN, WAVE, digest, envelope, write_json

spec = importlib.util.spec_from_file_location("extended_broadcast_evaluation", HERE/"evaluate.py")
registered = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registered)
DELAY, RATE, RADIUS = registered.DELAY, registered.RATE, registered.RADIUS

REGISTRATION = "23ccd0cc13b7996e4d1fba81cb841a272535b1931e2456eb88f083b678500d50"
AM_RATE = 12000


def isolated_reference(path, start, end):
    amount = int((end-start)*AM_RATE)
    with path.open("rb") as f:
        f.seek(int(start*AM_RATE)*8)
        raw = f.read(amount*8)
    if len(raw) != amount*8:
        raise ValueError("short AM crop")
    iq = np.frombuffer(raw, dtype="<c8")
    local = np.arange(amount)
    centered = iq*np.exp((2j*np.pi*54/AM_RATE)*local)
    rf = sosfiltfilt(butter(6, 4400, fs=AM_RATE, output="sos"), centered)
    audio = sosfiltfilt(butter(4, (70,3500), fs=AM_RATE, btype="bandpass", output="sos"), abs(rf))
    audio = np.rint(audio*(32767*10**(-1/20)/np.max(abs(audio)))).astype("<i2").astype(float)/32768
    return iq, audio, sha256(raw).hexdigest()


def check(frozen, native, iq_file, earlier, output):
    if digest(HERE / "boundary-protocol.md") != REGISTRATION or digest(frozen/"manifest.json") != registered.MANIFEST:
        raise ValueError("source registration differs")
    manifest = json.loads((frozen/"manifest.json").read_bytes())
    prev = json.loads(earlier.read_bytes())
    if prev["freeze_manifest_sha256"] != registered.MANIFEST or iq_file.stat().st_size != 300*AM_RATE*8:
        raise ValueError("unexpected source")
    wave = native/"estimated-speech/estimate-001.wav"
    if digest(wave) != WAVE or digest(frozen/"observed.npz") != manifest["observed_sha256"]:
        raise ValueError("wave/pulse hash differs")
    synth, rate = sf.read(wave)
    if rate != 32000:
        raise ValueError("wrong audio rate")
    with np.load(frozen/"observed.npz", allow_pickle=False) as z:
        pulses, modes = z["pulses"], z["modes"]
    threshold = prev["summary"]["global_null_max"]
    rows = []
    for first,last,side_start,side_end,grid in ((57,75,0,70.5,3),(115,133,109,300,6)):
        iq, am, source_digest = isolated_reference(iq_file, side_start, side_end)
        y = envelope.pulses.filtered(resample_poly(am,16,15))
        idx = round((first-5.26-side_start)*RATE)
        lo, hi = first*50, last*50
        if idx-RADIUS < 0 or idx+(hi-lo)*256+RADIUS > len(y):
            raise ValueError("correlation guard enters the previously selected interval")
        raw_quality = registered.demod(iq)
        base = first-5.26+DELAY/RATE-side_start
        checks = [registered.quality(raw_quality, base+6*i) for i in range(3)]
        valid = sum(c["informative"] for c in checks)
        row = registered.pulse_measure(pulses[lo:hi], modes[lo:hi], y, idx, grid)
        # The helper uses global 12 kHz sample numbers. The held-out region stays empty.
        timeline = np.zeros(300*AM_RATE)
        timeline[round(side_start*AM_RATE):round(side_end*AM_RATE)] = am
        waveform = waveform_quality(synth[lo*640:hi*640],timeline,lo+NATIVE_ORIGIN,NATIVE_ORIGIN,DELAY)
        passed = valid>=2 and row["fixed"] > max(threshold,row["wrong_delay_max"],row["local_shuffle_max"])
        rows.append(dict(drm_seconds=[first,last], raw_am_seconds_read=[side_start,side_end],
                         raw_am_bytes_sha256=source_digest, rf_passes=valid, rf_windows=3,
                         minimum_guard_margin_12800_samples=int(min(idx-RADIUS,len(y)-(idx+(hi-lo)*256+RADIUS))),
                         association=row, waveform=waveform, passed=bool(passed)))
    write_json(output, dict(registration_sha256=REGISTRATION, earlier_receipt_sha256=digest(earlier),
               scorer_sha256=digest(Path(__file__)), old_cross_interval_null_max=threshold,
               raw_am_seconds_never_read=[70.5,109], global_filter_state_shared=False, intervals=rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen","native","iq","earlier","out"):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    check(a.frozen,a.native,a.iq,a.earlier,a.out)
