"""Verify the transient complete member delivery before releasing its RAM filesystem."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile
import time

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from check_delivery import OUT, ROOT, SOURCES, checked_snapshot, peer
from estimate_kcbs_speech import observed
from kcbs_harmonic_speech import received_pitch


def save_complete_speech(source, destination, expected_hash):
    destination.parent.mkdir(exist_ok=True, parents=True)
    if not destination.exists():
        with NamedTemporaryFile(dir=destination.parent, suffix=".wav") as temporary:
            shutil.copyfile(source, temporary.name)
            assert peer.digest(Path(temporary.name)) == expected_hash
            try:
                destination.hardlink_to(temporary.name)
            except FileExistsError:
                pass
    assert peer.digest(destination) == expected_hash
    return dict(file=str(destination.relative_to(ROOT)), bytes=destination.stat().st_size, wav_sha256=expected_hash)


def save_complete_music(source, destination, expected):
    destination.parent.mkdir(exist_ok=True, parents=True)
    def check(path):
        digest = sha256()
        with sf.SoundFile(path) as audio:
            assert audio.channels == 1 and audio.samplerate == 32000 and audio.subtype == "PCM_16"
            assert len(audio) == expected["samples"]
            for block in audio.blocks(blocksize=65536, dtype="int16"):
                digest.update(block.astype("<i2", copy=False).tobytes())
        assert digest.hexdigest() == expected["signed_pcm_sha256"]
    if not destination.is_file():
        with NamedTemporaryFile(dir=destination.parent, suffix=".flac") as temporary:
            with sf.SoundFile(source) as audio, sf.SoundFile(temporary.name, "w", 32000, 1, format="FLAC", subtype="PCM_16") as out:
                for block in audio.blocks(blocksize=65536, dtype="int16"):
                    out.write(block)
            check(Path(temporary.name))
            # Only publish the independently verified recording. Existing artifacts are never overwritten.
            try:
                destination.hardlink_to(temporary.name)
            except FileExistsError:
                pass
    check(destination)
    return dict(file=str(destination.relative_to(ROOT)), compressed_bytes=destination.stat().st_size, flac_sha256=peer.digest(destination))


def check_audio(folder, doc, role, coords, overlap, preview, expected):
    item, = doc[role]["files"]
    path = folder / item["file"]
    assert peer.digest(path) == item["sha256"]
    origin = item["first_native_tick"] * 20 + item["first_slot"]
    file_hash = sha256()
    interval_hash = sha256()
    with sf.SoundFile(path) as wave:
        assert wave.samplerate == 32000 and wave.subtype == "PCM_16" and wave.channels == 1 and len(wave) % 640 == 0
        slots = len(wave) // 640
        covered = np.zeros(slots, dtype=bool)
        for i, n in item["received_ranges"]:
            covered[i:i+n] = True
        np.testing.assert_array_equal(origin + np.flatnonzero(covered), coords)
        peak = nonzero = 0
        for i in range(0, slots, 256):
            words = wave.read(256 * 640, dtype="int16").reshape(-1, 640)
            assert not words[~covered[i:i+len(words)]].any()
            peak = max(peak, -int(words.min()), int(words.max()))
            nonzero += int(np.count_nonzero(words))
            file_hash.update(words.astype("<i2", copy=False).tobytes())
            lo = max(overlap[0] - origin, i)
            hi = min(overlap[1] - origin, i + len(words))
            if hi > lo:
                interval_hash.update(words[lo-i:hi-i].astype("<i2", copy=False).tobytes())
        assert peak < 32767 and interval_hash.hexdigest() == expected
        assert covered[preview-origin:preview-origin+600].all()
        wave.seek((preview - origin) * 640)
        clip = wave.read(600 * 640, dtype="int16")
    name = f"{role}-12s.flac"
    sf.write(HERE / name, clip, 32000, subtype="PCM_16")
    decoded, rate = sf.read(HERE / name, dtype="int16")
    np.testing.assert_array_equal(clip, decoded)
    assert rate == 32000
    return dict(wav_sha256=item["sha256"], signed_pcm_sha256=file_hash.hexdigest(), samples=slots*640,
                covered_words=int(covered.sum()), gap_samples=int((~covered).sum())*640, nonzero_samples=nonzero,
                maximum_signed_magnitude=peak, overlap_sha256=interval_hash.hexdigest(), overlap_samples=(overlap[1]-overlap[0])*640,
                excerpt=dict(file=name, first_native_word=int(preview), words=600, file_sha256=peer.digest(HERE / name),
                             pcm_sha256=sha256(clip.astype("<i2", copy=False).tobytes()).hexdigest()))


def main(folder, metadata):
    doc = peer.read(folder / "report.json")
    radio = folder / "radio"
    rx = peer.read(radio / "report.json")
    iq = Path(rx["source"])
    assert doc["iq_sha256"] == SOURCES["member"] == peer.digest(iq)
    info = sf.info(iq)
    assert info.frames == rx["sample_pairs"] == rx["consumed_sample_pairs"] == doc["consumed_sample_pairs"] == 60341413
    assert info.samplerate == doc["sample_rate_hz"] == 44100 and info.channels == 2
    assert doc["receiver_report_sha256"] == peer.digest(radio / "report.json") and not doc["verified_audio_files"] and not doc["verified_audio_words"]
    assert doc["speech"]["profile"] == "pitch_synchronous_bundled_speech"
    assert doc["music"]["bass_phase_policy"] == "broadband_anchored_quadrature_120ms"
    assert doc["services"] == peer.read(OUT / "member/report.json")["services"]
    now = radio / "diversity/transport"
    prior_radio = OUT / "member/radio"
    past = prior_radio / "diversity/transport"
    files = {}
    for name in ("packets.npz", "data_units.npz", "groups.npz", "direct-slots.npz"):
        files[name] = peer.digest(now / name)
        assert files[name] == peer.digest(past / name)
    snapshot = checked_snapshot(now, {})
    assert snapshot.wire_checks == 122300
    witnesses = {}
    for entry in snapshot.ordered_ticks:
        source = Path(entry)
        relative = source.relative_to(radio)
        digest = peer.digest(source)
        assert digest == peer.digest(prior_radio / relative)
        witnesses[str(relative)] = digest
    coords, _ = observed(now / "direct-slots.npz")
    assert len(coords) == 67224 and len(snapshot.groups) == 1113
    assert all(doc[role]["projection_sha256"] == files["direct-slots.npz"] for role in ("speech", "music"))
    supplied = peer.read(metadata)
    assert supplied["renderer_sha256"] == peer.digest(ROOT / "scripts/kcbs_harmonic_speech.py")
    assert supplied["entrypoints"].count("listen_kcbs_iq.py") == supplied["entrypoints"].count("receive_drm_iq.py") == 1
    split = peer.read(HERE.parent / "member-music.json")
    snd = peer.read(HERE.parent / "speech/results.json")
    oracle = peer.read(HERE / "speech-reference.json")
    assert split["first_native_word"] == snd["first_word"] and split["timeline_words"] == snd["overlap_words"]
    overlap = (split["first_native_word"], split["first_native_word"] + split["timeline_words"])
    ids, hz = received_pitch(radio)
    origin = int(coords[0])
    tick = np.arange(origin, int(coords[-1])+1)
    valid = np.convolve(np.isin(tick, coords).astype(int), np.ones(600, dtype=int), mode="valid") == 600
    count = np.convolve(np.isin(tick, ids).astype(int), np.ones(600, dtype=int), mode="valid")
    speech_start = int(origin + np.argmax(np.where(valid, count, -1)))
    assert len(ids) == len(hz) and count[speech_start-origin] > 0
    old = peer.read(HERE.parents[2] / "member/member.json")
    music_start = old["listening_excerpt"]["first_native_word"]
    speech = check_audio(folder, doc, "speech", coords, overlap, speech_start, snd["member"]["overlap_pcm_sha256"])
    music = check_audio(folder, doc, "music", coords, overlap, music_start, split["signed_pcm_sha256"])
    s, = doc["speech"]["files"]
    assert speech["signed_pcm_sha256"] == oracle["speech_pcm_sha256"] and speech["wav_sha256"] == oracle["speech_wav_sha256"]
    assert s["gain"] == oracle["whole_file_gain"] and s["harmonic_words"] == oracle["measured_harmonic_words"]
    assert s["bundled_sha256"] == oracle["input_base_sha256"]
    speech.update(gain=s["gain"], harmonic_words=s["harmonic_words"], raw_peak=oracle["peak_before_headroom"],
                  independently_matched_samples=speech["samples"], excerpt_harmonic_words=int(count[speech_start-origin]))
    speech["complete_wav_copy"] = save_complete_speech(folder / s["file"],
        ROOT / "work/original-iq-listening/member-3205-bundled-speech.wav", speech["wav_sha256"])
    music.update(excerpt_restored_group=43908550, independent_member_interval_samples=split["exact_signed_music_samples"])
    reference = HERE / "music-reference.json"
    deadline = time.monotonic() + 600
    while not reference.is_file() and time.monotonic() < deadline:
        time.sleep(2)
    independent_music = peer.read(reference)
    assert music["signed_pcm_sha256"] == independent_music["music_pcm_sha256"] and music["wav_sha256"] == independent_music["music_wav_sha256"]
    assert music["samples"] == independent_music["samples"]
    music.update(independently_matched_samples=music["samples"], independent_music_receipt=peer.digest(reference))
    music["complete_lossless_copy"] = save_complete_music(
        folder / doc["music"]["files"][0]["file"], ROOT / "work/original-iq-listening/member-3205-music.flac", music)
    result = dict(**supplied, input_sha256=doc["iq_sha256"], source_frames=info.frames, source_rate=info.samplerate,
                  receiver_status=doc["receiver_status"], verified_evs_words=doc["verified_audio_words"], services=doc["services"],
                  delivery_sha256=peer.digest(folder / "report.json"), received_words=len(coords), wire_checks=snapshot.wire_checks,
                  retained_wire_counterparts=witnesses, native_coverage=snapshot.coverage, native_archives=files,
                  narrow_lines=rx["diversity"]["fade_recovery"]["narrow_lines"]["status"], speech=speech, music=music,
                  verification=peer.digest(Path(__file__)), replay_sha256=peer.digest(HERE / "replay.py"),
                  import_guard_sha256=peer.digest(HERE / "guard/sitecustomize.py"), independent_reference=peer.digest(HERE / "speech-reference.json"))
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
