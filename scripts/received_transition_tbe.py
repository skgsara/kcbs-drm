"""Sparse superwideband TBE index constraints in observed KCBS ACELP transition words."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from project_evs_group import DIRECT_COLUMNS


# The four observed octets select these starts among the seven TS 26.443
# transition classes. Classifying any further would require unreceived bits.
_STARTS = {0x60: (227, 231, 233), 0x61: (227, 230, 232), 0x62: (233,), 0x63: (233,)}
FIELD_NAMES = ('shape', 'frame', 'q0', 'q1', 'q2', 'q3', 'q4', 'mirror', 'grid')
FIELD_WIDTHS = (5, 5, 4, 4, 3, 3, 3, 2, 2)


@lru_cache(maxsize=None)
def _domains(width):
    """Look up a 32-bit set of all indices matching a field's visible mask/value."""
    size = 1 << width
    table = np.zeros((size, size), dtype=np.uint32)
    for mask in range(size):
        for index in range(size):
            table[mask, index & mask] |= np.uint32(1 << index)
    return table


def _at_start(words, visible, start, width):
    value = np.zeros(len(words), dtype=np.uint8)
    mask = np.zeros_like(value)
    for i in range(start, start+width):
        octet, bit = divmod(i, 8)
        valid = visible[:, octet]
        mask = (mask << 1) | valid
        value = (value << 1) | (((words[:, octet] >> (7-bit)) & 1) * valid)
    return _domains(width)[mask, value]


def transition_tbe(words, mask):
    """Return input row indices, index domains and per-bit consensus for transition words.

    index_domains has dtype uint32. Set bit v denotes a possible index v.
    Zero is the sentinel for the unconstrained full domain. known_bit_values
    and known_bit_masks refer to the raw unsigned quantizer index itself.
    """
    words = np.asarray(words)
    mask = np.asarray(mask)
    if words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8 or mask.shape != words.shape or mask.dtype != bool:
        raise ValueError('expected masked uint8 words and boolean evidence of shape N x 33')
    rows = np.flatnonzero(mask[:, 0] & ((words[:, 0] & 0xfc) == 0x60))
    selected = words[rows]
    visible = mask[rows] & DIRECT_COLUMNS
    domains = np.zeros((len(rows), len(FIELD_WIDTHS)), dtype=np.uint32)
    for mode, starts in _STARTS.items():
        which = np.flatnonzero(selected[:, 0] == mode)
        if not which.size:
            continue
        current = selected[which]
        evidence = visible[which]
        offset = 0
        for j, width in enumerate(FIELD_WIDTHS):
            union = np.zeros(len(which), dtype=np.uint32)
            for start in starts:
                union |= _at_start(current, evidence, start+offset, width)
            domains[which, j] = union
            offset += width
    known_mask = np.zeros(domains.shape, dtype=np.uint8)
    known_value = np.zeros_like(known_mask)
    for j, width in enumerate(FIELD_WIDTHS):
        full = np.uint32((1 << (1 << width)) - 1)
        possible = domains[:, j]
        for k in range(width):
            bit = 1 << k
            one = np.uint32(sum(1 << v for v in range(1 << width) if v & bit))
            known_one = (possible & (full ^ one)) == 0
            known_zero = (possible & one) == 0
            known_value[:, j] |= known_one.astype(np.uint8)*bit
            known_mask[:, j] |= (known_one | known_zero).astype(np.uint8)*bit
        possible[possible == full] = 0
    return rows, domains, known_mask, known_value


def export_transition_tbe(projection, output):
    """Write one row per observed transition word, preserving mode-only observations."""
    with np.load(projection, allow_pickle=False) as data:
        ticks, words, mask = (data[k] for k in ('ticks', 'direct_octets', 'direct_octet_mask'))
    if (ticks.ndim != 1 or ticks.dtype.kind not in 'iu' or np.any(ticks < 0)
            or np.any(ticks > 3*0xffffffff+2) or np.any(ticks[1:] <= ticks[:-1])
            or words.shape != (len(ticks), 20, 33) or mask.shape != words.shape):
        raise ValueError('expected 20 masked words per increasing native tick')
    row, domains, known_mask, known_value = transition_tbe(words.reshape(-1,33), mask.reshape(-1,33))
    unit, slot = np.divmod(row,20)
    modes = words[unit, slot, 0]
    with Path(output).open('xb') as f:
        np.savez_compressed(f, ticks=ticks[unit], slots=slot.astype(np.uint8), mode_octets=modes,
                            field_names=np.array(FIELD_NAMES), field_widths=np.array(FIELD_WIDTHS, dtype=np.uint8),
                            index_domains=domains, known_bit_masks=known_mask, known_bit_values=known_value)
    constrained = domains != 0
    exact = known_mask == np.array([(1 << w)-1 for w in FIELD_WIDTHS], dtype=np.uint8)
    return dict(format='kcbs-direct-transition-tbe-v1', observed_transition_words=len(row),
                words_with_constrained_indices=int(constrained.any(axis=1).sum()),
                words_with_mode_only=int((~constrained.any(axis=1)).sum()),
                words_with_exact_indices=int(exact.any(axis=1).sum()),
                exact_indices_by_field=dict(zip(FIELD_NAMES, exact.sum(axis=0).tolist())),
                constrained_indices_by_field=dict(zip(FIELD_NAMES, constrained.sum(axis=0).tolist())),
                certified_index_bits=int(np.unpackbits(known_mask).sum()),
                coordinates='ticks = 3*counter + phase. slots = 4*cycle + zero-based position.',
                layout='Each index_domains uint32 is a bitset of possible quantizer values. '
                       'Bit v admits value v. Zero denotes the unconstrained full domain. '
                       'known_bit_masks and known_bit_values describe the certified bits within each quantizer index.')
