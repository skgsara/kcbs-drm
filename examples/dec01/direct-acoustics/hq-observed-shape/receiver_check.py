"""Verify a fresh normal receiver run on the original 3205 kHz recording."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from radio import HERE, PRIOR, ROOT, sha
from ranked import from_tail

sys.path.insert(0,str(ROOT/"scripts"))
from received_hq_ranked_gains import export_hq_ranked_gains
from received_acoustic_fields import export_acoustic_fields


def every_tail():
    # Exercise the public exporter against the frozen independent scalar reader on
    # all ordinary mode/tail pairs. Every other octet is withheld.
    words = np.zeros((26,20,33),np.uint8)
    known = np.zeros_like(words,bool)
    rows = words.reshape(-1,33)
    masks = known.reshape(-1,33)
    rows[:512,0] = np.repeat([248,249],256)
    rows[:512,32] = np.tile(np.arange(256),2)
    masks[:512,0] = masks[:512,32] = True
    with TemporaryDirectory() as temp:
        out=Path(temp)
        np.savez(out/"slots.npz",ticks=np.arange(26),direct_octets=words,direct_octet_mask=known)
        summary=export_hq_ranked_gains(out/"slots.npz",out/"ranks.npz")
        assert summary["words_with_mode_and_tail"]==512
        with np.load(out/"ranks.npz",allow_pickle=False) as z:
            for i,w in enumerate(rows[:512]):
                ref=from_tail(int(w[0]),int(w[32]))
                np.testing.assert_array_equal(z["allocation_rank_selector"][i],ref["selectors"])
                np.testing.assert_array_equal(z["allocation_rank_amplitude_bounds"][i],ref["gains"])
                np.testing.assert_array_equal(z["positive_selector_count_bounds"][i],ref["positive_count"])
    return 512


def verify(directory, output):
    source = json.loads(PRIOR.read_bytes())["sources"]["3205-final"]
    before = ROOT/"work/dec02-spectrum"/source["receiver"]
    report = json.loads((directory/"report.json").read_bytes())
    original = Path(report["source"])
    assert sha(original) == source["iq_sha256"]
    assert report["consumed_sample_pairs"] == report["sample_pairs"]
    assert [s["service_id"] for s in report["services"]] == ["A00002"]
    rows = {}
    for key, entry in [("primary",report),("combined",report["diversity"])]:
        projection = directory/entry["direct_slots"]["file"]
        assert sha(projection) == source["passes"][key]["projection_sha256"]
        summary = entry["direct_hq_ranked_gains"]
        product = directory/summary["file"]
        with np.load(projection,allow_pickle=False) as observed:
            w, known = observed["direct_octets"],observed["direct_octet_mask"]
            i,s = np.where(known[:,:,0] & known[:,:,32] & np.isin(w[:,:,0],[248,249]))
            modes = w[i,s,0]
            result = [from_tail(int(m),int(t)) for m,t in zip(modes,w[i,s,32],strict=True)]
            expected = {"ticks":observed["ticks"][i],"slots":s,"mode_octets":modes,
                        "allocation_rank_selector":[r["selectors"] for r in result],
                        "allocation_rank_amplitude_bounds":[r["gains"] for r in result],
                        "positive_selector_count_bounds":[r["positive_count"] for r in result]}
        with np.load(product,allow_pickle=False) as actual:
            assert set(actual.files) == set(expected)
            for label,value in expected.items():
                np.testing.assert_array_equal(actual[label], value)
        inherited = {field:sha(directory/entry[field]["file"])
                     for field in ("direct_slots","direct_hq_switch")}
        for name,value in inherited.items():
            assert value == sha(before/entry[name]["file"])
        # The archived input predates unrelated FD-BWE/TBE CSV columns. Verify the
        # current, unchanged CSV writer on that archived projection separately.
        with TemporaryDirectory() as temp:
            expected_csv=Path(temp)/"acoustic.csv"
            export_acoustic_fields(before/entry["direct_slots"]["file"],expected_csv)
            csv_digest=sha(expected_csv)
            assert csv_digest == sha(directory/entry["direct_acoustics"]["file"])
        rows[key] = dict(file=summary["file"],bytes=product.stat().st_size,sha256=sha(product),
                         acoustic_csv_from_pinned_older_projection_sha256=csv_digest,
                         earlier_unchanged_exports=inherited,
                         crc_valid_packets=entry["crc_valid_packets"] if key=="primary" else None,
                         crc_valid_assigned_units=entry["crc_valid_assigned_units"],
                         complete_counters=entry["unique_complete_counters"],
                         **{k:summary[k] for k in ("words_by_mode","words_with_mode_and_tail",
                             "exact_selectors_by_rank","words_certifying_positive_energy","certified_positive_band_instances")})
    paths = ["scripts/receive_drm_iq.py","scripts/received_hq_ranked_gains.py","scripts/test_received_hq_ranked_gains.py"]
    result = dict(format="hq-ranked-gains-integration-v1",source_name=original.name,iq_sha256=sha(original),
                  receiver_dispatch_sha256=sha(ROOT/paths[0]),checked_source_files={p:sha(ROOT/p) for p in paths},
                  receiver_command="python -B scripts/receive_drm_iq.py IQ NEW_RECEPTION --reacquire --dream work/dream-clear-control/dream",
                  receiver_arguments=dict(dream_sha256=sha(Path(report["dream"])),sample_rate_hz=report["sample_rate_hz"],
                                          consumed_sample_pairs=report["consumed_sample_pairs"]),
                  scalar_research_reader_sha256=sha(HERE/"ranked.py"),mode_tail_pairs_checked=every_tail(),branches=rows)
    with output.open("x") as out:
        json.dump(result,out,indent=2)
        out.write("\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_output",type=Path)
    parser.add_argument("new_receipt",type=Path)
    args=parser.parse_args()
    verify(args.native_output,args.new_receipt)
