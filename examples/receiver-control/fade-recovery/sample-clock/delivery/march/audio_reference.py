"""Reconstruct March listening PCM from the checked masked words, with frozen research transforms."""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
AC = ROOT / "examples/dec01/direct-acoustics"
ANCHOR = AC / "music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin"
PROSODY = AC / "voiced-pitch/broadcast-prosody"
ESTIMATOR = PROSODY / "envelope-diagnostic/estimator"
STATION = PROSODY / "envelope-diagnostic/station-adaptation"
MANIFEST = "33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871"
MARCH = "11b057d569cfc2e803d6bf1799c99f12693f56aa36cf7bb47d09a47267633beb"
RESEARCH = {
    ANCHOR / "anchor.py": "08d58345b23825440c7e9f073740f08520038c2b1abd1aeae5fe5643a9e385b6",
    PROSODY / "harmonic.py": "15a20244fc3636e55f88a072337f75dee4db54915b4e61d3f88ce1066c143398",
    ESTIMATOR / "estimate.py": "35d86852b461ab6c08555a5e8fde0eb64cb8383694467526e35b0d2d2ddd7c8a",
    ESTIMATOR / "train.py": "e6733e807661877538e9ec0c1fe4b83d0251cea6dca4fe074ce49b32f45cb7da",
    STATION / "weights.npz": "62a8c3a217b8fb98955f0fe6a692b6de9bdad1e3eb8fcd1ab187cc1e6f9f6a2f",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def signed_hash(pcm):
    return sha256(memoryview(np.ascontiguousarray(pcm, dtype="<i2")).cast("B")).hexdigest()


def check_equal(got, expected):
    if got.dtype != expected.dtype or got.shape != expected.shape:
        raise ValueError(f"Signed format differs: {got.shape}, {got.dtype}, {expected.shape}, {expected.dtype}")
    if not np.array_equal(got, expected):
        mismatch = np.flatnonzero(got.ravel() != expected.ravel())
        raise ValueError(f"{len(mismatch)} signed PCM samples differ, first at {mismatch[0]}: "
                         f"{got.ravel()[mismatch[0]]} versus {expected.ravel()[mismatch[0]]}")


def direct_words(path):
    with np.load(path, allow_pickle=False) as data:
        ticks = data["ticks"].astype(np.int64)
        mask, raw = data["direct_octet_mask"], data["direct_octets"]
    columns = np.arange(33) % 3 != 1
    assert np.all(np.diff(ticks) > 0) and raw.dtype == np.uint8 and mask.dtype == bool
    assert raw.shape == mask.shape == (len(ticks), 20, 33) and not mask[:, :, ~columns].any()
    row, slot = np.nonzero(mask[:, :, columns].all(axis=2))
    return ticks[row] * 20 + slot, np.where(columns, raw[row, slot], np.uint8(0))


def timeline(path, row, all_coords):
    rate, pcm = wavfile.read(path, mmap=True)
    assert rate == 32000 and pcm.dtype == np.int16 and pcm.shape == (640 * row["timeline_slots"],)
    assert digest(path) == row["sha256"]
    first = int(row["first_native_tick"]) * 20 + int(row["first_slot"])
    mask = np.zeros(len(pcm) // 640, bool)
    for offset, length in row["received_ranges"]:
        assert 0 <= offset < offset + length <= len(mask) and not mask[offset:offset+length].any()
        mask[offset:offset+length] = True
    ia, ib = np.searchsorted(all_coords, [first, first + len(mask)])
    np.testing.assert_array_equal(first + np.flatnonzero(mask), all_coords[ia:ib])
    assert not pcm.reshape(-1, 640)[~mask].any()
    return pcm, mask, first


def music_blocks(anchor, words, coords, models):
    """Only the quadrature arm of anchor.render; keep the reference's natural run and halo."""
    runtime = anchor.runtime
    base, regression, period, bass_model, weights = models
    prior = runtime.REFINE.predict_run(words, regression)
    broadband = np.empty((len(words), 640), np.int16)
    for start in range(0, len(words), runtime.BLOCK):
        stop = min(len(words), start + runtime.BLOCK)
        lo, hi = max(0, start-runtime.BASE.HALO_FRAMES), min(len(words), stop+runtime.BASE.HALO_FRAMES)
        block = runtime.REFINE.render_block(words[lo:hi], coords[lo:hi], base, regression, prior[lo:hi])
        broadband[start:stop] = block[start-lo:stop-lo]
    hz = runtime.artist.period.HZ[runtime.artist.period.infer(words, period)[0]]
    targets = anchor.bass.predict(words, bass_model)
    inphase, quadrature = anchor.anchored(broadband, hz, targets)
    del inphase
    signed = anchor.signed_bass(broadband.ravel(), quadrature, targets)
    del broadband, quadrature
    yield from runtime.correct_signed(words, signed, prior, weights)


def verify_music(out, doc, projection):
    sys.path.insert(0, str(ANCHOR))
    import anchor
    assert doc["music"]["bass_phase_policy"] == "broadband_anchored_quadrature_120ms"
    coords, words = direct_words(projection)
    models = anchor.runtime.load_models()
    results = []
    for row in doc["music"]["files"]:
        pcm, mask, first = timeline(out/row["file"], row, coords)
        predicted = sha256()
        index = 0
        for off, count in row["received_ranges"]:
            start = np.searchsorted(coords, first+off)
            predicted.update(bytes(2 * (off*640-index)))
            index = 640*off
            for block in music_blocks(anchor, words[start:start+count], coords[start:start+count], models):
                block = block.ravel()
                check_equal(block, pcm[index:index+len(block)])
                predicted.update(memoryview(block).cast("B"))
                index += len(block)
            assert index == 640*(off+count)
        predicted.update(bytes(2*(len(pcm)-index)))
        assert predicted.hexdigest() == signed_hash(pcm)
        results.append(dict(file=row["file"], received_words=int(mask.sum()), natural_runs=len(row["received_ranges"]),
                            silent_gap_samples=int((~mask).sum())*640, samples=len(pcm),
                            signed_pcm_sha256=predicted.hexdigest(), wav_sha256=row["sha256"]))
    assert sum(r["received_words"] for r in results) == len(coords)
    return results


def rebuild_bundled(out, doc, projection):
    """Reapply the signed waveform coefficient bank to native fields and compare the intermediate."""
    from functools import partial
    sys.path[:0] = [str(AC / "intelligibility-training"), str(ROOT / "scripts")]
    from estimate_kcbs_speech import MODEL, load_waveform_profile
    from receiver import estimate
    coords, words = direct_words(projection)
    profile, pin = load_waveform_profile()
    estimate_wave = partial(estimate, spectrum_profile=profile)
    report_path = out / "radio" / json.loads((out/"radio/report.json").read_bytes())["estimated_speech"]["report_file"]
    report = json.loads(report_path.read_bytes())
    assert report["waveform_profile_sha256"] == pin and "glottal_onset_slots" not in report
    answers = []
    for row, delivered in zip(report["files"], doc["speech"]["files"], strict=True):
        assert row["sha256"] == delivered["bundled_sha256"] and row["received_ranges"] == delivered["received_ranges"]
        pcm, mask, first = timeline(report_path.parent/row["file"], row, coords)
        for off, count in row["received_ranges"]:
            idx = np.searchsorted(coords, first + off)
            for start in range(0, count, 6000):
                end = min(count, start+6000)
                left, right = max(0, start-50), min(count, end+50)
                raw, audit = estimate_wave(words[idx+left:idx+right], MODEL)
                target = raw[640*(start-left):640*(end-left)] * audit["gain"]
                check_equal(np.clip(np.rint(target), -32767, 32767).astype("<i2"),
                            pcm[640*(off+start):640*(off+end)])
        answers.append(dict(bundled_wav_sha256=row["sha256"], bundled_signed_pcm_sha256=signed_hash(pcm),
                            received_words=int(mask.sum()), samples=len(pcm)))
    return answers


def reconstruct_harmonic(pcm, pitch, first, destination):
    """Use the dense research filter and oscillator on each entire eligible pitch run."""
    import harmonic
    eligible = np.isfinite(pitch) & pcm.reshape(-1, 640).any(1)
    runs = np.flatnonzero(np.diff(np.r_[False, eligible, False])).reshape(-1, 2)
    raw = pcm.astype(np.float64)
    for a, b in runs:
        lo, hi = max(0, a-1), min(len(pitch), b+1)
        hz = np.full(hi-lo, np.nan)
        hz[a-lo:b-lo] = pitch[a:b]
        low, tone = harmonic.components(pcm[lo*640:hi*640], hz, first+lo, 4000)
        region = slice((a-lo)*640, (b-lo)*640)
        raw[a*640:b*640] = pcm[a*640:b*640] - low[region] + tone[region]
    peak = max(float(raw.max(initial=0)), -float(raw.min(initial=0)))
    gain = min(1., 31456/max(1., peak))
    np.multiply(raw, gain, out=raw)
    np.rint(raw, out=raw)
    signed = raw.astype("<i2")
    wavfile.write(destination, 32000, signed)
    return int(eligible.sum()), signed_hash(signed)


def verify_speech(stage, out, doc, projection):
    sys.path[:0] = [str(STATION), str(PROSODY), str(ROOT / "scripts")]
    import freeze_station as station
    import estimate
    coords, _ = direct_words(projection)
    model = station.weights()["received"]
    with np.load(stage/"models/kcbs-station-speech-v1.npz", allow_pickle=False) as exported:
        assert set(model) == set(exported)
        for key in model:
            np.testing.assert_array_equal(model[key], exported[key])
    src_report = out/"radio"/json.loads((out/"radio/report.json").read_bytes())["estimated_speech"]["report_file"]
    source = json.loads(src_report.read_bytes())
    answers = []
    for row, base in zip(doc["speech"]["files"], source["files"], strict=True):
        pcm, mask, first = timeline(src_report.parent/base["file"], base, coords)
        expected, delivered_mask, delivered_first = timeline(out/row["file"], row, coords)
        assert np.array_equal(delivered_mask, mask) and first == delivered_first and base["sha256"] == row["bundled_sha256"]
        words, known, positions = estimate.observation(projection, first, len(mask))
        low, high, _ = estimate.voiced_pitch_bounds(words, known)
        voiced = np.isfinite(low).all(1)
        hz = np.full(len(words), np.nan)
        hz[voiced] = 12800/estimate.estimate_trajectory(positions[voiced], low[voiced], high[voiced])[:, 3]
        generic = estimate.generic_pitch_pairs(words, known)[:, :, 1]
        same = np.isfinite(generic).all(1) & (generic[:, 0] == generic[:, 1])
        hz[same] = 12800/generic[same, 0]
        hz[~mask] = np.nan
        with TemporaryDirectory(dir=stage/"tmp") as work:
            harmonic = Path(work)/"harmonic.wav"
            count, harmonic_pcm = reconstruct_harmonic(pcm, hz, first, harmonic)
            assert count == row["harmonic_words"] and digest(harmonic) == row["station_source_sha256"]
            x, active, pitched, _, wave = station.design(harmonic, projection, first)
            changes = np.concatenate([station.predict(x[i:i+1024], model) for i in range(0, len(x), 1024)])
            del x
            gains = station.schedule(changes, active, pitched, .5, 1.)
            candidate, health = station.waveform(wave, gains, active)
            check_equal(candidate, expected)
            assert health["filled_silent_words"] == health["rails"] == 0 and health["peak"] == row["station_peak"]
        answers.append(dict(file=row["file"], harmonic_words=count, samples=len(expected),
                            silent_gap_samples=int((~mask).sum())*640, harmonic_signed_pcm_sha256=harmonic_pcm,
                            harmonic_wav_sha256=row["station_source_sha256"], signed_pcm_sha256=signed_hash(expected),
                            wav_sha256=row["sha256"], **health))
    return answers


def verify_audio(stage, summary):
    stage = Path(stage).resolve()
    assert digest(stage/"runtime-files.json") == MANIFEST and summary["iq_sha256"] == MARCH
    paths = json.loads((stage/"runtime-files.json").read_bytes())
    for name, pin in paths.items():
        assert digest(stage/name) == pin, name
        if name.endswith(".npz"):
            assert digest(ROOT/name) == pin, name
    for path, pin in RESEARCH.items():
        assert digest(path) == pin, path
    projection = stage/"out/radio/diversity/transport/direct-slots.npz"
    pin = digest(projection)
    assert pin == summary["music"]["projection_sha256"] == summary["speech"]["projection_sha256"]
    details = {}
    for role in ("music", "bundled", "speech"):
        print(f"Reconstructing March {role} from the received projection.", flush=True)
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), role, str(stage)]
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        details[role] = json.loads(subprocess.check_output(cmd, env=env, timeout=1200))
    return dict(native_projection_sha256=pin, release_manifest=MANIFEST, matching_release_files=len(paths),
                research={str(p.relative_to(ROOT)):v for p,v in RESEARCH.items()}, verifier_sha256=digest(Path(__file__)),
                reference_construction="Shared fixed field decoders and model coefficients. Research natural-run quadrature, "
                "native-word bundled carrier, dense pitch oscillator and dense station spectrum compared at every signed sample.",
                **details)


if __name__ == "__main__":
    role, stage_text = sys.argv[1:]
    stage = Path(stage_text)
    out = stage/"out"
    doc = json.loads((out/"report.json").read_bytes())
    projection = out/"radio/diversity/transport/direct-slots.npz"
    if role == "music":
        result = verify_music(out, doc, projection)
    elif role == "bundled":
        result = rebuild_bundled(out, doc, projection)
    elif role == "speech":
        result = verify_speech(stage, out, doc, projection)
    else:
        raise ValueError(role)
    release = json.loads((stage/"runtime-files.json").read_bytes())
    for module in tuple(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if name is not None:
            path = Path(name).resolve()
            if path.is_relative_to(ROOT):
                pin = release.get(str(path.relative_to(ROOT)))
                if pin:
                    assert digest(path) == pin, path
    print(json.dumps(result, allow_nan=False))
