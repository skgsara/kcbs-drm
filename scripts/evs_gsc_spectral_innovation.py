"""Certified signed components of two stock noisy SWB GSC spectral innovation vectors."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_gsc_envelope import gsc_envelope
from evs_gsc_codebooks import MEAN_CODEBOOK, MEAN_OFFSET


@lru_cache(maxsize=1)
def two_pulse_tables():
    """Stock MPVQ order for two pulses in 16 bins (TS 26.443 index_pvq_opt.c)."""
    code = np.zeros((2, 256, 16), np.int8)
    rank = 0
    for first in range(16):
        code[:, rank, first] = [2, -2]
        rank += 1
        for second in range(first + 1, 16):
            for later_sign in (1, -1):
                code[:, rank, first] = [1, -1]
                code[:, rank, second] = later_sign
                rank += 1
    unit = code / np.linalg.norm(code, axis=-1, keepdims=True)
    common = np.empty((2, 64, 16))
    for lead in range(2):
        for residue in range(64):
            possible = unit[lead, residue::64]
            differences = possible[1:] - possible[0]
            # The four legal shapes have the same projection orthogonal to their differences.
            common[lead, residue] = possible[0] - np.linalg.pinv(differences) @ (differences @ possible[0])
    # Remove numerical residuals at algebraically zero coordinates before the float32 export.
    common[np.abs(common) < 1e-12] = 0.0
    return code, unit, common


def _range_ranks(words, known):
    # The five unaligned forward range digits A..E start at stream bit 182.
    # Each interval includes every value allowed by the observed pieces of its digit.
    u, v, x, y = (words[:, k].astype(np.int64) for k in (23, 24, 26, 27))
    ku, kv, kx, ky = (known[:, k] for k in (23, 24, 26, 27))
    a = np.where(ku, u >> 2, 0)
    b = np.where(ku, (u & 3) << 6, 0) + np.where(kv, v >> 2, 0)
    c = np.where(kv, (v & 3) << 6, 0)
    d = np.where(kx, x >> 2, 0)
    e = np.where(kx, (x & 3) << 6, 0) + np.where(ky, y >> 2, 0)
    a_max = a + np.where(ku, 192, 255)
    b_max = b + np.where(ku, 0, 192) + np.where(kv, 0, 63)
    c_max = c + np.where(kv, 63, 255)
    d_max = d + np.where(kx, 192, 255)
    e_max = e + np.where(kx, 0, 192) + np.where(ky, 0, 63)

    unit0, unit1 = (1 << 24) - 1, (1 << 24) - 2
    low = (b << 16) + (c << 8) + d + a
    high = (b_max << 16) + (c_max << 8) + d_max + a_max
    carry = low // unit0
    fixed = carry == high // unit0
    residue = np.where(fixed & ku, (a + carry) % 64, -1)
    lower = (((low - carry * unit0) << 8) + e) // unit1
    upper = (((high - carry * unit0) << 8) + e_max) // unit1
    rank = np.where(fixed & (lower == upper) & (lower < 256), lower, -1)
    return residue.astype(np.int16), rank.astype(np.int16), (low, high, e, e_max)


def _admissible_ranks(low, high, e_low, e_high):
    """Union of all lawful second-rank intervals across possible first carries."""
    unit0, unit1 = (1 << 24) - 1, (1 << 24) - 2
    ranks = set()
    for carry in range(low // unit0, high // unit0 + 1):
        first = max(low, carry * unit0) - carry * unit0
        last = min(high, (carry + 1) * unit0 - 1) - carry * unit0
        smallest = ((first << 8) + e_low) // unit1
        largest = ((last << 8) + e_high) // unit1
        ranks.update(range(max(0, smallest), min(255, largest) + 1))
    return tuple(sorted(ranks))


@lru_cache(maxsize=512)
def _shared_second_projection(ranks):
    """Maximal unit-vector projection invariant over all admissible ranks and lead signs."""
    vector = np.zeros(16)
    if not ranks:
        return vector
    code = two_pulse_tables()[0]
    positive_lead = code[0, list(ranks)].copy()
    negative_lead = code[1, list(ranks)]
    # A coordinate changed by any legal leading sign must be orthogonal to the result.
    uncertain = (positive_lead != negative_lead).any(axis=0)
    positive_lead[:, uncertain] = 0
    if not (np.abs(positive_lead).sum(axis=1) == 1).all():
        return vector
    pos = (positive_lead > 0).any(axis=0)
    neg = (positive_lead < 0).any(axis=0)
    if (pos & neg).any():
        return vector
    # Every remaining legal row has one signed pulse on this support. Their common
    # projection assigns equal absolute weight and has squared length 1/(2*m).
    support = np.count_nonzero(pos | neg)
    vector[pos] = 1 / (np.sqrt(2) * support)
    vector[neg] = -1 / (np.sqrt(2) * support)
    return vector


def gsc_spectral_innovation(words, known):
    """Report rows of the noisy SWB AUDIO layout and mask each established field."""
    words, known = _observations(words, known)
    if words.ndim != 2 or known[:, 1::3].any():
        raise ValueError("expected a frame-major direct EF0201 octet projection")
    pitch = (words[:, 5] >> 3) & 15
    rows = np.flatnonzero(known[:, 0] & known[:, 5] & ((words[:, 0] & 252) == 0x68) &
                          ((words[:, 5] & 128) != 0) & (pitch >= 1) & (pitch <= 10))
    words, known = words[rows], known[rows]
    residue, rank, bounds = _range_ranks(words, known)
    shape, _ = gsc_envelope(words, known)
    means = (MEAN_OFFSET[0] + MEAN_CODEBOOK).reshape(-1, 4).min(axis=0)
    minimum = means[words[:, 20] >> 6, None] + shape[:, 3:8]
    # Subsequent energy-based allocation may select band zero again on a zero tie.
    # Three strictly positive alternatives prove the first vector survives the map.
    destination = known[:, 20] & ((minimum > 1 / 4096).sum(axis=1) >= 3)
    signed = (residue >= 0) & destination & known[:, 29]
    code, _, common = two_pulse_tables()
    p = np.zeros((len(rows), 16), np.float32)
    p[signed] = common[words[signed, 29] >> 7, residue[signed]]

    exact = rank >= 0
    magnitude = np.full((len(rows), 16), -1, dtype=np.int8)
    magnitude[exact] = abs(code[0, rank[exact]])
    signed_mask = np.zeros((len(rows), 16), bool)
    signed_mask[exact] = code[0, rank[exact]] == code[1, rank[exact]]
    pulses = np.zeros((len(rows), 16), np.int8)
    pulses[exact] = code[0, rank[exact]] * signed_mask[exact]
    common_second = np.zeros((len(rows), 16), np.float32)
    common_second[exact] = pulses[exact] / np.linalg.norm(magnitude[exact], axis=1, keepdims=True)
    rank_count = np.ones(len(rows), np.int16)
    for i in np.flatnonzero(~exact):
        candidates = _admissible_ranks(*(int(bound[i]) for bound in bounds))
        rank_count[i] = len(candidates)
        common_second[i] = _shared_second_projection(candidates)
    return dict(row=rows, first_rank_mod64=residue, band0_destination_proven=destination,
                band0_signed_mask=signed, band0_common_unit=p, band1_rank=rank,
                band1_shape_mask=exact, band1_magnitudes=magnitude,
                band1_signed_mask=signed_mask, band1_signed_pulses=pulses, band1_common_unit=common_second,
                band1_common_mask=common_second.any(axis=1), band1_admissible_rank_count=rank_count)


def export_gsc_spectral_innovation(projection, output):
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, known = (source[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    if words.shape != (len(ticks), 20, 33) or known.shape != words.shape:
        raise ValueError("inconsistent direct-slot dimensions")
    data = gsc_spectral_innovation(words.reshape(-1, 33), known.reshape(-1, 33))
    row = data.pop("row")
    keep = data["band0_signed_mask"] | data["band1_shape_mask"] | data["band1_common_mask"]
    tick_row, slot = divmod(row[keep], 20)
    with Path(output).open("xb") as archive:
        np.savez_compressed(archive, ticks=ticks[tick_row], slots=slot.astype(np.uint8),
                            bin_centers_hz=(np.arange(32) + .5) * 25,
                            **{k: v[keep] for k, v in data.items()})
    nonzero = np.any(data["band1_signed_pulses"] != 0, axis=1)
    return dict(format="kcbs-direct-gsc-spectral-innovation-v1", layout_slots=len(row),
                slots_with_evidence=int(keep.sum()), signed_lower_projections=int(data["band0_signed_mask"].sum()),
                second_band_exact_ranks=int(data["band1_shape_mask"].sum()), signed_later_pulses=int(nonzero.sum()),
                signed_second_band_projections=int(data["band1_common_mask"].sum()),
                ambiguous_rank_signed_projections=int((data["band1_common_mask"] & ~data["band1_shape_mask"]).sum()),
                quantity="Normalized pre-gain, pre-mix GSC innovation. In bins 0..15 band0_common_unit is "
                         "the invariant orthogonal projection of every possible unit shape. In bins 16..31 "
                         "band1_magnitudes gives exact integer pulse magnitudes when band1_shape_mask is true. "
                         "band1_signed_pulses gives signed integer counts only at band1_signed_mask. Divide by "
                         "the norm of the complete magnitude vector for unit shape. band1_common_unit gives a signed "
                         "linear projection shared by every admissible rank and leading sign, independently "
                         "validated by band1_common_mask. With ambiguous ranks, its bins jointly represent a "
                         "component of the unit shape. Each slot is 20 ms.")
