"""Signed ACELP innovation tracks directly carried on 13.2 kb/s SWB 0xFA HQ switches."""
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_pulses import _VECTORS


def switch_tracks(direct_octets, direct_octet_mask):
    """Return 64 signed unshaped samples and four track-availability flags.

    FA signals a switch from the 12.8 kHz ACELP core. In the 36-bit
    codebook at word bit 210, tracks 0 and 3 have both their 8-bit fields
    and extra high bits in the universal direct octets. Output zeroes on
    unavailable tracks are placeholders.
    """
    words, known = _observations(direct_octets, direct_octet_mask)
    eligible = known[..., 0] & (words[..., 0] == 0xfa)
    samples = np.zeros((*words.shape[:-1], 64), dtype=np.int8)
    present = np.zeros((*words.shape[:-1], 4), dtype=bool)
    for track in (0, 3):
        start = 26 + track
        available = eligible & known[..., start] & known[..., start+1] & known[..., 30]
        present[..., track] = available
        # Bits 210+8*t..217+8*t, and bit 242+t as the index MSB.
        low = (((words[..., start][available].astype(np.uint16) & 63) << 2)
               | (words[..., start+1][available] >> 6))
        high = (words[..., 30][available] >> (5-track)) & 1
        rank = low | (high.astype(np.uint16) << 8)
        samples[..., track::4][available] = _VECTORS[9][rank]
    return samples, present


def export_hq_switch_tracks(projection, output):
    """Save sparse HQ switching slots in the same coordinates as direct-slots.npz."""
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, known = (source[name] for name in ("ticks", "direct_octets", "direct_octet_mask"))
    if words.shape != (len(ticks), 20, 33):
        raise ValueError("inconsistent direct-slot dimensions")
    pulses, tracks = switch_tracks(words, known)
    rows, slots = np.nonzero(tracks.any(axis=-1))
    available = tracks[rows, slots]
    samples = pulses[rows, slots]
    with Path(output).open("xb") as stream:
        np.savez_compressed(stream, ticks=ticks[rows], slots=slots.astype(np.uint8),
                            pulses=samples, known_tracks=available)
    return dict(format="kcbs-direct-hq-switch-tracks-v1",
                fa_slots=int(np.count_nonzero(known[..., 0] & (words[..., 0] == 0xfa))),
                slots_with_tracks=len(rows), tracks_by_number=available.sum(axis=0).tolist(),
                known_samples=int(16*available.sum()), occupied_samples=int(np.count_nonzero(samples)),
                signed_unit_pulses=int(np.abs(samples).sum()),
                layout="divmod(ticks[i],3) gives counter and phase. divmod(slots[i],4) gives cycle "
                       "and zero-based position. For each available track t, pulses[i,t::4] gives its "
                       "16 signed unshaped ACELP values in the 5 ms transition subframe. "
                       "Zeroes on unavailable tracks are placeholders.")
