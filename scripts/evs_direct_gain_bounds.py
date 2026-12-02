"""Public-codebook bounds for observed portions of 13.2 kb/s EVS ACELP joint gains."""
import json
from pathlib import Path
from typing import NamedTuple

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_gains import _GAIN_TABLE


class GainBounds(NamedTuple):
    """All arrays have one entry per 5 ms subframe in chronological order."""

    visible_bits: np.ndarray
    pitch_min: np.ndarray
    pitch_max: np.ndarray
    pitch_mean: np.ndarray
    correction_min: np.ndarray
    correction_max: np.ndarray
    correction_mean: np.ndarray


def _public_summary(reduce):
    # A ternary digit stands for received zero, received one, or unavailable.
    # Combine the two public halves of each axis before examining any frames.
    table = _GAIN_TABLE.astype(np.float64).reshape((2,)*6+(2,))
    for axis in range(6):
        zero,one = np.take(table,0,axis),np.take(table,1,axis)
        combined = (zero+one)/2 if reduce == 'mean' else reduce(zero,one)
        table = np.concatenate((table,np.expand_dims(combined,axis)),axis=axis)
    return table.reshape(3**6,2)


_STATS = np.stack([_public_summary(f) for f in (np.minimum,np.maximum,'mean')],axis=-1)


def joint_gain_bounds(direct_octets, direct_octet_mask):
    """Read the observation count, bounds and uniform table means of each gain.

    Each result has shape (..., 4). Inputs are 33-octet words and their
    boolean direct-reception masks. A zero count gives NaN measurements. A
    count of six returns the two exact gains. Partial fields give independent
    min/max ranges plus the uniform conditional *acoustic* mean; neither
    component's mean need occur in any individual codebook row.

    Scale is linear and dimensionless. The correction multiplies the stock
    predicted innovation gain, whose final value also uses shaped-code energy.
    """
    words,mask = _observations(direct_octets,direct_octet_mask)
    shape = (*words.shape[:-1],4)
    count = np.zeros(shape,np.uint8)
    stats = np.full((*shape,2,3),np.nan)
    family = words[...,0] & 0xfc
    for selected,starts in ((np.isin(family,(0x50,0x98)),(93,134,178,227)),
                            (family==0x58,(91,139,179,227))):
        eligible = mask[...,0] & selected
        for sf,start in enumerate(starts):
            code = np.zeros(words.shape[:-1],np.int16)
            observed = np.zeros(words.shape[:-1],np.uint8)
            for bit in range(start,start+6):
                octet,offset = divmod(bit,8)
                known = mask[...,octet]
                digit = np.where(known,(words[...,octet] >> (7-offset)) & 1,2)
                code = 3*code + digit
                observed += known
            usable = eligible & (observed>0)
            count[...,sf] = np.where(eligible,observed,count[...,sf])
            target = stats[...,sf,:,:]
            target[...] = np.where(usable[...,None,None],_STATS[code],target)
    return GainBounds(count,*(stats[...,parameter,summary] for parameter in range(2) for summary in range(3)))


def export_gain_bounds(projection, output):
    """Write one sparse row per 5 ms subframe with a partially observed joint gain."""
    with np.load(projection,allow_pickle=False) as source:
        ticks, words, known = (source[key] for key in ('ticks','direct_octets','direct_octet_mask'))
    if ticks.ndim != 1 or words.shape != (len(ticks),20,33) or known.shape != words.shape:
        raise ValueError('inconsistent direct-slot projection dimensions')
    gains = joint_gain_bounds(words,known)
    partial = (gains.visible_bits > 0) & (gains.visible_bits < 6)
    rows,slots,subframes = np.nonzero(partial)
    count = gains.visible_bits[partial]
    fields = {
        'pitch_gain_min/max': 'Inclusive observed-data bounds on the linear, dimensionless adaptive pitch gain.',
        'innovation_factor_min/max': 'Inclusive observed-data bounds on the linear, dimensionless '
                                     'fixed-codebook correction before shaped-code energy normalization.',
        '*_uniform_mean_estimate': 'Arithmetic mean of the component over the public codebook rows '
                                   'sharing the observed bits, weighted equally.',
    }
    coordinates = ('divmod(ticks[i],3) gives (counter,phase). divmod(slots[i],4) gives '
                   '(cycle,zero-based position). subframes[i] is the zero-based 5 ms subframe.')
    version = 'kcbs-direct-gain-bounds-v1'
    with Path(output).open('xb') as stream:
        np.savez_compressed(stream, format=version, coordinates=coordinates, field_definitions=json.dumps(fields),
                            ticks=ticks[rows], slots=slots.astype(np.uint8), subframes=subframes.astype(np.uint8),
                            mode_octets=words[rows,slots,0], visible_bits=count,
                            pitch_gain_min=gains.pitch_min[partial], pitch_gain_max=gains.pitch_max[partial],
                            innovation_factor_min=gains.correction_min[partial],
                            innovation_factor_max=gains.correction_max[partial],
                            pitch_gain_uniform_mean_estimate=gains.pitch_mean[partial],
                            innovation_factor_uniform_mean_estimate=gains.correction_mean[partial])
    return dict(format=version, coordinates=coordinates, fields=fields,
                slots_with_fields=int(partial.any(axis=-1).sum()), bounded_subframes=len(rows),
                by_subframe=partial.sum(axis=(0,1)).tolist(),
                by_visible_bits={str(i):int((count==i).sum()) for i in range(1,6)})
