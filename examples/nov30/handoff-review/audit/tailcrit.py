"""TAIL_OK criterion (identical copy of tail_check.tail_ok, importable without running tail_check)."""
import numpy as np
from pulse import KIND_PULSES


def tail_ok(frames, rec, d):
    """(n,) bool for frames (n,33) and their LIGHT records."""
    bits = np.unpackbits(np.asarray(frames, np.uint8), axis=1)       # (n, 264) MSB first
    ok = np.zeros(len(frames), bool)
    for i, r in enumerate(rec):
        if r['kind'] != KIND_PULSES:
            continue
        a, e = int(r['bit_ar_end']), int(r['bit_tcq_block_end'])
        if a > e:
            continue
        ok[i] = not bits[i, min(e, a + d):e].any()
    return ok
