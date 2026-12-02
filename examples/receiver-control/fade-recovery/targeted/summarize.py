"""Collect the three-source window results and verify all useful repeated passes."""
import argparse
from pathlib import Path

from windows import BASE, REG, study


def collect():
    registered = study.read(BASE / "selection.json")
    if registered["protocol"] != REG:
        raise ValueError("Selection differs from the registered trial")
    sources = {}
    for name, selection in registered["sources"].items():
        folder = BASE / name
        trial = study.read(folder / "results.json")
        base = trial["baseline"]
        if trial["source"] != selection["source_sha"] or base["hashes"]["direct-slots.npz"] != selection["transport_sha"]:
            raise ValueError("Result differs from selected IQ or baseline projection")
        arms = {}
        for arm, details in trial["arms"].items():
            summary = details.get("counts", details)
            retention = summary["retention"]
            if any(counts["missing"] or counts["different"] for counts in retention["byte_comparisons"].values()):
                raise ValueError("An earlier observation was lost or changed")
            repeated = []
            for trace in details.get("traces", []):
                if not retention["gains"]["packets"] or not trace["service_identified"]:
                    continue
                offset = trace["start"]
                replay = folder / f"{arm}-repeat-{offset}"
                if not replay.exists():
                    replay = folder / f"{arm}-packet-repeat" / f"start-{offset}"
                for field, file in (("msc", "msc.bin"), ("fac", "signalling.bits")):
                    if study.sha(replay / "rf" / file) != trace[field]:
                        raise ValueError("Repeated native trace differs")
                repeated.append(offset)
            arms[arm] = dict(packets=summary["packets"], units=summary["units"], groups=summary["groups"],
                complete_words=summary["all_direct_words"], longest_words=summary["longest_run"],
                direct_bits=summary["direct_bits"], projection=summary["hashes"]["direct-slots.npz"],
                old_coordinates_and_bodies=retention["byte_comparisons"], added_group_counters=retention["added_group_counters"],
                native_wire_witnesses_verified=summary["wire_witnesses"], traces=details.get("traces", []),
                identical_native_replays=repeated)
        sources[name] = dict(selection=selection, baseline={k: base[k] for k in
            ("packets", "units", "groups", "all_direct_words", "longest_run", "direct_bits")}, arms=arms)
    return dict(protocol=REG, selector=registered["selector"], sources=sources)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    study.save(p.parse_args().out, collect())
