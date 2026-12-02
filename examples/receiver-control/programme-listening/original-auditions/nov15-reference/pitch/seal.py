"""Seal exact native adaptive periods before comparing external reference audio."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
WORK = ROOT / "work/dec02-spectrum"
PROTO = "49f8189e7f302aac36008d927688d1d7cdb0c9e34f1fe6368179185c28222d8e"
sys.path.insert(0, str(ROOT / "scripts"))
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def extract(path, first, n):
    with np.load(path, allow_pickle=False) as z:
        w, m = z["direct_octets"], z["direct_octet_mask"]
        ticks = z["ticks"].astype(np.int64)
    assert not m[:, :, 1::3].any()
    coords = 20*ticks[:, None] + np.arange(20)
    g = generic_pitch_pairs(w, m)[..., -1]
    lo, hi, _ = voiced_pitch_bounds(w, m)
    direct = np.fmax(g[..., 0], g[..., 1])
    direct[np.isfinite(g).all(axis=-1) & (g[..., 0] != g[..., 1])] = np.nan
    v = (lo[..., -1] == hi[..., -1]) & np.isfinite(lo[..., -1])
    assert not np.isfinite(direct[v]).any()
    direct[v] = lo[..., -1][v]
    hz = 12800 / direct
    keep = (hz >= 65) & (hz <= 400) & (coords >= first) & (coords < first+n)
    # 1 for exactly one legal GENERIC branch, 2 for two agreeing branches, 3 for bounded VOICED.
    family = np.where(v, 3, np.isfinite(g).sum(axis=-1)).astype(np.uint8)
    return coords[keep] - first, hz[keep], family[keep]


def main():
    assert sha(HERE / "protocol.md") == PROTO
    inputs = {
        "original": ("fade-recovery/delivered/3205/radio/diversity/transport/direct-slots.npz",
                     "3bac275418905a137216a3e172544d9d89e852e042db8d8281cd51d56df7b217", 2580295440, 9840),
        "control": ("programme-listening/expanded/cf32/radio/transport/direct-slots.npz",
                    "a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e", 2634849060, 14840)}
    data, meta = {}, {}
    for key, (path, pin, first, n) in inputs.items():
        assert sha(WORK/path) == pin
        ix, hz, family = extract(WORK/path, first, n)
        data.update({key+"_word":ix, key+"_hz":hz, key+"_family":family})
        meta[key] = dict(projection=pin, first_native_word=first, timeline_words=n,
                         eligible_by_family=np.bincount(family, minlength=4)[1:].tolist())
    out = HERE/"queries.npz"
    np.savez_compressed(out, **data)
    save(HERE/"queries.json", dict(protocol=PROTO, code=sha(Path(__file__)), archive=sha(out), sources=meta))


if __name__ == "__main__":
    main()
