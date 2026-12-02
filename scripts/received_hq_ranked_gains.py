"""Fine-gain constraints for the four highest allocation ranks in ordinary SWB HQ."""
from functools import lru_cache
from pathlib import Path

import numpy as np


# TS 26.443 mdct_spectrum_fine_gain_{enc,dec}, exact Q14 amplitude tables.
_LONG = np.array([15555, 17259], dtype=np.float32) / 16384
_SHORT = np.array([12634, 21247], dtype=np.float32) / 16384


@lru_cache(maxsize=1)
def _lookup():
    """Build tables indexed only by the ordinary mode and the received last octet."""
    tail = np.arange(256)[:, None]
    rank = np.arange(4)
    selectors = np.empty((2, 256, 4), dtype=np.int8)
    gains = np.empty((2, 256, 4, 2), dtype=np.float32)
    counts = np.empty((2, 256, 2), dtype=np.uint8)
    # NORMAL: BWE uses 0..6 bits after the fine gains, depending on final P2A flags.
    # TRANSIENT: no trailing BWE bits. HARMONIC: exactly four BWE bits.
    normal_transient = [(suffix, _LONG) for suffix in range(7)] + [(0, _SHORT)]
    for mode_index, layouts in enumerate((normal_transient, [(4, _LONG)])):
        lows, highs, low_gains, high_gains = [], [], [], []
        for suffix, table in layouts:
            shift = suffix + rank  # rank zero is last on the wire, most allocated
            known = shift < 8
            bit = (tail >> shift) & 1
            low = np.where(known, bit, 0)
            high = np.where(known, bit, 1)
            lows.append(low)
            highs.append(high)
            low_gains.append(table[low])
            high_gains.append(table[high])
        lo, hi = np.min(lows, axis=0), np.max(highs, axis=0)
        selectors[mode_index] = np.where(lo == hi, lo, -1)
        gains[mode_index, :, :, 0] = np.min(low_gains, axis=0)
        gains[mode_index, :, :, 1] = np.max(high_gains, axis=0)
        # Each layout shares one suffix across all four ranks. Count within a
        # layout first so positive support survives ambiguity about its rank.
        counts[mode_index, :, 0] = np.min(np.sum(lows, axis=2), axis=0)
        counts[mode_index, :, 1] = np.max(np.sum(highs, axis=2), axis=0)
    return selectors, gains, counts


def export_hq_ranked_gains(projection, output):
    """Export rows only when mode and final octet are both directly observed."""
    with np.load(projection, allow_pickle=False) as data:
        ticks, words, known = (data[k] for k in ("ticks", "direct_octets", "direct_octet_mask"))
    if (ticks.ndim != 1 or ticks.dtype.kind not in "iu" or np.any(ticks < 0)
            or np.any(ticks > 3*0xffffffff+2) or np.any(ticks[1:] <= ticks[:-1])
            or words.dtype != np.uint8 or words.shape != (len(ticks), 20, 33)
            or known.shape != words.shape or known.dtype != bool):
        raise ValueError("expected 20 masked unsigned 33-octet words per increasing native tick")
    eligible_mode = known[:, :, 0] & np.isin(words[:, :, 0], [0xf8, 0xf9])
    row, slot = np.nonzero(eligible_mode & known[:, :, 32])
    mode = words[row, slot, 0]
    tail = words[row, slot, 32]
    selectors, gains, positive_counts = (table[mode-0xf8, tail] for table in _lookup())
    with Path(output).open("xb") as f:
        np.savez_compressed(f, ticks=ticks[row], slots=slot.astype(np.uint8), mode_octets=mode,
                            allocation_rank_selector=selectors, allocation_rank_amplitude_bounds=gains,
                            positive_selector_count_bounds=positive_counts)
    return dict(format="kcbs-hq-ranked-fine-gains-v1", observed_hq_modes=int(eligible_mode.sum()),
                words_with_mode_and_tail=len(row), words_by_mode={f"{m:02X}": int((mode == m).sum()) for m in (0xf8, 0xf9)},
                exact_selectors_by_rank=(selectors >= 0).sum(axis=0).tolist(),
                exact_amplitude_gains_by_rank=(gains[:, :, 0] == gains[:, :, 1]).sum(axis=0).tolist(),
                words_certifying_positive_energy=int(np.count_nonzero(positive_counts[:, 0])),
                certified_positive_band_instances=int(positive_counts[:, 0].sum()),
                coordinates="ticks = 3*counter + phase. slots = 4*cycle + zero-based position.",
                rank_order="Ranks 0 through 3 in decreasing stock transform bit allocation. Physical frequency bands depend on the word.",
                bounds="Amplitude bounds enclose the pre-noise TCQ fine gain. Selector -1 is unresolved. "
                       "positive_selector_count_bounds encloses the count of high selectors among the four ranks. "
                       "Its lower end certifies this many distinct bands with positive original and pre-gain coded energy. "
                       "A high selector certifies sum(x*y)/sum(y*y) above 1.00140380859375 "
                       "(1.033966064453125 for a short transform) in that band, using stock arithmetic. "
                       "Absolute energy and individual coefficient signs are unresolved.")
