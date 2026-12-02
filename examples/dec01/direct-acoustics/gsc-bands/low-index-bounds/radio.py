"""Export masked-INDEX support and score scalar widths on authentic received slots."""
import json
from pathlib import Path

import numpy as np

from stock import HERE, ROOT, WORK, sha
from support import BAND_EDGES_HZ, fields, joint, moments

ORIGINAL = ROOT/"work/dec01-iq"
SPECTRUM = ROOT/"work/dec02-spectrum"
FILES = {"nov15-3205": ORIGINAL/"gsc-receiver-3205", "original-6140": ORIGINAL/"gsc-receiver-6140",
         "nov28-6140": SPECTRUM/"programme-listening/expanded/cf32/radio",
         "nov28-3205": SPECTRUM/"nov28-3205-long/receiver"}


def weighted(value, counts):
    return np.average(value, axis=0, weights=counts).tolist()


def inventory(name, folder):
    report = json.loads((folder/"report.json").read_text())
    source = Path(report["source"])
    proj = folder / (report.get("diversity", {}).get("direct_slots") or report["direct_slots"])["file"]
    with np.load(proj, allow_pickle=False) as z:
        w, m = (z[k].reshape(-1, 33) for k in ("direct_octets", "direct_octet_mask"))
        native = (20*z["ticks"].astype(np.int64)[:, None] + np.arange(20)).ravel()
    row, start, fragments = fields(w, m)
    sig, ix, counts = np.unique(fragments, axis=0, return_inverse=True, return_counts=True)
    stats = [moments(tuple(map(int, q))) for q in sig]
    blind = [moments((*map(int, q[:2]), 0, 0, 0, 0)) for q in sig]
    bounds = np.array([[r["minimum"], r["maximum"]] for r in stats])
    widths = 20 * (bounds[:,1] - bounds[:,0])
    baseline_width = 20 * np.stack([r["maximum"]-r["minimum"] for r in blind])
    levels = np.stack([r["levels"] for r in stats])
    assert np.all(widths >= 0) and np.all(widths <= baseline_width+1e-7)
    full = (sig[:, ::2] == [63, 48, 1]).all(axis=1)
    path = WORK/(name + "-low-bands.npz")
    np.savez_compressed(path, native_word=native[row], mean_start_bit=start.astype(np.uint8),
                        support_id=ix.astype(np.uint16), selector_mask_value=sig, band_edges_hz=BAND_EDGES_HZ[:9],
                        lower=bounds[:,0], upper=bounds[:,1], centroid=np.stack([r["centroid"] for r in stats]),
                        covariance=np.stack([r["covariance"] for r in stats]), distinct_levels=levels,
                        joint_index_triples=np.array([r["count"] for r in stats]))
    modes, nums = np.unique(sig[:, ::2], axis=0, return_inverse=True)
    return dict(source=source.name, source_sha256=sha(source), seconds=report["sample_pairs"]/report["sample_rate_hz"],
                projection_path=str(proj.relative_to(ROOT)), projection_sha256=sha(proj), export_sha256=sha(path),
                received_words=int(m.any(axis=1).sum()), eligible_words=len(row), no_pitch=int((start==48).sum()),
                two_adaptive=int((start==72).sum()), fully_projected_words=int(counts[full].sum()),
                words_with_a_singleton_by_band=((levels==1)*counts[:,None]).sum(axis=0).tolist(),
                mask_frequencies=[dict(mean_first_second_mask=q.tolist(), words=int(counts[nums==k].sum()))
                                  for k, q in enumerate(modes)],
                joint_size_histogram={str(n):sum(int(c) for r,c in zip(stats,counts) if r["count"]==n)
                                     for n in sorted({r["count"] for r in stats})},
                mean_width_db=weighted(widths,counts), mean_width_ignoring_selector_db=weighted(baseline_width,counts),
                mean_width_reduction_db=weighted(baseline_width-widths,counts),
                distinct_level_count_min=levels.min(axis=0).tolist(), distinct_level_count_max=levels.max(axis=0).tolist())


def exhaustive():
    result = {}
    # Use mean index 0 to display widths. Check singleton/ordering and joint geometry at all 64 means.
    lo_cat, hi_cat = np.triu_indices(8, 1)
    mins, maxs = [], []
    for a in (0, 16, 32, 48):
        for b in (0, 1):
            first = moments((63,0,48,a,1,b))
            truth = joint((63,0,48,a,1,b))
            widths_by_mean, distinct_counts = [], []
            for mean in range(64):
                vals = joint((63,mean,48,a,1,b)).astype(np.float64)
                distinct_counts.append([len(np.unique(x)) for x in vals.T])
                # Float rounding may differ slightly with mean index, so inspect stock targets directly.
                assert len(np.unique(vals,axis=0)) == 256
                assert np.linalg.matrix_rank(vals-vals.mean(axis=0)) == 8
                owned = vals[:,lo_cat]-vals[:,hi_cat]
                assert np.all((owned.min(axis=0)<0) & (owned.max(axis=0)>0))
                widths = np.ptp(vals, axis=0)*20
                widths_by_mean.append(widths)
            np.testing.assert_array_equal(np.array(distinct_counts), np.full((64,8),16))
            mins.append(np.min(widths_by_mean, axis=0))
            maxs.append(np.max(widths_by_mean, axis=0))
            cov=first["covariance"]
            assert abs(cov[:4,4:]).max()<1e-13
            result[f"first_prefix_{a>>4}_second_parity_{b}"] = dict(
                joint_vectors=len(truth), distinct_band_levels=first["levels"].tolist(),
                width_db_mean_index_zero=(20*np.ptp(truth.astype(float),axis=0)).tolist(),
                covariance_db_squared_mean_index_zero=(400*cov).tolist(),
                full_affine_dimension_at_all_means=8, pairwise_orders_fixed_at_all_means=0)
    # Dropping all three octets permits every labeled index. The mean is shared across the halves.
    all_lost = (0,0,0,0,0,0)
    uncertain = moments(all_lost)
    shared = uncertain["covariance"][:4,4:]
    assert float(shared.min()) > 0
    return dict(typical_classes=result, narrowest_width_db=np.min(mins,axis=0).tolist(),
                widest_width_db=np.max(maxs,axis=0).tolist(), none_of_three_fields_observed=dict(
                    labeled_index_triples=uncertain["count"], distinct_scalar_levels=uncertain["levels"].tolist(),
                    cross_group_covariance_min_max_log10_squared=[float(shared.min()),float(shared.max())]))


def check_masks():
    rng = np.random.default_rng(60122)
    words = rng.integers(0, 256, (2, 33), np.uint8)
    words[:,0] = 0x74; words[:,5] = [0,4]
    for pattern in range(8):
        masks = np.ones_like(words, bool)
        for rr,start in enumerate((6,9)):
            masks[rr,start:start+3] = [bool(pattern & (1<<k)) for k in range(3)]
        row, start, key = fields(words, masks)
        assert list(start)==[48,72]
        for j,v in enumerate(key):
            bits = np.unpackbits(words[j]); on = np.repeat(masks[j],8)
            p=start[j]
            for c,n in enumerate((6,6,5)):
                mi=int(''.join(str(int(t)) for t in on[p:p+n]),2)
                vi=int(''.join(str(int(t)) for t in bits[p:p+n]),2)
                assert (mi,mi&vi)==tuple(v[2*c:2*c+2])
                p += n
        np.testing.assert_array_equal(fields(words ^ np.where(masks,0,255).astype('B'), masks)[2],key)
    for missing in [0,5]:
        masks=np.ones_like(words,bool);masks[:, missing]=False
        assert len(fields(words,masks)[0])==0


if __name__=="__main__":
    check_masks()
    report = dict(protocol_sha256=sha(HERE/"protocol.md"), support_sha256=sha(HERE/"support.py"),
                  radio_sha256=sha(Path(__file__)), verified_complete_octet_patterns_per_layout=8,
                  codebook_sha256=sha(ROOT/"scripts/evs_gsc_codebooks.py"), geometry=exhaustive(),
                  sources={k:inventory(k,f) for k,f in FILES.items()})
    (HERE/"radio.json").write_text(json.dumps(report,indent=2)+"\n")
