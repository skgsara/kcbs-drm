"""Check completed native receiver archives against the original projections and playback."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_transition_innovation import transition_innovation


def digest(path):
    with path.open("rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, description):
    if not condition:
        raise ValueError(description)


def check_archive(old_projection, current, section, study_counts=None):
    proj = current / section["direct_slots"]["file"]
    archive_entry = section["direct_transition_innovation"]
    archive = current / archive_entry["file"]
    original_hash = digest(old_projection)
    require(digest(proj) == original_hash, "native projection differs from original")
    # Recompute every word on the original native grid using the stock-checked study
    # parser. Do not import the exporter, trust its row-selection, or use its mask packer.
    with np.load(old_projection, allow_pickle=False) as d:
        ticks = d["ticks"]
        words, mask = d["direct_octets"], d["direct_octet_mask"]
    values, supported = transition_innovation(words, mask)
    kept = supported.any(axis=(2,3))
    original_tick, original_slot = np.where(kept)
    expected_values = values[kept]
    expected_bits = supported[kept]
    count = len(original_slot)
    with np.load(archive, allow_pickle=False) as a:
        require(set(a.files) == {"ticks", "slots", "mode_octets", "samples", "known_samples_packed"},
                "unexpected native archive fields")
        require(a["ticks"].dtype == ticks.dtype and a["slots"].dtype == np.uint8
                and a["mode_octets"].dtype == np.uint8 and a["samples"].dtype == np.int8,
                "coordinate, mode or signed sample dtype changed")
        np.testing.assert_array_equal(a["ticks"], ticks[original_tick])
        np.testing.assert_array_equal(a["slots"], original_slot)
        np.testing.assert_array_equal(a["mode_octets"], words[kept,0])
        np.testing.assert_array_equal(a["samples"], expected_values)
        packed = a["known_samples_packed"]
        require(packed.shape == (count,4,8) and packed.dtype == np.uint8, "invalid packed evidence shape")
        # Each bit is checked independently, including exact zeros and unsupported placeholders.
        for offset in range(8):
            np.testing.assert_array_equal((packed >> (7-offset)) & 1, expected_bits[...,offset::8])
    observed = mask[...,0] & np.isin(words[...,0], [0x60,0x61,0x62,0x63])
    nonzero = expected_values != 0
    counts = dict(observed_transition_words=int(observed.sum()), words_with_exact_samples=count,
                  words_with_nonzero_samples=int(nonzero.any(axis=(1,2)).sum()),
                  exact_samples=int(expected_bits.sum()), exact_nonzero_samples=int(nonzero.sum()),
                  exact_nonzero_by_subframe=nonzero.sum(axis=(0,2)).tolist())
    for key, value in counts.items():
        require(archive_entry[key] == value, f"report count mismatch: {key}")
    require(archive_entry["format"] == "kcbs-direct-transition-innovation-v1" and
            archive_entry["core_sample_rate_hz"] == 12800, "unexpected archive format or sample rate")
    if study_counts:
        for key, other in (("observed_transition_words","transition_words"), ("exact_samples","known"),
                           ("exact_nonzero_samples","nonzero"), ("words_with_nonzero_samples","words_with_nonzero")):
            require(counts[key] == study_counts[other], "published study count differs")
        for mode, previous in study_counts["by_mode"].items():
            selected = mask[...,0] & (words[...,0] == int(mode,16))
            by_sf = np.count_nonzero(values[selected], axis=(0,2)).tolist()
            require(by_sf == previous["nonzero_by_subframe"], "published per-mode/subframe counts differ")
        require(original_hash == study_counts["projection_sha256"], "study projection digest mismatch")
    return dict(archive_file=archive_entry["file"], archive_sha256=digest(archive),
                original_and_replayed_projection_sha256=original_hash, rows=count,
                signed_values_compared=count*4*64, evidence_bits_compared=count*4*64,
                exact_samples=counts["exact_samples"], exact_nonzero_samples=counts["exact_nonzero_samples"])


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("output", type=Path)
    args.add_argument("--work", type=Path, default=ROOT / "work/dec02-spectrum")
    cli = args.parse_args()
    prior_path = ROOT / "examples/receiver-control/estimated-speech/glottal-replays.json"
    study_path = HERE / "result.json"
    prior = json.loads(prior_path.read_bytes())
    study = json.loads(study_path.read_bytes())
    for key in ("scripts/evs_transition_innovation.py","scripts/evs_direct_pulses.py",
                "scripts/evs_direct_partial_pulses.py","scripts/evs_direct_acoustics.py"):
        require(digest(ROOT / key) == study["sha256"][key], f"stock-checked dependency changed: {key}")
    results = {}
    for name in ("3205","6140","nov19","nov28"):
        old = (cli.work / "simulcast-validation/receiver-estimated" if name == "nov28"
               else cli.work / "receiver" / (name + "-estimated"))
        current = cli.work / "receiver" / (name + "-transition")
        last = json.loads((old / "report.json").read_bytes())
        r = json.loads((current / "report.json").read_bytes())
        require(last["status"] == r["status"] == "transport_only", f"incomplete replay: {name}")
        authoritative = "diversity" if prior[name]["combined_reacquisition"] else "primary"
        iq_hash = digest(Path(r["source"]))
        require(iq_hash == prior[name]["source_sha256"] == study["received"][name]["source_sha256"] and
                r["consumed_sample_pairs"] == r["sample_pairs"] == prior[name]["sample_pairs"], "IQ extent mismatch")
        waves = r["estimated_speech"]["files"]
        expected_waves = ["estimated-speech/" + ref["file"] for ref in prior[name]["files"]]
        require(waves == expected_waves, "published playback file list differs")
        wave_hashes = [digest(current / path) for path in waves]
        require(wave_hashes == [ref["sha256"] for ref in prior[name]["files"]], "playback hash differs")
        archives = {}
        for method in (("primary","diversity") if authoritative == "diversity" else ("primary",)):
            old_section, new_section = (last, r) if method == "primary" else (last[method], r[method])
            checked = check_archive(old / old_section["direct_slots"]["file"], current, new_section,
                                    study["received"][name] if method == authoritative else None)
            if method == authoritative:
                require(checked["original_and_replayed_projection_sha256"] == prior[name]["projection_sha256"],
                        "authoritative projection differs from published playback reference")
            archives[method] = checked
        results[name] = dict(source_sha256=iq_hash, consumed_sample_pairs=r["consumed_sample_pairs"],
                             playback_sha256=wave_hashes, playback_projection=authoritative, archives=archives)
    output = dict(stock_study_sha256=digest(study_path), earlier_playback_ledger_sha256=digest(prior_path),
                  checker_sha256=digest(Path(__file__)), replays=results)
    cli.output.write_text(json.dumps(output, indent=2)+"\n")


if __name__ == "__main__":
    main()
