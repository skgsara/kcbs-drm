"""Audit the normal listening command on the complete issue 4 member capture."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify import BASE, RESEARCH, WORK, read, save, sha, verify
from check import WIRE_BYTES, checked_crc, projected_octets, read_msc, read_packet_snapshot

PRIOR = BASE / "programme-listening/member-centered/radio/diversity/transport"
TRIAL = RESEARCH / "member-centered/combined/transport"
SOURCE = BASE / "nov28-3205-long/3205.wav"
DIRECT = np.arange(33) % 3 != 1
WORDS = 67224
GROUP = 43908550


def native_coordinates(directory, audition):
    ticks, bodies, present = read_packet_snapshot(directory / "packets.npz")
    octets, _, mask = projected_octets(bodies, present)
    with np.load(directory / "direct-slots.npz", allow_pickle=False) as saved:
        for key, expected in (("ticks", ticks), ("direct_octets", octets), ("direct_octet_mask", mask)):
            np.testing.assert_array_equal(saved[key], expected)
    if mask[:, :, ~DIRECT].any():
        raise ValueError("Found a reportedly transmitted middle octet")
    rows, slots = np.nonzero(mask[:, :, DIRECT].all(axis=-1))
    coordinates = ticks[rows] * 20 + slots
    assert len(coordinates) == WORDS
    indices = np.searchsorted(coordinates, GROUP * 60 + np.arange(60))
    np.testing.assert_array_equal(coordinates[indices], GROUP * 60 + np.arange(60))
    raw = octets[rows[indices], slots[indices]][:, DIRECT]
    assert raw.size == audition["direct_octets"] and sha256(raw.tobytes()).hexdigest() == audition["direct_octets_sha256"]
    return coordinates


def waveform(directory, item, coords):
    path = directory / item["file"]
    first = item["first_native_tick"] * 20 + item["first_slot"]
    size = int(coords[-1] - first) + 1
    predicted = np.zeros(size, dtype=bool)
    for start, length in item["received_ranges"]:
        predicted[start:start + length] = True
    np.testing.assert_array_equal(first + np.flatnonzero(predicted), coords)
    digest = sha256()
    peak = 0
    with sf.SoundFile(path) as pcm:
        assert (pcm.subtype, pcm.channels, pcm.samplerate, len(pcm)) == ("PCM_16", 1, 32000, size * 640)
        for start in range(0, size, 1024):
            words = pcm.read(1024 * 640, dtype="int16").reshape(-1, 640)
            digest.update(words.astype("<i2", copy=False).tobytes())
            assert not words[~predicted[start:start + len(words)]].any()
            peak = max(peak, -int(words.min()), int(words.max()))
        pcm.seek((GROUP * 60 - first) * 640)
        group = pcm.read(60 * 640, dtype="int16").reshape(60, 640)
    assert peak < 32767
    return dict(first_native_word=first, timeline_words=size, signed_pcm_sha256=digest.hexdigest(),
                maximum_signed_magnitude=peak, gap_samples=int((~predicted).sum()) * 640), group


def compare_music(directory, item, audition):
    previous = BASE / "broadcast-prosody/updated-member-centered"
    old, = read(previous / "full-report.json")["files"]
    assert sha(previous / old["file"]) == old["sha256"]
    assert (item["first_native_tick"], item["first_slot"]) == (old["first_native_tick"], old["first_slot"])
    first = 20 * item["first_native_tick"] + item["first_slot"]
    gap = np.array(audition["new_positions"]) + GROUP * 60 - first
    changed_words = []
    changed_samples = 0
    with sf.SoundFile(previous / old["file"]) as past, sf.SoundFile(directory / item["file"]) as current:
        assert past.samplerate == current.samplerate and len(past) == len(current)
        for start in range(0, len(current) // 640, 1024):
            old_words = past.read(1024 * 640, dtype="int16").reshape(-1, 640)
            new_words = current.read(1024 * 640, dtype="int16").reshape(-1, 640)
            changed = old_words != new_words
            changed_words.extend((start + np.flatnonzero(changed.any(axis=1))).tolist())
            changed_samples += int(changed.sum())
            restored = gap[(gap >= start) & (gap < start + len(old_words))] - start
            assert not old_words[restored].any() and np.all(new_words[restored].any(axis=1))
    assert set(gap).issubset(changed_words)
    return dict(prior_wav_sha256=old["sha256"], changed_samples=changed_samples, changed_words=len(changed_words),
                first_changed_native_word=first + changed_words[0], last_changed_native_word=first + changed_words[-1])


def context_excerpt(directory, item, coords):
    """Keep 12 seconds from the signed delivery around the previously missing packet."""
    first = (GROUP - 4) * 60
    index = int(np.searchsorted(coords, first))
    np.testing.assert_array_equal(coords[index:index + 600], first + np.arange(600))
    origin = 20 * item["first_native_tick"] + item["first_slot"]
    with sf.SoundFile(directory / item["file"]) as stream:
        stream.seek((first - origin) * 640)
        excerpt = stream.read(600 * 640, dtype="int16")
    path = HERE / "member-12s.flac"
    sf.write(path, excerpt, 32000, subtype="PCM_16")
    playback, rate = sf.read(path, dtype="int16")
    assert rate == 32000
    np.testing.assert_array_equal(playback, excerpt)
    return dict(first_native_word=first, received_words=600, samples=len(excerpt),
                flac=path.name, flac_sha256=sha(path), signed_pcm_sha256=sha256(playback.astype("<i2").tobytes()).hexdigest())


def main():
    directory = WORK / "member"
    doc = read(directory / "report.json")
    radio = read(directory / "radio/report.json")
    audition = read(HERE.parents[1] / "member-audio.json")
    trial = read(HERE.parents[1] / "member-receipt.json")
    input_info = sf.info(SOURCE)
    assert (input_info.frames, input_info.samplerate, input_info.channels) == (60341413, 44100, 2)
    assert input_info.frames == doc["consumed_sample_pairs"] == radio["sample_pairs"] == radio["consumed_sample_pairs"]
    assert Path(radio["source"]).resolve() == SOURCE and doc["iq_sha256"] == audition["iq_sha256"] == trial["source_iq"]
    record = verify("member", PRIOR, TRIAL, WORDS)
    assert record["narrow"]["filtered_sha256"] == trial["processing"]["filtered_sha256"]
    assert record["delta"]["added_group_counters"] == [GROUP] and record["reception"]["groups"] == 1113
    assert record["reception"]["hashes"]["direct-slots.npz"] == audition["native"]
    transport = directory / "radio/diversity/transport"
    witness, = read(transport / "provenance.json")[f"{GROUP},0,2"]
    path, row_index = Path(witness[0]), witness[1]
    wire = read_msc(path)[row_index][2 * WIRE_BYTES:3 * WIRE_BYTES]
    assert path.is_relative_to(directory / "radio") and len(wire) == WIRE_BYTES and checked_crc(wire) and wire[0] == 2
    record["added_packet"] = dict(native_tick=3 * GROUP, packet_index=2, source=str(path.relative_to(directory)),
                                  native_row=row_index, crc16=wire[-2:].hex(), payload_sha256=sha256(wire[1:-2]).hexdigest())
    coordinates = native_coordinates(transport, audition)
    for role in ("speech", "music"):
        item, = doc[role]["files"]
        assert doc[role]["projection_sha256"] == audition["native"]
        wave, snippet = waveform(directory, item, coordinates)
        record["wav"][role].update(wave)
        if role == "music":
            section, rate = sf.read(HERE.parents[1] / audition["audition"], dtype="int16")
            assert rate == 32000
            np.testing.assert_array_equal(snippet.ravel(), section)
            record["music_comparison"] = compare_music(directory, item, audition)
            record["listening_excerpt"] = context_excerpt(directory, item, coordinates)
    record.update(verifier_sha256=sha(Path(__file__)), audition_sha256=audition["flac_sha256"],
                  signed_group_pcm_sha256=audition["signed_pcm_sha256"], complete_transform_only_groups=audition["complete_transform_only_groups"],
                  restored_positions_in_group=audition["new_positions"], speech_profile=doc["speech"]["profile"])
    save(HERE / "member.json", record)


if __name__ == "__main__":
    main()
