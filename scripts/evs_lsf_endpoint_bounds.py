"""Conservative absolute endpoint LSF intervals for received 12.8 kHz EVS speech."""
from functools import lru_cache
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations
from evs_direct_lsf_residual import _GENERIC, _VOICED_AR, _VOICED_SAFE, _quotient_bounds


_LAYOUTS = (_GENERIC, _VOICED_SAFE, _VOICED_AR)
_ORIGINS = {1: 'safety_net', 2: 'consecutive_generic', 3: 'autoregressive_predecessor'}
_SPACING = np.arange(16)*70.
# Covers single-precision residual, prediction and addition rounding at this
# sample rate. Each resulting endpoint is rounded outward to integer Hz.
_ROUNDING_HZ = np.array([-.01, .01])[:, None]


@lru_cache(maxsize=1)
def _tables():
    # Derived population extrema, not decoder executables or fitted speech data.
    path = Path(__file__).with_name('evs_lsf_endpoint_limits.npz')
    with np.load(path, allow_pickle=False) as archive:
        return {k:archive[k] for k in archive.files}


def _stabilized_bounds(interval):
    # Stock sorts the LSFs then enforces a 70 Hz gap in both directions.
    # Subtracting the gap ramp makes the forward pass a cumulative maximum.
    ordered = np.sort(interval + _ROUNDING_HZ, axis=-1) - _SPACING
    ordered = np.maximum.accumulate(ordered, axis=-1)
    spaced = np.clip(ordered, 70., 6400.-16*70.) + _SPACING
    spaced[...,0,:] = np.floor(spaced[...,0,:])
    spaced[...,1,:] = np.ceil(spaced[...,1,:])
    return spaced


def endpoint_bounds(direct_octets, direct_octet_mask, word_coordinates):
    """Return inclusive lower/upper Hertz and origin on an ordered native word timeline.

    Each bound has shape (n,16) and each origin has shape (n,). Unknown
    endpoints use NaN and origin zero. No state bridges a coordinate gap,
    an unsupported mode or a quotient range containing a reserved index.
    """
    words, mask = _observations(direct_octets, direct_octet_mask)
    coords = np.asarray(word_coordinates)
    if (words.ndim != 2 or coords.shape != (len(words),) or coords.dtype.kind not in 'iu'
            or np.any(coords[1:] <= coords[:-1])):
        raise ValueError('expected one strictly increasing integer coordinate per 33-octet word')
    n = len(words)
    origin = np.zeros(n, np.uint8)
    result = np.full((n, 2, 16), np.nan, np.float32)
    if not n:
        return result[:,0], result[:,1], origin

    tables = _tables()
    mode = words[:,0]
    family = mode & 0xfc
    layout = np.select([np.isin(family,(0x50,0x98)), (family==0x58) & ((mode&2)!=0),
                        (family==0x58) & ((mode&2)==0)], [0,1,2], default=-1)
    valid = np.zeros(n,bool)
    residual = np.zeros((n,2,16),np.float64)
    for i, definition in enumerate(_LAYOUTS):
        rows = np.flatnonzero(mask[:,0] & (layout==i))
        if not len(rows):
            continue
        lo, hi = _quotient_bounds(words[rows],mask[rows],definition)
        legal = hi < definition.ends[-1]
        rows = rows[legal]
        valid[rows] = True
        coarse = tables[f'coarse_{i}']
        residual[rows] = coarse[mode[rows] & (len(coarse)-1)]
        residual[rows,:,8:] += tables[f'high_{i}']
        # Include the whole first and last block. Dropping their unused rows
        # would require the complete codebook at receiver runtime.
        pairs, inverse = np.unique(np.column_stack([lo[legal]//64,hi[legal]//64]),axis=0,return_inverse=True)
        limits = np.empty((len(pairs),2,8),np.int16)
        low, high = tables[f'low_{i}']
        for j,(start,end) in enumerate(pairs):
            limits[j,0] = low[start:end+1].min(axis=0)
            limits[j,1] = high[start:end+1].max(axis=0)
        residual[rows,:,:8] += limits[inverse]

    means = tables['mode_means']
    safe = valid & (layout==1)
    result[safe] = _stabilized_bounds(means[1]+residual[safe])
    origin[safe] = 1
    adjacent = np.r_[False, valid[1:] & valid[:-1] & (np.diff(coords)==1)]
    generic = layout==0
    paired = np.flatnonzero(adjacent & generic & np.r_[False,generic[:-1]])
    result[paired] = _stabilized_bounds(means[0]+residual[paired]+residual[paired-1]/3.)
    origin[paired] = 2
    for row in np.flatnonzero(adjacent & (layout==2)):
        if origin[row-1]:
            previous = result[row-1].astype(np.float64)
            prediction = means[2] + tables['ar']*(previous-means[2])
            result[row] = _stabilized_bounds(prediction+residual[row])
            origin[row] = 3
    return result[:,0], result[:,1], origin


def export_endpoint_bounds(projection, output):
    """Write sparse native coordinates and conservative absolute endpoint LSF intervals."""
    with np.load(projection, allow_pickle=False) as source:
        ticks = source['ticks']
        words, mask = source['direct_octets'], source['direct_octet_mask']
    if ticks.ndim != 1 or words.shape != (len(ticks), 20, 33) or mask.shape != words.shape:
        raise ValueError('expected twenty ordered slots per native tick')
    if (ticks.dtype.kind not in 'iu' or np.any(ticks < 0) or np.any(ticks > 3 * 0xffffffff + 2)
            or np.any(ticks[1:] <= ticks[:-1])):
        raise ValueError('expected increasing native ticks in the counter and phase range')
    coordinates = (20 * ticks.astype(np.int64)[:, None] + np.arange(20)).ravel()
    low,high,origin = endpoint_bounds(words.reshape(-1,33),mask.reshape(-1,33),coordinates)
    used = np.flatnonzero(origin)
    row,slot = np.divmod(used,20)
    selected = origin[used]
    with Path(output).open('xb') as f:
        np.savez_compressed(f,ticks=ticks[row],slots=slot.astype(np.uint8),mode_octets=words[row,slot,0],
                            lower_hz=low[used].astype(np.uint16),upper_hz=high[used].astype(np.uint16),
                            origin=selected)
    return dict(format='evs-absolute-lsf-bounds-v1',frames_with_bounds=len(used),bounded_coordinates=16*len(used),
                frames_by_origin={name:int(np.sum(selected==code)) for code,name in _ORIGINS.items()},
                origin_codes=_ORIGINS.copy(),units='Inclusive Hz for sixteen ordered endpoint line spectral frequencies.')
