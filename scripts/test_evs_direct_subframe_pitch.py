"""Check received pitch indices and lag intervals. EVS_DIRECT_STOCK=1 adds a full decoder replay."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from evs_direct_acoustics import generic_midframe_pitch
from evs_direct_subframe_pitch import subframe_pitch


class Pitch(unittest.TestCase):
    def test_direct_fields_and_unknown_placeholders(self):
        bits = np.zeros((2,264), np.uint8)
        for slot, fields in enumerate([[(54,10,285),(99,6,14),(140,9,137),(184,6,23)],
                                       [(52,10,415),(97,5,17),(145,5,7),(185,5,2)]]):
            for start, width, value in fields:
                bits[slot, start:start+width] = [int(b) for b in f'{value:0{width}b}']
        words = np.packbits(bits, axis=1)
        words[:,0] = (0x53,0x5a)
        mask = np.ones_like(words, bool)
        mask[:,1::3] = False
        idx, lag, hz = subframe_pitch(words,mask)
        np.testing.assert_array_equal(idx, [[-1,-1,137,23],[-1,17,7,2]])
        np.testing.assert_array_equal(lag, [[np.nan,np.nan,68.25,65.75],[np.nan]*4])
        np.testing.assert_allclose(hz, 12800/lag)
        for a,b in zip((idx,lag,hz),subframe_pitch(np.where(mask,words,0xff),mask)):
            np.testing.assert_array_equal(a,b)

    def test_unresolved_reference_and_boundary(self):
        # With no prefix and index 439, either 159 or 159.5 is possible.
        w = np.zeros((2,33), np.uint8)
        w[:,0] = 0x50
        codes = np.array([439,440])
        w[:,17] = codes >> 5
        w[:,18] = (codes & 31) << 3
        m = np.zeros_like(w, bool)
        m[:,[0,17,18,23]] = True
        idx, lag, _ = subframe_pitch(w,m)
        np.testing.assert_array_equal(idx[:,2:], [[439,0],[440,0]])
        np.testing.assert_array_equal(lag[:,2:], [[np.nan,np.nan],[160,152]])
        self.assertTrue(np.isnan(subframe_pitch(w[:1], np.zeros_like(m[:1]))[1]).all())

    def test_relative_clamp_can_determine_a_lag(self):
        # In VOICED words, direct delta zero advances the lower edge toward
        # 17 for each successive subframe. Include an authored case where
        # the preceding absolute index is available but the first relative
        # index is not. The next index alone must not supply an exact pitch.
        w = np.zeros(33, np.uint8)
        w[0] = 0x58
        m = np.ones(33, bool)
        full = subframe_pitch(w,m)
        np.testing.assert_array_equal(full[1],[17,17,17,17])
        m[12] = False
        idx, lag, _ = subframe_pitch(w,m)
        self.assertEqual(idx[1],-1)
        self.assertTrue(np.isnan(lag[1:3]).all())
        # By the next 5 ms subframe the two interval endpoints have both
        # reached the lower clamp.
        self.assertEqual(lag[3],17)

    def test_both_modes_against_stock_formulas(self):
        rng = np.random.default_rng(20261201)
        w = rng.integers(0,256,(1000,33), dtype=np.uint8)
        m = np.ones_like(w, bool)
        m[:,1::3] = False
        w[:,0] = 0x50
        idx,lag,_ = subframe_pitch(w,m)
        prev_index, prev_lag, _ = generic_midframe_pitch(w,m)
        np.testing.assert_array_equal(idx[:,2], prev_index)
        np.testing.assert_array_equal(lag[:,2], prev_lag)
        # All legal relative pitch fields are 1/4-sample offsets in these
        # modes. The two generic range clamps coincide above lag 160.
        exact = np.isfinite(lag[:,2])
        expected = np.clip(np.floor(lag[exact,2]+0.5)-8,34,216) + idx[exact,3]/4
        np.testing.assert_array_equal(lag[exact,3],expected)
        w[:,0] = 0x70
        self.assertFalse((subframe_pitch(w,m)[0]>=0).any())


PROBE = r"""
#include "prot.h"
static int slot = -1;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State *s, FILE *f, short rewind) {
    short ok = __real_read_indices(s, f, rewind);
    if (ok && !rewind) ++slot;
    return ok;
}
float __real_pit_decode(Decoder_State*,long,short,short,short,short,short*,short*,short*,short*,short*,short);
float __wrap_pit_decode(Decoder_State *s,long rate,short io,short len,short sub,short ct,
                        short *limit,short *t,short *frac,short *lo,short *hi,short size) {
    int start = s->next_bit_pos;
    float lag = __real_pit_decode(s,rate,io,len,sub,ct,limit,t,frac,lo,hi,size);
    if (rate == ACELP_11k60 && (ct == GENERIC || ct == VOICED)) {
        int n = s->next_bit_pos - start;
        fprintf(stderr,"PIT %d %d %d %d %u %.9g\n",
                slot,sub/64,start,n,get_indice(s,start,n),lag);
    }
    return lag;
}
"""


@unittest.skipUnless(os.environ.get('EVS_DIRECT_STOCK')=='1', 'opt-in stock EVS replay')
class StockPitch(unittest.TestCase):
    def test_reference_decoder(self):
        from scipy import signal
        root = Path(__file__).resolve().parents[1]
        src = root/'work/ref/evs/src/c-code'
        evs = root/'work/evs_gcc_independent'
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'probe.c').write_text(PROBE)
            files = [p for lib in ('lib_com','lib_dec') for p in sorted((src/lib).glob('*.c'))]
            subprocess.run(['gcc','-O0','-std=gnu99','-fno-strict-aliasing',
                            *['-I'+str(src/p) for p in ('lib_com','lib_dec','lib_enc')],*files,
                            d/'probe.c','-Wl,--wrap=read_indices,--wrap=pit_decode',
                            '-lm','-o',d/'observe'], check=True)
            t = np.arange(16000)/32000
            noise = np.random.default_rng(8041)
            segments = []
            for i in range(24):
                f = 100+(i%8)*19
                x = signal.sawtooth(2*np.pi*f*t, width=.1)*np.hanning(len(t))**.25
                x += noise.normal(0,(.003,.02,.1,.22)[i%4],len(t))
                segments.append(x)
            pcm = np.concatenate(segments)
            np.rint(26000*pcm/np.abs(pcm).max()).astype('<i2').tofile(d/'in.pcm')
            subprocess.run([evs/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB','13200','32',
                            d/'in.pcm',d/'in.192'],check=True,capture_output=True)
            args = ['-q','-no_delay_cmp','32',d/'in.192']
            trace = subprocess.run([d/'observe',*args,d/'test.pcm'],check=True,capture_output=True,text=True)
            subprocess.run([evs/'EVS_dec',*args,d/'stock.pcm'],check=True,capture_output=True)
            self.assertEqual((d/'test.pcm').read_bytes(), (d/'stock.pcm').read_bytes())
            bits = np.fromfile(d/'in.192','<u2').reshape(-1,266)[:,2:]
            words = np.packbits(bits==0x81,axis=1)
            eligible = np.isin(words[:,0] & 0xfc,(0x50,0x58))
            self.assertTrue(((words[:,0]&0xfc)==0x50).any() and ((words[:,0]&0xfc)==0x58).any())
            ranges = {0x50:((54,10),(99,6),(140,9),(184,6)), 0x58:((52,10),(97,5),(145,5),(185,5))}
            for full in (False,True):
                m = np.ones_like(words,bool)
                if not full:
                    m[:,1::3] = False
                index, lag, _ = subframe_pitch(np.where(m,words,0),m)
                seen = np.zeros_like(index,bool)
                for line in trace.stderr.splitlines():
                    row = line.split()
                    if row[:1] != ['PIT']:
                        continue
                    slot,sub,start,n,code = map(int,row[1:6])
                    if eligible[slot]:
                        self.assertEqual((start,n),ranges[words[slot,0]&0xfc][sub])
                        self.assertFalse(seen[slot,sub])
                        seen[slot,sub] = True
                        if index[slot,sub]>=0:
                            self.assertEqual(index[slot,sub],code)
                        if np.isfinite(lag[slot,sub]):
                            self.assertEqual(lag[slot,sub],float(row[6]))
                self.assertTrue(seen[eligible].all())
                if full:
                    self.assertTrue(np.isfinite(lag[eligible]).all())


if __name__ == '__main__':
    unittest.main()
