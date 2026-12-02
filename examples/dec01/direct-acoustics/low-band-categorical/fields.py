"""Categorical portions of the early endpoint and midpoint of directly observed EVS words.

Rows are 33-octet SWB/TBE words. Only the 22 universally observed octets may
contain input. Use words[:, 0] separately as the exact mode condition. The six
categories partition bits; empirical independence is neither required nor implied.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DIRECT = np.arange(33) % 3 != 1
NAMES = ('midpoint_index', 'lattice_prefix', 'lattice_octet2_high',
         'lattice_octet2_low', 'lattice_octet3_remainder', 'lattice_octet5_remainder')
CARDINALITIES = (32, 256, 16, 16, 64, 8)
# Absolute zero-based MSB-first word bit positions in descending categorical
# significance. The generic lattice prefix spans the two transmitted limbs.
BIT_POSITIONS = {
    'generic': (tuple(range(43,48)), (41,42,*range(26,32)), tuple(range(16,20)),
                tuple(range(20,24)), (24,25), (40,)),
    'voiced_safety_net': (tuple(range(43,47)), (30,31), tuple(range(16,20)),
                         tuple(range(20,24)), tuple(range(24,30)), (40,41,42)),
    'voiced_ar': (tuple(range(43,47)), tuple(range(28,32)), tuple(range(16,20)),
                  tuple(range(20,24)), tuple(range(24,28)), (40,41,42)),
}


def layouts(mode):
    family = mode & 0xfc
    return {'generic': np.isin(family, (0x50,0x98)),
            'voiced_safety_net': (family==0x58) & ((mode & 2)!=0),
            'voiced_ar': (family==0x58) & ((mode & 2)==0)}


def keys(words, observed=None):
    """Return int16[N,6]. Unknown or unsupported fields are -1.

    Optionally provide the per-row 33-octet Boolean direct-reception mask. If
    absent, every one of the 22 universal octets is present. The masks establish
    observed values, including legitimate zero. A physically missing input must
    use a zero placeholder. Each label requires the mode octet and every octet
    holding one or more of that label's exact bits. There is no history or fit.
    """
    words = np.asarray(words)
    if words.dtype!=np.uint8 or words.ndim!=2 or words.shape[1]!=33:
        raise ValueError('expected uint8[N,33] direct words')
    if observed is None:
        observed = np.broadcast_to(DIRECT, words.shape)
    else:
        observed = np.asarray(observed)
        if observed.shape!=words.shape or observed.dtype!=bool or observed[:,~DIRECT].any():
            raise ValueError('expected matching Boolean 22-octet direct mask')
    if words[~observed].any():
        raise ValueError('unavailable octets must be zero')
    result = np.full((len(words), len(NAMES)), -1, dtype=np.int16)
    for layout, matches in layouts(words[:,0]).items():
        rows = np.flatnonzero(matches & observed[:,0])
        if not len(rows):
            continue
        for column, positions in enumerate(BIT_POSITIONS[layout]):
            value = np.zeros(len(rows),np.int16)
            available = np.ones(len(rows),bool)
            for position in positions:
                byte, bit = divmod(position,8)
                value = (value << 1) | ((words[rows,byte] >> (7-bit)) & 1)
                available &= observed[rows,byte]
            result[rows[available], column] = value[available]
    return result


def fixtures():
    # Each selected input bit changes precisely one label, with its proper
    # significance. Every unselected bit in the direct payload has zero effect.
    tested = 0
    for layout,mode in (('generic',0x50), ('generic',0x98), ('voiced_safety_net',0x5a), ('voiced_ar',0x58)):
        partition = BIT_POSITIONS[layout]
        used = [bit for group in partition for bit in group]
        expected = {*range(16,32), *range(40,48 if layout=='generic' else 47)}
        assert set(used)==expected and len(set(used))==len(used)
        assert all(DIRECT[pos//8] for pos in used)
        cases = np.zeros((33*8,33),np.uint8)
        cases[:,0] = mode
        for bit in range(8,33*8):
            if DIRECT[bit//8]:
                cases[bit,bit//8] = 1 << (7-bit%8)
        found = keys(cases)
        correct = np.zeros(found.shape, np.int16)
        for col, group in enumerate(partition):
            for i,bit in enumerate(group):
                correct[bit,col] = 1 << (len(group)-i-1)
        np.testing.assert_array_equal(found,correct)
        masks = np.broadcast_to(DIRECT,(len(NAMES)+1,33)).copy()
        masks[0,0] = False
        for j,group in enumerate(partition):
            masks[j+1,group[0]//8] = False
        masked = np.zeros_like(masks,np.uint8)
        masked[1:,0] = mode
        got = keys(masked,masks)
        np.testing.assert_array_equal(got[0],np.full(len(NAMES),-1))
        for row in range(1,len(got)):
            for j,group in enumerate(partition):
                assert (got[row,j]>=0)==all(masks[row,bit//8] for bit in group)
        tested += len(found) + len(got)
    word=np.zeros((1,33),np.uint8)
    assert (keys(word)==-1).all()
    assert keys(word[:0]).shape==(0,6)
    word[0,1]=127
    try:
        keys(word)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted a nonzero unknown octet')
    return tested


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def audit():
    count = fixtures()
    sys.path.insert(0,str(ROOT/'scripts'))
    sys.path.insert(0,str(HERE.parent/'speech-generalization'))
    from evs_direct_lsf import midpoint_lsf_weights
    from prepare_korean import direct_words
    donor = 'librivox-en-spc160-duringmusic'
    path = ROOT/'work/dec01-iq/issue4-acelp/run1'/donor/'speech.192'
    physical_pin = HERE.parent/'endpoint-acoustics/physical.json'
    stock_pin = HERE.parent/'lsf-visible/stock.json'
    stock = json.loads(stock_pin.read_bytes())['cases'][donor]
    assert digest(path)==json.loads(physical_pin.read_bytes())['development'][donor]['stream_sha256']
    words = direct_words(path)
    mask = np.broadcast_to(DIRECT,words.shape)
    extracted = keys(words)
    np.testing.assert_array_equal(extracted,keys(words,mask))
    np.testing.assert_array_equal(extracted,keys(words[::-1])[::-1])
    supported = (extracted>=0).all(axis=1)
    assert np.all((extracted==-1).all(axis=1) == ~supported)
    np.testing.assert_array_equal(extracted[:,0],midpoint_lsf_weights(words,mask)[0])
    assert int(supported.sum())*16==stock['exact_weight_values']
    stats = {}
    lattice_width = {'generic':32, 'voiced_safety_net':28, 'voiced_ar':30}
    # Check the prefix independently by indexing bits by numerical significance
    # in TS 26.443's low-limb-first storage. Every prefix bit must be received.
    view = np.unpackbits(words,axis=1)
    for layout, select in layouts(words[:,0]).items():
        width = lattice_width[layout]
        rank_positions = np.empty(width,np.int16)
        for at in range(0,width,15):
            limb = min(15,width-at)
            rank_positions[at:at+limb] = 43-width+at+np.arange(limb-1,-1,-1)
        high = rank_positions[::-1]
        k = 0
        while k<len(high) and DIRECT[high[k]//8]:
            k+=1
        assert tuple(high[:k])==BIT_POSITIONS[layout][1]
        prefix = view[select][:,high[:k]] @ (1<<np.arange(k-1,-1,-1))
        np.testing.assert_array_equal(extracted[select,1],prefix)
        # Reassemble only the received literal fragments and the observed midpoint.
        for col, group in enumerate(BIT_POSITIONS[layout]):
            canonical = view[select][:,group] @ (1<<np.arange(len(group)-1,-1,-1))
            np.testing.assert_array_equal(extracted[select,col],canonical)
        stats[layout] = dict(rows=int(select.sum()),cardinalities=[1<<len(bits) for bits in BIT_POSITIONS[layout]],
                             matched_longest_direct_lattice_prefix=True)

    exact = {}
    for mode in np.unique(words[supported,0]):
        labels = extracted[words[:,0]==mode]
        _,duplicates = np.unique(labels,axis=0,return_counts=True)
        distinct = [len(np.unique(keys)) for keys in labels.T]
        assert all(0<n<=maximum for n,maximum in zip(distinct,CARDINALITIES))
        exact[f'0x{mode:02x}'] = dict(rows=len(labels),distinct_by_field=distinct,distinct_six_key_tuples=len(duplicates),
                                     rows_in_once_observed_tuples=int(np.count_nonzero(duplicates==1)))
    return dict(version=1,names=NAMES,max_cardinalities=CARDINALITIES,bit_positions_msb_first=BIT_POSITIONS,
                eligible_by_layout=stats,donor=donor,frames=len(words),supported=int(supported.sum()),
                unsupported=int((~supported).sum()),by_exact_mode=exact,
                stock_checked_midpoint_indices=int(supported.sum()),independent_prefix_matches=int(supported.sum()),
                synthetic_bit_and_mask_cases=count,direct_octets_sha256=sha256(words[:,DIRECT].tobytes()).hexdigest(),
                categorical_array_sha256=sha256(extracted.astype('<i2').tobytes()).hexdigest(),stream_sha256=digest(path),
                stock_midpoint_receipt_sha256=digest(stock_pin),stock_endpoint_receipt_sha256=digest(physical_pin),
                field_reader_sha256=digest(Path(__file__)))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Check low-band categorical labels on one open A1 donor.')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    receipt=audit()
    with args.output.open('x') as handle:
        json.dump(receipt,handle,allow_nan=False,indent=2)
        handle.write('\n')
