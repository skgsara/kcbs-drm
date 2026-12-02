"""Directly determined low-eight-dimensional EVS endpoint lattice residual fields."""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from evs_direct_acoustics import _observations


# TS 26.443 mslvq_com.c, rom_com.c. Each public leader is a multiset of
# unsigned coordinates, with a fixed number of distinct signed permutations.
# The accompanying stock study generates these constants from init_lvq().
_POPULATION = np.array([112,128,1120,16,1024,1792,1344,3584,256,8960,112,7168,
                        1024,7168,6720,224,8960,7168,26880,448,4480,7168,21504])
_RADIUS_SQUARED = np.array([2,2,4,4,4,6,6,6,8,8,8,8,8,10,10,10,10,10,12,12,12,12,12])
_DENSE = np.array([0,1,0,0,1,0,0,1,1,0,0,1,1,0,0,0,1,1,0,0,0,1,1],bool)
_PERMUTATIONS = np.array([28,1,70,8,8,28,168,28,1,280,28,56,8,56,420,56,70,56,420,56,280,56,168])
_PARITY = np.array([0,1,0,0,-1,0,0,1,0,0,0,-1,1,0,0,0,1,-1,0,0,0,-1,1])


@dataclass(frozen=True)
class _Layout:
    width: int
    divisor: int
    ends: np.ndarray
    gains: np.ndarray
    leaders: np.ndarray
    squared_norms: np.ndarray
    norm_runs: np.ndarray


def _layout(width, divisor, settings):
    # Quotient zero selects the zero vector. Successive positive intervals
    # select a scale and a leader of the first eight-dimensional subvector.
    count = [1]
    gains = [0.]
    leaders = [-1]
    squared_norms = [0.]
    for gain, size in settings:
        gain = float(np.float32(gain))
        count.extend(_POPULATION[:size])
        gains.extend([gain] * size)
        leaders.extend(range(size))
        squared_norms.extend(gain**2 * _RADIUS_SQUARED[:size])
    norm_runs = np.r_[0, np.cumsum(np.diff(squared_norms) != 0)]
    return _Layout(width, divisor, np.cumsum(count), np.array(gains,np.float32),
                   np.array(leaders,np.int8), np.array(squared_norms), norm_runs)


_GENERIC = _layout(32, 14897, ((.712,23), (1.012,23), (1.549,17)))
_VOICED_SAFE = _layout(28, 6833, ((.922,13), (1.493,8), (3.369,5)))
_VOICED_AR = _layout(30, 14897, ((.845,16), (1.379,13), (2.566,5)))


def _quotient_bounds(words, mask, layout):
    # The endpoint payload ends at word bit 43. Each 15-bit limb arrives
    # MSB first, and the least significant limb arrives first.
    low = np.zeros(len(words),np.int64)
    missing = np.zeros_like(low)
    for limb in range(0,layout.width,15):
        size = min(15,layout.width-limb)
        for offset in range(size):
            byte,bit = divmod(43-layout.width+limb+offset,8)
            shift = limb+size-1-offset
            value = ((words[:,byte] >> (7-bit)) & 1).astype(np.int64)
            visible = mask[:,byte]
            low |= (visible*value) << shift
            missing |= (~visible).astype(np.int64) << shift
    return low//layout.divisor, (low | missing)//layout.divisor


def lsf_residual(direct_octets, direct_octet_mask):
    """Read primary SWB/TBE GENERIC/VOICED endpoint lattice parameters.

    Inputs have shape (..., 33). Scalar fields follow the leading dimensions.
    coordinate_sign appends dimension 8 in stock core LSF coordinate order.
    Numeric placeholders are NaN for scale/norm, -2 for leader and 0 for
    coordinate signs. Each field has a same-shaped *_mask array.
    """
    words, mask = _observations(direct_octets,direct_octet_mask)
    shape = words.shape[:-1]
    words, mask = words.reshape(-1,33), mask.reshape(-1,33)
    scale = np.full(len(words),np.nan,np.float32)
    squared_norm = np.full(len(words),np.nan)
    leader = np.full(len(words),-2,np.int8)
    signs = np.zeros((len(words),8),np.int8)
    mode = words[:,0]
    family = mode & 0xfc
    voiced = family == 0x58
    supported = (
        (np.isin(family,(0x50,0x98)),_GENERIC),
        (voiced & ((mode & 2) != 0),_VOICED_SAFE),
        (voiced & ((mode & 2) == 0),_VOICED_AR),
    )
    for eligible,layout in supported:
        rows = np.flatnonzero(eligible & mask[:,0])
        lo,hi = _quotient_bounds(words[rows],mask[rows],layout)
        # An interval admitting a reserved index cannot guarantee a field.
        valid = hi < layout.ends[-1]
        rows,lo,hi = rows[valid],lo[valid],hi[valid]
        first = np.searchsorted(layout.ends,lo,side='right')
        last = np.searchsorted(layout.ends,hi,side='right')
        same_scale = layout.gains[first] == layout.gains[last]
        scale[rows[same_scale]] = layout.gains[first[same_scale]]
        same_norm = layout.norm_runs[first] == layout.norm_runs[last]
        squared_norm[rows[same_norm]] = layout.squared_norms[first[same_norm]]
        same_leader = first == last
        selected = layout.leaders[first]
        leader[rows[same_leader]] = selected[same_leader]
        dense = same_leader & (selected >= 0) & _DENSE[np.maximum(selected,0)]
        # With every coordinate nonzero, each sign bit has a fixed position
        # in decode_sign_pc1(). Keep only bits constant over the entire range.
        selected = selected[dense]
        start = layout.ends[first[dense]-1]
        sign_lo = (lo[dense]-start)//_PERMUTATIONS[selected]
        sign_hi = (hi[dense]-start)//_PERMUTATIONS[selected]
        parity = _PARITY[selected]
        rows = rows[dense]
        for dim in range(8):
            fixed = (sign_lo >> dim) == (sign_hi >> dim)
            if dim == 7:
                fixed &= parity == 0
            signs[rows[fixed],dim] = 1-2*((sign_lo[fixed] >> dim) & 1)
        fixed_parity = (parity != 0) & (sign_lo == sign_hi)
        signs[rows[fixed_parity],7] = signs[rows[fixed_parity],:7].prod(axis=1)*parity[fixed_parity]
    scale, squared_norm, leader = (x.reshape(shape) for x in (scale,squared_norm,leader))
    signs = signs.reshape((*shape,8))
    return dict(scale=scale, scale_mask=np.isfinite(scale), squared_norm=squared_norm,
                squared_norm_mask=np.isfinite(squared_norm), leader=leader, leader_mask=leader != -2,
                coordinate_sign=signs, coordinate_sign_mask=signs != 0)


_FIELDS = {
    'scale': 'Dimensionless public lattice scale. Zero denotes the zero vector.',
    'squared_norm': 'Dimensionless squared L2 norm of the scaled first eight lattice coordinates, '
                    'before applying their stock LSF standard deviations.',
    'leader': 'Public combinatorial leader index of this subvector. -1 denotes the zero vector.',
    'coordinate_sign': 'Unitless +1 or -1 direction of the lattice correction in core LSF coordinates 0..7, '
                       'before adding the regular vector quantizer and predictor.',
}


def export_lsf_residual(projection, output):
    """Write sparse slot coordinates, fields and observation masks to an NPZ archive."""
    with np.load(projection,allow_pickle=False) as source:
        ticks, words, known = (source[key] for key in ('ticks','direct_octets','direct_octet_mask'))
    if ticks.ndim != 1 or words.shape != (len(ticks),20,33) or known.shape != words.shape:
        raise ValueError('inconsistent direct-slot projection dimensions')
    fields = lsf_residual(words,known)
    sign_mask = fields['coordinate_sign_mask']
    any_field = fields['scale_mask'] | fields['squared_norm_mask'] | fields['leader_mask'] | sign_mask.any(axis=-1)
    rows,slots = np.nonzero(any_field)
    coordinates = ('divmod(ticks[i],3) gives (counter,phase). '
                   'divmod(slots[i],4) gives (cycle,zero-based position).')
    version = 'kcbs-direct-lsf-residual-v1'
    with Path(output).open('xb') as stream:
        np.savez_compressed(stream, format=version, ticks=ticks[rows], slots=slots.astype(np.uint8),
                            mode_octets=words[rows,slots,0], core_lsf_coordinate=np.arange(8,dtype=np.uint8),
                            coordinates=coordinates, field_definitions=json.dumps(_FIELDS),
                            **{k:v[rows,slots] for k,v in fields.items()})
    return dict(format=version, coordinates=coordinates, fields=_FIELDS.copy(),
                slots_with_observed_mode=int(known[...,0].sum()), slots_with_fields=len(slots),
                slots_with_scale=int(fields['scale_mask'].sum()),
                slots_with_squared_norm=int(fields['squared_norm_mask'].sum()),
                slots_with_leader=int(fields['leader_mask'].sum()),
                slots_with_coordinate_sign=int(sign_mask.any(axis=-1).sum()),
                coordinate_signs=int(sign_mask.sum()), by_coordinate_sign=sign_mask.sum(axis=(0,1)).tolist())
