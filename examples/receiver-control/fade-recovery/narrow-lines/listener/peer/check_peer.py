"""Compare two complete single-IQ listening deliveries on their received broadcast clocks."""
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from disagreement import diagnose, rerender_music

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[3] / "long-broadcast"
sys.path.insert(0, str(STUDY))
import peer
from check import checked_snapshot, projected_octets, read_packet_snapshot

FIELD = peer.FIELD
OUT = FIELD / "narrow-runtime"
SOURCES = {"member": "bda3f500aaab2032de0e93c493e87650767be1504b29085679cf7082e4b5b952",
           "edogawa": "e04f6ff1cd41eb3cfe84046f04de425ee129268494667ce4e76246365445f9df"}


def native(name):
    out = OUT / name
    doc = peer.read(out / "report.json")
    radio = peer.read(out / "radio/report.json")
    iq = Path(radio["source"])
    assert peer.digest(iq) == SOURCES[name] == doc["iq_sha256"]
    assert sf.info(iq).frames == doc["consumed_sample_pairs"] == radio["consumed_sample_pairs"]
    assert peer.digest(out / "radio/report.json") == doc["receiver_report_sha256"]
    assert not doc["verified_audio_words"] and not doc["verified_audio_files"]
    assert radio["diversity"]["status"] == "combined" and any(row["service_id"] == "A00002" for row in doc["services"])
    directory = out / "radio/diversity/transport"
    verified = checked_snapshot(directory, {})
    assert all(Path(path).is_relative_to(out / "radio") for path in verified.ordered_ticks)
    ticks, bodies, flags = read_packet_snapshot(directory / "packets.npz")
    octets, _, mask = projected_octets(bodies, flags)
    with np.load(directory / "direct-slots.npz", allow_pickle=False) as z:
        for key, check in (("ticks", ticks), ("direct_octets", octets), ("direct_octet_mask", mask)):
            np.testing.assert_array_equal(z[key], check)
    complete = mask[..., peer.DIRECT_COLUMNS].all(axis=-1)
    tick, slot = np.nonzero(complete)
    coords = ticks[tick] * 20 + slot
    projection = peer.digest(directory / "direct-slots.npz")
    assert all(doc[role]["projection_sha256"] == projection for role in ("speech", "music"))
    if name == "edogawa":
        prior = FIELD / "fade-recovery/delivered/edogawa/radio/diversity/transport"
        for filename in ("packets.npz", "data_units.npz", "groups.npz", "direct-slots.npz"):
            assert peer.digest(prior / filename) == peer.digest(directory / filename)
    return dict(folder=out, doc=doc, ticks=ticks, octets=octets, mask=mask, coords=coords, verified=verified,
                receipt=dict(input_sha256=SOURCES[name], input_pairs=doc["consumed_sample_pairs"], rate=doc["sample_rate_hz"],
                             radio_report=doc["receiver_report_sha256"], output_report=peer.digest(out / "report.json"),
                             coverage=verified.coverage, native_wire_observations=verified.wire_checks,
                             narrow_lines=radio["diversity"]["fade_recovery"]["narrow_lines"]["status"],
                             received_words=len(coords), projection=projection, verified_complete_evs_words=doc["verified_audio_words"]))


def pcm(case, role, coords):
    item, = case["doc"][role]["files"]
    source = case["folder"] / item["file"]
    origin = item["first_native_tick"] * 20 + item["first_slot"]
    assert peer.digest(source) == item["sha256"]
    with sf.SoundFile(source) as wav:
        assert wav.subtype == "PCM_16" and wav.channels == 1 and wav.samplerate == 32000 and len(wav) % 640 == 0
        covered = np.zeros(len(wav) // 640, dtype=bool)
        for start, length in item["received_ranges"]:
            covered[start:start + length] = True
        np.testing.assert_array_equal(origin + np.flatnonzero(covered), case["coords"])
        all_samples = wav.read(dtype="int16").reshape(-1, 640)
    assert not all_samples[~covered].any()
    peak = max(-int(all_samples.min()), int(all_samples.max()))
    assert peak < 32767
    assert covered[coords - origin].all()
    return all_samples[coords - origin], dict(wav_sha256=item["sha256"], total_samples=all_samples.size,
                                               gap_samples=int((~covered).sum()) * 640, maximum_signed_magnitude=peak)


def octet_overlap(left, right):
    _, a, b = np.intersect1d(left["ticks"], right["ticks"], assume_unique=True, return_indices=True)
    common = left["mask"][a] & right["mask"][b]
    changed = (left["octets"][a] != right["octets"][b]) & common
    assert not changed.any()
    return int(common.sum())


def main():
    left, right = map(native, SOURCES)
    a, b = left["verified"], right["verified"]
    units = peer.compare_units(a.units, b.units)
    packet = peer.compare_units(a.packets, b.packets)
    group = peer.compare_units(a.groups, b.groups)
    assert all(x["disagreements"] == 0 for x in (units, packet, group))
    archives = {}
    for name, (file, digest) in peer.ARCHIVES.items():
        path = peer.ROOT / file
        assert peer.digest(path) == digest
        historic = {counter * 3 + phase: body for (counter, phase), body in peer.load_units(path).items()}
        archives[name] = {k: peer.compare_units(historic, c["verified"].units)
                          for k, c in zip(SOURCES, (left, right), strict=True)}
        assert all(row["disagreements"] == 0 for row in archives[name].values())
        own = archives[name]["member" if name == "member" else "edogawa"]
        assert own["shared"] == len(historic)
    common = np.intersect1d(left["coords"], right["coords"], assume_unique=True)
    inside = common[peer.interior(common, 50)]
    displaced = np.intersect1d(inside + 250, right["coords"][peer.interior(right["coords"], 50)])
    matched = displaced - 250
    interior_runs = np.split(inside, np.flatnonzero(np.diff(inside) != 1) + 1)
    longest = max(interior_runs, key=len)
    start = (len(longest) - 400) // 2
    example = longest[start:start + 400]
    assert len(example) == 400 and np.diff(example).min() == 1 and np.diff(example).max() == 1
    right_needed = np.union1d(common, displaced)
    take = np.searchsorted
    results = dict(comparison_protocol=peer.digest(STUDY / "peer-protocol.md"),
                   comparison_implementation=peer.digest(STUDY / "peer.py"), verifier_sha256=peer.digest(Path(__file__)),
                   disagreement_code=peer.digest(HERE / "disagreement.py"),
                   native_comparison=dict(packets=packet, units=units, groups=group, shared_equal_direct_octets=octet_overlap(left, right),
                                          complete_shared_words=len(common), complete_shared_seconds=len(common) / 50,
                                          one_second_interior=len(inside), displacement_subset=len(matched)),
                   archived_data_units=archives, inputs={k: c["receipt"] for k,c in zip(SOURCES, (left, right), strict=True)},
                   contiguous_interior=dict(first_word=int(longest[0]), words=len(longest), seconds=len(longest) / 50,
                                            example_first_word=int(example[0]), example_last_word=int(example[-1])), pcm={})
    for role in ("speech", "music"):
        x, left_wav = pcm(left, role, common)
        y, right_wav = pcm(right, role, right_needed)
        xx, yy = x[take(common, example)], y[take(right_needed, example)]
        results["pcm"][role] = dict(member=left_wav, edogawa=right_wav,
            all=peer.metrics(x, y[take(right_needed, common)]),
            interior=peer.metrics(x[take(common, inside)], y[take(right_needed, inside)]),
            same_coordinates=peer.metrics(x[take(common, matched)], y[take(right_needed, matched)]),
            peer_after_five_seconds=peer.metrics(x[take(common, matched)], y[take(right_needed, displaced)]),
            contiguous_example=peer.metrics(xx, yy))
        results["pcm"][role]["disagreement"] = diagnose(role, left, right, matched,
            x[take(common, matched)], y[take(right_needed, matched)])
        if role == "music":
            results["contiguous_interior"]["reset_at_shared_boundaries"] = rerender_music((left, right), example, xx, yy)
            section = np.column_stack((xx.ravel(), yy.ravel()))
            path = HERE / "common-8s.flac"
            sf.write(path, section, 32000, subtype="PCM_16")
            roundtrip, rate = sf.read(path, dtype="int16")
            assert rate == 32000 and np.array_equal(section, roundtrip)
            results["contiguous_interior"]["stereo_music_sha256"] = peer.digest(path)
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
