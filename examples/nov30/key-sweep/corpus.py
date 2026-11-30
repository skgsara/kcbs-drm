"""Build one table of verified 16-byte text-tail keys with counter, capture and trailer.

    python examples/nov30/key-sweep/corpus.py OUT.npz

Sources, all already in the repository:
  * November 25-26: contrib/kcbsdrm/reference/keys_records_*.npz, keeping rows whose 16 bytes are all
    `verified`, joined by counter to complete three-phase groups of the matching sf_*.bin dump.
  * March 16: dumps/*.msc.bin. ks = phase-0 tail XOR 0xFF, kept only when phases 1-2 decrypt to the
    framed idle message with a valid CRC (scripts/tail_fill_audit.idle_prefixes).
  * November 27 receiver: examples/nov27/receiver/keys.npz rows with all 16 bytes crc_supported (no trailer).

Each row: counter (uint32), ks (16 bytes), trailer (96 bytes, zeros when absent), has_trailer,
tails (3 x 16 received text-tail bytes), capture index. Nothing here predicts or infers key bytes.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from tail_fill_audit import idle_prefixes, read_groups  # noqa: E402

REF = ROOT / 'contrib/kcbsdrm/reference'
NOV = {
    'keys_records_2026-11-25.npz': ['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
    'keys_records_2026-11-25_1246KST_merged.npz': ['sf_2026-11-25_1246KST_6140_merged.bin'],
    'keys_records_2026-11-25_2242KST_3205_hl5ntr.npz': ['sf_2026-11-25_2242KST_3205_hl5ntr.bin'],
    'keys_records_2026-11-26_0500KST_3205_hl5ntr.npz': ['sf_2026-11-26_0500KST_3205_hl5ntr.bin'],
    'keys_records_2026-11-26_0642KST_merged.npz': ['sf_2026-11-26_0642KST_merged.bin'],
    'keys_records_2026-11-26_1008KST_merged.npz': ['sf_2026-11-26_1008KST_merged.bin'],
}


def trailer(du3):
    return np.concatenate([du3[0, 668:698], du3[1, 665:698], du3[2, 664:697]])


def main(out):
    rows, captures, receipts = [], [], []
    for keyfile, sfs in NOV.items():
        z = np.load(REF / keyfile)
        counters, du, _, conflicts, stats = read_groups([REF / s for s in sfs])
        index = {int(c): i for i, c in enumerate(counters)}
        cap = len(captures)
        captures.append(keyfile[13:-4])
        kept = joined = 0
        for c, k, v in zip(z['counters'], z['ks'], z['verified']):
            if not v.all():
                continue
            kept += 1
            i = index.get(int(c))
            has = i is not None
            joined += has
            rows.append((int(c), k.astype(np.uint8), trailer(du[i]) if has else np.zeros(96, np.uint8), has,
                         du[i, :, 698:714] if has else np.zeros((3, 16), np.uint8), cap))
        receipts.append(dict(capture=captures[-1], verified_rows=kept, with_trailer=joined,
                             complete_groups=int(len(counters)), conflicts=len(conflicts)))
    paths = sorted((ROOT / 'dumps').glob('*.msc.bin'))
    counters, du, _, conflicts, _ = read_groups(paths)
    ks, ok = idle_prefixes(du[:, :, 698:714])
    cap = len(captures)
    captures.append('march16-idle')
    for i in np.flatnonzero(ok):
        rows.append((int(counters[i]), ks[i].astype(np.uint8), trailer(du[i]), True, du[i, :, 698:714], cap))
    receipts.append(dict(capture='march16-idle', verified_rows=int(ok.sum()), with_trailer=int(ok.sum()),
                         complete_groups=int(len(counters)), conflicts=len(conflicts)))
    z = np.load(ROOT / 'examples/nov27/receiver/keys.npz')
    cap = len(captures)
    captures.append('nov27-receiver')
    n27 = 0
    for c, k, v in zip(z['counters'], z['ks'], z['crc_supported']):
        if v.all():
            n27 += 1
            rows.append((int(c), k.astype(np.uint8), np.zeros(96, np.uint8), False, np.zeros((3, 16), np.uint8), cap))
    receipts.append(dict(capture='nov27-receiver', verified_rows=n27, with_trailer=0))

    # One row per counter; identical duplicates collapse, conflicting duplicates are dropped and counted.
    by = {}
    clash = set()
    for r in rows:
        if r[0] in by and bytes(by[r[0]][1]) != bytes(r[1]):
            clash.add(r[0])
        by.setdefault(r[0], r)
    for c in clash:
        by.pop(c)
    order = sorted(by)
    arr = dict(counter=np.array(order, np.uint32),
               ks=np.stack([by[c][1] for c in order]),
               trailer=np.stack([by[c][2] for c in order]),
               has_trailer=np.array([by[c][3] for c in order]),
               tails=np.stack([by[c][4] for c in order]),
               capture=np.array([by[c][5] for c in order], np.int16),
               capture_names=np.array(captures))
    np.savez_compressed(out, **arr)
    summary = dict(rows=len(order), with_trailer=int(arr['has_trailer'].sum()), conflicting_counters=len(clash),
                   unique_16byte_keys=len({bytes(k) for k in arr['ks']}), per_capture=receipts,
                   sha256=hashlib.sha256(Path(out).read_bytes()).hexdigest())
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
