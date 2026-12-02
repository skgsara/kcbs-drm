"""Group-six PVQ support in two directly observed 13.2 kb/s SWB INACTIVE layouts."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations


_FIRST_STEP = 268435455
# Stock 32-bit rc_help after the first 16-way update, second index size, raw suffix bits.
_GEOMETRY = {74: (1560671, 2736, 4), 98: (1048575, 256, 0)}


def _masked_ceiling(lower, mask, pattern):
    """Smallest unsigned code >= lower having every fixed bit in pattern, or 2**32."""
    differing = (lower ^ pattern) & mask
    # Copy the common prefix; increase the lowest permitted zero at or above
    # the highest forced difference, and set the suffix to its smallest value.
    exponent = np.frexp(differing)[1].astype(np.int64)
    first_difference = 1 << np.maximum(exponent - 1, 0)
    increases = ((~lower & (~mask | pattern)) & -first_difference) | (1 << 32)
    increase = increases & -increases
    smallest = (lower & -(increase << 1)) | increase | (pattern & (increase - 1))
    return np.where(differing == 0, lower, np.minimum(smallest, 1 << 32))


@lru_cache(maxsize=512)
def _expand(size, raw_bits, high_bitmap, raw_mask, raw_pattern, first_overflow):
    highs = np.flatnonzero(np.frombuffer(high_bitmap, np.bool_))
    suffixes = np.arange(1 << raw_bits)
    suffixes = suffixes[(suffixes & raw_mask) == raw_pattern]
    index = ((highs[:, None] << raw_bits) | suffixes).ravel()
    # pvq_decode sets an out-of-range rank to zero; a previous bad rank
    # leaves the persistent per-frame ber_occured_in_pvq flag set.
    index = np.where(index < size, index, 0)
    if first_overflow:
        index = np.append(index, 0)
    unique = np.unique(index).astype(np.int16)
    unique.setflags(write=False)
    return unique


def _candidate_ranks(words, known, start):
    """Admissible stock ranks for words with a common range-stream offset."""
    step, size, raw_bits = _GEOMETRY[start]
    # The first uniform update preserves a range above 2**24. The second
    # symbol is decided from the original 32 bits, before its renormalization.
    offsets = start + np.arange(32)
    weights = 1 << np.arange(31, -1, -1, dtype=np.int64)
    obs = known[:, offsets // 8]
    mask = obs @ weights
    pattern = (((words[:, offsets // 8] >> (7 - offsets % 8)) & 1) & obs) @ weights
    # rc_offset before the two leading signs is 233. If raw_bits=4, the
    # four-bit get_indice begins at 227 and ends at 230, with stream MSB first.
    raw_mask = np.where(known[:, 28], (1 << raw_bits) - 1, 0)
    raw_pattern = (words[:, 28] >> 1) & raw_mask
    highest = pattern | (~mask & 0xffffffff)
    first_min = pattern // _FIRST_STEP
    first_max = highest // _FIRST_STEP

    max_high = (_FIRST_STEP - 1) // step
    delta_low = np.arange(max_high + 1, dtype=np.int64) * step
    delta_high = np.minimum(delta_low + step - 1, _FIRST_STEP - 1)
    result = []
    for i in range(0, len(words), 256):
        sl = slice(i, i + 256)
        accepted = np.zeros((len(mask[sl]), max_high + 1), np.bool_)
        for first in range(int(np.min(first_min[sl])), min(15, int(np.max(first_max[sl]))) + 1):
            rows = np.flatnonzero((first_min[sl] <= first) & (first <= first_max[sl]))
            if not len(rows):
                continue
            begin = first * _FIRST_STEP
            ceiling = _masked_ceiling(begin + delta_low, mask[sl][rows, None], pattern[sl][rows, None])
            accepted[rows] |= ceiling <= begin + delta_high
        for j, high_flags in enumerate(accepted):
            result.append(_expand(size, raw_bits, high_flags.tobytes(), int(raw_mask[i+j]),
                                  int(raw_pattern[i+j]), bool(first_max[i+j] >= 16)))
    return result


@lru_cache(maxsize=48)
def _magnitudes(dim, pulses):
    """MPVQ absolute shape per rank, in the order of TS 26.443 index_pvq_opt.c."""
    if dim == 1:
        table = np.array([[pulses]], np.uint8)
    else:
        # Rank zero puts every pulse in the first coordinate. Subsequent
        # groups move increasingly many pulses to the suffix. Each nonempty
        # suffix following a nonzero magnitude carries an independent sign,
        # so two consecutive ranks then have the same suffix magnitudes.
        groups = []
        for tail in range(pulses + 1):
            magnitude = pulses - tail
            suffix = _magnitudes(dim - 1, tail)
            if magnitude and tail:
                suffix = np.repeat(suffix, 2, axis=0)
            groups.append(np.column_stack((np.full(len(suffix), magnitude, np.uint8), suffix)))
        table = np.concatenate(groups)
    table.setflags(write=False)
    return table


@lru_cache(maxsize=512)
def _shape_summary(pulses, rank_bytes):
    ranks = np.frombuffer(rank_bytes, '<i2')
    shape = _magnitudes(16, pulses)[ranks]
    support = shape != 0
    squared = shape**2
    profile = (squared / squared.sum(axis=1, keepdims=True)).mean(axis=0)
    first = support.argmax(axis=1)
    # The first interval of minimum width touched by every admissible shape.
    prefix = np.pad(np.cumsum(support, axis=1), ((0, 0), (1, 0)))
    for width in range(1, 17):
        hit = (prefix[:, width:] > prefix[:, :-width]).all(axis=0)
        if hit.any():
            low = int(hit.argmax())
            return profile, support.any(axis=0), (first.min(), first.max()), (low, low + width)


def gsc_inactive_band6(words, known):
    """Read sparse layout rows; first/interval coordinates are local to physical band 6."""
    words, known = _observations(words, known)
    if words.ndim != 2 or known[:, 1::3].any():
        raise ValueError("expected a frame-major directly received EF0201 projection")
    pitch = words[:, 5] & 15
    eligible = (known[:, 0] & known[:, 5] & ((words[:, 0] & 252) == 0x74) &
                ((pitch == 0) | ((pitch <= 10) & ((words[:, 5] & 16) == 0))))
    rows = np.flatnonzero(eligible)
    pulses = np.where(pitch[rows] == 0, 3, 2).astype(np.int8)
    n = len(rows)
    profile = np.empty((n, 16), np.float32)
    possible = np.empty((n, 16), bool)
    first = np.empty((n, 2), np.int8)
    interval = np.empty((n, 2), np.int8)
    counts = np.empty(n, np.int16)
    for k, start in ((3, 74), (2, 98)):
        j = np.flatnonzero(pulses == k)
        selected = rows[j]
        ranks = _candidate_ranks(words[selected], known[selected], start)
        for i, allowed in zip(j, ranks, strict=True):
            counts[i] = len(allowed)
            profile[i], possible[i], first[i], interval[i] = _shape_summary(k, allowed.astype('<i2', copy=False).tobytes())
    return dict(row=rows, k=pulses, rank_count=counts, profile=profile, possible=possible,
                first_bounds=first, occupied_interval=interval)


def export_gsc_inactive_band6(projection, output):
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, known = (source[key] for key in ("ticks", "direct_octets", "direct_octet_mask"))
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot dimensions")
    fields = gsc_inactive_band6(words.reshape(-1, 33), known.reshape(-1, 33))
    tick_row, slots = divmod(fields.pop("row"), 20)
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[tick_row], slots=slots.astype(np.uint8),
                            bin_centers_hz=(96.5 + np.arange(16)) * 25, **fields)
    excluded = ~fields["possible"]
    return dict(format="kcbs-direct-gsc-inactive-band6-v1", layout_slots=len(slots),
                three_pulse_slots=int((fields["k"] == 3).sum()),
                slots_with_excluded_bins=int(excluded.any(axis=1).sum()), total_excluded_bins=int(excluded.sum()),
                slots_with_nonuniform_profile=int((np.ptp(fields["profile"], axis=1) > 1e-7).sum()),
                quantity="Pre-gain, pre-noise 16-bin PVQ shape in physical group six. False possible values "
                         "certify zero pulses. first_bounds is the inclusive range of the first occupied bin. "
                         "occupied_interval is the shortest half-open local bin interval touched by every "
                         "admissible shape, with ties resolved at the lowest frequency. profile estimates "
                         "squared unit-shape energy by weighting each compatible rank equally.")
