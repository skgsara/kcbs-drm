"""Verify ACELP gain lookup; set EVS_DIRECT_STOCK=1 for a source-level replay."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from evs_direct_gains import joint_gains


class DirectGains(unittest.TestCase):
    def test_complete_bits_for_each_subframe(self):
        starts = ((93,134,178,227), (91,139,179,227))
        bits = np.zeros((2,64,264), dtype=np.uint8)
        ranks = np.arange(64, dtype=np.uint8)
        coded = np.unpackbits(ranks[:,None], axis=1)[:,2:]
        for mode, offsets in enumerate(starts):
            for start in offsets:
                bits[mode, :, start:start+6] = coded
        words = np.packbits(bits, axis=-1)
        words[:, :, 0] = np.array([[0x50], [0x5b]])
        mask = np.ones_like(words, bool)
        idx, gp, factor = joint_gains(words, mask)
        np.testing.assert_array_equal(idx, np.broadcast_to(ranks[None,:,None], (2,64,4)))
        np.testing.assert_allclose(gp[0,[0,63],0], [.1023,1.1911])
        np.testing.assert_allclose(factor[1,[0,63],1], [.1385,.6722])
        mask[..., 1::3] = False
        idx, gp, factor = joint_gains(words, mask)
        projected = np.array([[True,False,False,False], [True,True,False,False]])
        valid = np.broadcast_to(projected[:,None,:], idx.shape)
        np.testing.assert_array_equal(idx >= 0, valid)
        np.testing.assert_array_equal(np.isfinite(gp), valid)
        np.testing.assert_array_equal(np.isfinite(factor), valid)
        for original, poisoned in zip((idx,gp,factor), joint_gains(np.where(mask,words,0xff),mask)):
            np.testing.assert_array_equal(original, poisoned)
        mask[...,0] = False
        self.assertTrue((joint_gains(words,mask)[0] == -1).all())

    def test_inputs_and_outside_scope(self):
        word = np.zeros(33, dtype=np.uint8)
        word[0] = 0x54
        idx, gp, factor = joint_gains(word, np.ones(33,bool))
        self.assertEqual(idx.shape, (4,))
        self.assertTrue((idx==-1).all())
        self.assertTrue(np.isnan(gp).all() and np.isnan(factor).all())
        with self.assertRaises(ValueError):
            joint_gains(word[:32], np.ones(32,bool))


PROBE = r"""
#include "prot.h"
static int slot = -1;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State *s, FILE *f, short rewind) {
    short ok = __real_read_indices(s,f,rewind);
    if (ok && !rewind) ++slot;
    return ok;
}
void __real_gain_dec_mless(Decoder_State*,long,short,short,short,short,const float*,float,float*,float*,float*,float*);
void __wrap_gain_dec_mless(Decoder_State*s,long rate,short len,short ct,short sub,short tc,
                           const float *code,float energy,float *gp,float *gc,float *gi,float *norm) {
    int pos = s->next_bit_pos;
    __real_gain_dec_mless(s,rate,len,ct,sub,tc,code,energy,gp,gc,gi,norm);
    if (rate==ACELP_11k60 && (ct==GENERIC || ct==VOICED) && s->next_bit_pos-pos==6)
        fprintf(stderr, "GAIN %d %d %d %d %.9g %.9g\n", slot, sub/64, pos, get_indice(s,pos,6),
                *gp, *norm/pow(10.0, energy/20.0));
}
"""


@unittest.skipUnless(os.environ.get('EVS_DIRECT_STOCK') == '1', 'opt-in stock EVS replay')
class StockGains(unittest.TestCase):
    def test_against_decoder(self):
        from scipy import signal
        root = Path(__file__).resolve().parents[1]
        src = root/'work/ref/evs/src/c-code'
        evs = root/'work/evs_gcc_independent'
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            c = d/'probe.c'
            c.write_text('#include <math.h>\n' + PROBE)
            files = [p for lib in ('lib_com','lib_dec') for p in sorted((src/lib).glob('*.c'))]
            includes = ['-I'+str(src/lib) for lib in ('lib_com','lib_dec','lib_enc')]
            subprocess.run(['gcc','-O0','-std=gnu99','-fno-strict-aliasing',*includes,*files,c,
                            '-Wl,--wrap=read_indices,--wrap=gain_dec_mless',
                            '-lm','-o',d/'probe'], check=True)
            rng = np.random.default_rng(12345)
            t = np.arange(16000)/32000
            pieces = []
            for i in range(18):
                f = 90+(i%7)*21
                x = signal.sawtooth(2*np.pi*f*t + 2*np.sin(4*np.pi*t), width=.1)
                x *= np.maximum(0,np.sin(2*np.pi*2.3*t-.6))**.5+.08
                x = signal.sosfilt(signal.butter(3,200+i%8*600,fs=32000,output='sos'),x)
                x += rng.normal(0,[.001,.01,.02,.08,.2,.4][i%6],len(t))
                pieces.append(x * (.75*np.hanning(len(t))**.1))
            pcm = np.concatenate(pieces)
            np.rint(26000*pcm / np.abs(pcm).max()).astype('<i2').tofile(d/'in.pcm')
            subprocess.run([evs/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB','13200',
                            '32',d/'in.pcm',d/'in.192'],check=True,capture_output=True)
            flags = ['-q','-no_delay_cmp','32',d/'in.192']
            trace = subprocess.run([d/'probe',*flags,d/'test.pcm'],check=True,capture_output=True,text=True)
            subprocess.run([evs/'EVS_dec',*flags,d/'stock.pcm'],check=True,capture_output=True)
            self.assertEqual((d/'test.pcm').read_bytes(), (d/'stock.pcm').read_bytes())
            bits = np.fromfile(d/'in.192','<u2').reshape(-1,266)[:,2:]
            words = np.packbits(bits==0x81, axis=1)
            modes = words[:,0] & 0xfc
            self.assertTrue((modes==0x50).any() and (modes==0x58).any())
            for full in (False, True):
                mask = np.ones_like(words,bool)
                if not full:
                    mask[:,1::3] = False
                index, gp, factor = joint_gains(np.where(mask,words,0),mask)
                seen = np.zeros_like(index,dtype=bool)
                for line in trace.stderr.splitlines():
                    row = line.split()
                    if row[:1] != ['GAIN']:
                        continue
                    slot, sub = map(int,row[1:3])
                    if index[slot,sub] >= 0:
                        self.assertFalse(seen[slot,sub])
                        seen[slot,sub] = True
                        self.assertEqual(index[slot,sub],int(row[4]))
                        self.assertEqual(gp[slot,sub],np.float32(row[5]))
                        # Reverse the decoder's normalization; its floating log/pow
                        # and division round off slightly even for an exact factor.
                        self.assertTrue(np.isclose(factor[slot,sub],float(row[6]),rtol=3e-6,atol=0))
                np.testing.assert_array_equal(seen,index>=0)


if __name__ == '__main__':
    unittest.main()
