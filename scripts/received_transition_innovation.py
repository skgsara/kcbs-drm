"""Export exact signed fixed-codebook samples of EVS TRANSITION speech frames."""
from pathlib import Path

import numpy as np

from evs_transition_innovation import transition_innovation


def export_transition_innovation(projection, output):
    with np.load(projection, allow_pickle=False) as source:
        ticks, words, mask = (source[k] for k in ('ticks', 'direct_octets', 'direct_octet_mask'))
    if (ticks.ndim != 1 or ticks.dtype.kind not in 'iu' or np.any(ticks < 0)
            or np.any(ticks > 3 * 0xffffffff + 2) or np.any(ticks[1:] <= ticks[:-1])
            or words.shape != (len(ticks), 20, 33) or words.dtype != np.uint8
            or mask.shape != words.shape or mask.dtype != bool):
        raise ValueError('expected 20 masked words per increasing native tick')
    row, slot = np.nonzero(mask[..., 0] & ((words[..., 0] & 0xfc) == 0x60))
    samples, exact = transition_innovation(words[row,slot], mask[row,slot])
    present = exact.any(axis=(1,2))
    row, slot = row[present], slot[present]
    values, known = samples[present], exact[present]
    with Path(output).open('xb') as f:
        np.savez_compressed(f, ticks=ticks[row], slots=slot.astype(np.uint8), mode_octets=words[row,slot,0],
                            samples=values, known_samples_packed=np.packbits(known, axis=-1, bitorder='big'))
    nonzero = values != 0
    return dict(format='kcbs-direct-transition-innovation-v1', core_sample_rate_hz=12800,
                observed_transition_words=len(present), words_with_exact_samples=len(values),
                words_with_nonzero_samples=int(nonzero.any(axis=(1,2)).sum()),
                exact_samples=int(known.sum()), exact_nonzero_samples=int(nonzero.sum()),
                exact_nonzero_by_subframe=nonzero.sum(axis=(0,2)).tolist(),
                coordinates='ticks = 3*counter + phase. slots = 4*cycle + zero-based position.',
                layout='samples[row,subframe,sample] is the signed fixed-codebook value before shaping and gain. '
                       'Unpack known_samples_packed MSB first on the last axis to obtain the (rows,4,64) evidence mask. '
                       'An unmarked sample is a zero placeholder. A marked zero is exact.')
