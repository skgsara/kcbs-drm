"""Validate sparse transition TBE index evidence without reference recordings or EVS tools."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from project_evs_group import DIRECT_COLUMNS, WORD_OFFSETS, projected_octets
from received_evs_packets import PACKET_BYTES
from received_transition_tbe import FIELD_WIDTHS, export_transition_tbe, transition_tbe


def possibilities(word, mask, positions, width):
    """Independent reference: explicitly try every quantizer value at every compatible start."""
    result = set()
    for position in positions:
        for candidate in range(1 << width):
            compatible = True
            for i in range(width):
                octet, bit = divmod(position+i, 8)
                if mask[octet] and DIRECT_COLUMNS[octet]:
                    actual = (int(word[octet]) >> (7-bit)) & 1
                    proposed = (candidate >> (width-1-i)) & 1
                    if actual != proposed:
                        compatible = False
            if compatible:
                result.add(candidate)
    return result


class TransitionTbe(unittest.TestCase):
    def test_possible_value_sets_and_individual_bits(self):
        rng = np.random.default_rng(26337)
        words = rng.integers(0,256,(64,33),dtype=np.uint8)
        words[:,0] = np.tile([0x60,0x61,0x62,0x63],16)
        masks = rng.random(words.shape) > .14
        masks[:,0] = True
        rows, domains, known, values = transition_tbe(words,masks)
        self.assertEqual(domains.dtype,np.uint32)
        np.testing.assert_array_equal(rows,np.arange(len(words)))
        for n in rows:
            starts = {0x60:[231,227,233], 0x61:[232,230,227], 0x62:[233], 0x63:[233]}[words[n,0]]
            for j, width in enumerate(FIELD_WIDTHS):
                choices = possibilities(words[n], masks[n], starts, width)
                wanted = sum(1 << v for v in choices) if len(choices) < 1 << width else 0
                self.assertEqual(int(domains[n,j]), wanted)
                for bit in range(width):
                    bit_values = {(v >> bit) & 1 for v in choices}
                    self.assertEqual(bool(int(known[n,j]) & (1 << bit)),len(bit_values)==1)
                    self.assertEqual(bool(int(values[n,j]) & (1 << bit)),bit_values=={1})
                starts = [s+width for s in starts]
        changed = np.where(masks & DIRECT_COLUMNS,words,~words).astype(np.uint8)
        for actual, expected in zip(transition_tbe(changed,masks), (rows,domains,known,values), strict=True):
            np.testing.assert_array_equal(actual,expected)

    def test_mode_only_absence_and_signed_high_bit(self):
        w=np.full((5,33),255,np.uint8)
        w[:,0]=[0x62,0x63,0x60,0x61,0x50]
        mask=np.zeros_like(w,dtype=bool)
        mask[:,0]=[True,True,True,False,True]
        mask[1]=True
        rows, domains, known, values=transition_tbe(w,mask)
        np.testing.assert_array_equal(rows,[0,1,2])
        self.assertFalse(np.any(domains[[0,2]]))
        self.assertFalse(np.any(known[[0,2]]))
        self.assertEqual(int(domains[1,0]),1<<31)
        self.assertEqual(int(domains[1,1]),1<<31)
        self.assertEqual(int(values[1,0]),31)
        self.assertEqual(int(domains[1,4]),0)

    def test_real_missing_packet_coordinates(self):
        # All twenty mode bytes occupy source locations fixed by the real packer.
        units=np.full((3,716),255,np.uint8)
        units[:,WORD_OFFSETS[:,0]]=0x62
        packets=np.zeros((3,4),bool)
        packets[0]=True
        packets[1,0]=True
        words, _, mask=projected_octets(units,packets)
        with TemporaryDirectory() as temp:
            root=Path(temp)
            np.savez(root/'in.npz',ticks=np.array([13,41,49]),direct_octets=words,direct_octet_mask=mask)
            stats=export_transition_tbe(root/'in.npz',root/'out.npz')
            with np.load(root/'out.npz',allow_pickle=False) as z:
                expected_modes=np.nonzero(mask[:,:,0])
                np.testing.assert_array_equal(z['ticks'],np.array([13,41,49])[expected_modes[0]])
                np.testing.assert_array_equal(z['slots'],expected_modes[1])
                self.assertFalse(np.any(z['ticks']==49))
                first_modes=np.flatnonzero(WORD_OFFSETS[:,0]//PACKET_BYTES==0)
                for slot in first_modes:
                    row=np.flatnonzero((z['ticks']==41)&(z['slots']==slot))[0]
                    # A lost packet removes every field whose possible bits all lived in it.
                    visible=mask[1,slot]
                    for j,width in enumerate(FIELD_WIDTHS):
                        start=233+sum(FIELD_WIDTHS[:j])
                        if not any(visible[i//8] for i in range(start,start+width)):
                            self.assertEqual(int(z['index_domains'][row,j]),0)
                            self.assertEqual(int(z['known_bit_masks'][row,j]),0)
                self.assertEqual(stats['observed_transition_words'],len(z['ticks']))
                self.assertEqual(z['index_domains'].shape,(len(z['ticks']),9))
            self.assertGreater(stats['words_with_mode_only'],0)

    def test_empty_and_invalid_clock(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            for label,ticks in [('empty',[]),('duplicate',[7,7])]:
                words=np.zeros((len(ticks),20,33),dtype=np.uint8)
                np.savez(root/(label+'.npz'),ticks=np.array(ticks,dtype=np.int64),
                         direct_octets=words,direct_octet_mask=words.astype(bool))
            result=export_transition_tbe(root/'empty.npz',root/'ok.npz')
            self.assertEqual(result['certified_index_bits'],0)
            with np.load(root/'ok.npz') as z:self.assertEqual(z['index_domains'].shape,(0,9))
            with self.assertRaises(ValueError):
                export_transition_tbe(root/'duplicate.npz',root/'bad.npz')


if __name__ == '__main__':
    unittest.main()
