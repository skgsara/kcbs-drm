"""Observability of the first eight-dimensional lattice residual's scale and shell."""
import numpy as np


def partitions(public_table):
    tables = []
    for line in public_table.splitlines():
        tag,*cells = line.split()
        if tag == 'MODE':
            layout,width,divisor,limit = map(int,cells)
            assert layout == len(tables)
            table = dict(width=width,divisor=divisor,limit=limit,
                         entries=[(0,1,-1,-1,0.,0.,1,0,1,0)])
            tables.append(table)
        else:
            start,end,stage,leader,gain,norm,distinct,dense,permutations,parity = cells
            assert int(start) == table['entries'][-1][1]
            table['entries'].append((int(start),int(end),int(stage),int(leader),
                                     float(gain),float(norm),int(distinct),
                                     int(dense),int(permutations),int(parity)))
    for table in tables:
        assert table['limit'] == table['entries'][-1][1]
    return tables


def quotient_bounds(words, mask, start, width, divisor):
    """Arithmetic bounds from visible bits. The limbs are least significant first."""
    low, missing = (np.zeros(len(words),np.int64) for _ in range(2))
    for limb_start in range(0,width,15):
        size = min(15,width-limb_start)
        for j in range(size):
            byte,bit = divmod(start+limb_start+j,8)
            place = limb_start+size-1-j
            received = mask[:,byte]
            value = ((words[:,byte] >> (7-bit)) & 1).astype(np.int64)
            low |= (received*value) << place
            missing |= (~received).astype(np.int64) << place
    return low//divisor, (low | missing)//divisor


def observed_shell(words, mask, tables):
    """Return scale, normalized squared L2 norm and leader identity when bounded."""
    mode = words[:,0]
    generic = np.isin(mode & 0xfc,(0x50,0x98))
    voiced = (mode & 0xfc) == 0x58
    layouts = (generic,voiced & ((mode & 2)!=0),voiced & ((mode & 2)==0))
    result = {name:np.full(len(words),np.nan) for name in ('scale','norm2','leader','uniform_magnitude')}
    result['coordinate_sign'] = np.full((len(words),8),np.nan)
    for supported,table in zip(layouts,tables,strict=True):
        at = np.flatnonzero(supported & mask[:,0])
        entries = np.array(table['entries'])
        lo,hi = quotient_bounds(words[at],mask[at],43-table['width'],table['width'],table['divisor'])
        valid = hi < table['limit']
        at,lo,hi = at[valid],lo[valid],hi[valid]
        a = np.searchsorted(entries[:,1],lo,side='right')
        b = np.searchsorted(entries[:,1],hi,side='right')
        # Scale ordinal is monotone. Equal nonadjacent radii require checking
        # every public boundary enclosing the interval, including either end.
        same_stage = entries[a,2] == entries[b,2]
        result['scale'][at[same_stage]] = entries[a[same_stage],4]
        blocks = np.r_[0,np.cumsum(entries[:-1,5] != entries[1:,5])]
        same_norm = blocks[a] == blocks[b]
        result['norm2'][at[same_norm]] = entries[a[same_norm],5]
        same_leader = a == b
        result['leader'][at[same_leader]] = entries[a[same_leader],3]
        uniform = same_leader & (entries[a,6] == 1)
        result['uniform_magnitude'][at[uniform]] = np.sqrt(entries[a[uniform],5]/8)
        # For a dense leader every coordinate consumes one sign bit. Higher
        # sign-ordinal bits can be constant over the entire enclosing range,
        # independently of the permutation and the unknown lower sign bits.
        dense = same_leader & (entries[a,7] == 1)
        start, permutations, parity = entries[a[dense]][:,[0,8,9]].astype(np.int64).T
        first = (lo[dense]-start)//permutations
        last = (hi[dense]-start)//permutations
        positions = at[dense]
        for dim in range(8):
            known = (first >> dim) == (last >> dim)
            if dim == 7:
                known &= parity == 0
            result['coordinate_sign'][positions[known],dim] = 1-2*((first[known] >> dim) & 1)
        fixed_parity = (parity != 0) & (first == last)
        signs = result['coordinate_sign'][positions[fixed_parity],:7]
        result['coordinate_sign'][positions[fixed_parity],7] = signs.prod(axis=1)*parity[fixed_parity]
    return result
