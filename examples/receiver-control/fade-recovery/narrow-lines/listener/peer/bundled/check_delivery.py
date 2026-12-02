"""Verify the graph-free listening command on all real Edogawa samples."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from check_peer import OUT, SOURCES, checked_snapshot, peer

ROOT = peer.ROOT
STUDY = ROOT / "examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/full-peer"


def main():
    delivery = OUT / "stable-edogawa"
    prior = OUT / "edogawa"
    radio = delivery / "radio"
    report = peer.read(delivery / "report.json")
    reception = peer.read(radio / "report.json")
    old = peer.read(prior / "report.json")
    assert peer.digest(Path(reception["source"])) == report["iq_sha256"] == SOURCES["edogawa"]
    assert peer.digest(radio / "report.json") == report["receiver_report_sha256"]
    assert report["consumed_sample_pairs"] == old["consumed_sample_pairs"] == 8640000
    assert report["sample_rate_hz"] == 48000 and report["services"] == old["services"]
    assert not report["verified_audio_files"] and not report["verified_audio_words"]
    assert report["speech"]["profile"] == "pitch_synchronous_bundled_speech"
    assert report["music"]["bass_phase_policy"] == "broadband_anchored_quadrature_120ms"
    transport = radio / "diversity/transport"
    previous = prior / "radio/diversity/transport"
    native_hashes = {}
    for name in ("packets.npz", "groups.npz", "data_units.npz", "direct-slots.npz"):
        native_hashes[name] = peer.digest(transport / name)
        assert native_hashes[name] == peer.digest(previous / name)
    witnesses = checked_snapshot(transport, {})
    assert witnesses.wire_checks == 8487 and all(Path(p).is_relative_to(radio) for p in witnesses.ordered_ticks)
    with np.load(transport / "direct-slots.npz", allow_pickle=False) as native:
        t, s = np.nonzero(native["direct_octet_mask"].sum(axis=-1) == 22)
        coords = 20 * native["ticks"][t] + s
    sealed = peer.read(STUDY / "results.json")
    receipt = dict(verifier=peer.digest(Path(__file__)), guard=peer.digest(HERE / "guard/sitecustomize.py"),
                   reference=peer.digest(STUDY / "results.json"), iq=report["iq_sha256"],
                   sample_pairs=report["consumed_sample_pairs"], radio_report=report["receiver_report_sha256"],
                   direct= native_hashes, native_coverage=witnesses.coverage, native_wire_witnesses=witnesses.wire_checks,
                   words=len(coords), complete_evs_words=report["verified_audio_words"], audio={})
    for role in ("music", "speech"):
        item, = report[role]["files"]
        path = delivery / item["file"]
        assert peer.digest(path) == item["sha256"] and report[role]["projection_sha256"] == native_hashes["direct-slots.npz"]
        first = 20 * item["first_native_tick"] + item["first_slot"]
        assert first == sealed["timeline_first"]
        with sf.SoundFile(path) as f:
            assert f.channels == 1 and f.samplerate == 32000 and f.subtype == "PCM_16"
            pcm = f.read(dtype="int16").reshape(-1, 640)
        assert len(pcm) == sealed["timeline_words"]
        mask = np.zeros(len(pcm), dtype=bool)
        for begin, count in item["received_ranges"]:
            mask[begin:begin + count] = True
        np.testing.assert_array_equal(np.flatnonzero(mask) + first, coords)
        signed = sha256(pcm.astype("<i2", copy=False).tobytes()).hexdigest()
        assert not pcm[~mask].any()
        peak = max(-int(pcm.min()), int(pcm.max()))
        assert peak < 32767
        details = dict(wave_sha256=item["sha256"], signed_pcm_sha256=signed, samples=pcm.size,
                       received_words=int(mask.sum()), missing_words=int((~mask).sum()), missing_samples=int((~mask).sum()) * 640,
                       headroom_peak=peak, profile=report[role]["profile"])
        if role == "music":
            assert signed == sealed["edogawa"]["timeline_arms"]["quadrature"]["signed_pcm_sha256"]
            details["matches_all_independently_sealed_music_samples"] = int(pcm.size)
        else:
            base_radio = peer.read(radio / "estimated-speech/report.json")
            base, = base_radio["files"]
            assert peer.digest(radio / "estimated-speech" / base["file"]) == base["sha256"] == item["bundled_sha256"]
            assert base["received_ranges"] == item["received_ranges"] and item["harmonic_words"] > 0
            details.update(bundled_base_sha256=item["bundled_sha256"], harmonic_words=item["harmonic_words"], gain=item["gain"])
        receipt["audio"][role] = details
    trace = (OUT / "stable-edogawa-entrypoints.txt").read_text().splitlines()
    assert trace.count("listen_kcbs_iq.py") == trace.count("receive_drm_iq.py") == trace.count("estimate_kcbs_speech.py") == 1
    receipt.update(entrypoints=trace, disabled_imports=["onnx", "onnxruntime", "google.protobuf"],
                   onnx_file_opens_denied=True, candidate=peer.digest(delivery / "report.json"))
    (HERE / "results.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
