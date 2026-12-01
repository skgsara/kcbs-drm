"""Check direct EVS fields, optionally against a fresh build of the stock reference.

Run the source-level replay with EVS_DIRECT_STOCK=1 python scripts/test_evs_direct_acoustics.py.
The replay uses only a locally generated signal and the installed EVS reference sources.
"""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

import numpy as np

from evs_direct_acoustics import generic_midframe_pitch, scaled_innovation_energy


ROOT = Path(__file__).resolve().parents[1]


class DirectAcoustics(unittest.TestCase):
    def test_bit_positions_and_required_octets(self):
        bits = np.zeros((3,264), dtype=np.uint8)
        for i, (offset, s) in enumerate([(50, '1101'), (47, '11001'), (47, '10101')]):
            bits[i, offset:offset+len(s)] = list(map(int,s))
        words = np.packbits(bits, axis=1)
        words[:,0] = [0x50,0x5b,0x68]
        mask = np.zeros_like(words, bool)
        mask[:,[0,6]] = True
        mask[1,5] = True
        idx, db = scaled_innovation_energy(words,mask)
        np.testing.assert_array_equal(idx, [13,25,-1])
        np.testing.assert_allclose(db, [52.9669,46.7826,np.nan])
        for octet in (0, 5, 6):
            missing = mask.copy()
            missing[1,octet] = False
            self.assertEqual(scaled_innovation_energy(words,missing)[0][1], -1)

    def test_all_pitch_indices(self):
        codes = np.arange(512)
        words = np.zeros((512,33), np.uint8)
        words[:,0] = 0x53
        words[:,17] = codes >> 5
        words[:,18] = (codes & 31) << 3
        mask = np.zeros_like(words, bool)
        mask[:,[0,17,18]] = True
        idx, lag, hz = generic_midframe_pitch(words, mask)
        np.testing.assert_array_equal(idx, codes)
        def stock_range(low, half, whole):
            n = (half-low)*4
            m = n+(whole-half)*2
            return np.where(codes<n, low+codes/4,
                            np.where(codes<m, half+(codes-n)/2, whole+(codes-m)))
        restrained, extended = stock_range(34,128,160), stock_range(20,116,128)
        expect = np.where(restrained==extended, restrained, np.nan)
        np.testing.assert_array_equal(lag, expect)
        np.testing.assert_allclose(hz, 12800/expect)
        for octet in (0, 17, 18):
            missing = mask.copy()
            missing[:,octet] = False
            self.assertTrue((generic_midframe_pitch(words, missing)[0] == -1).all())
        words[:,0] = 0x58
        self.assertTrue((generic_midframe_pitch(words, mask)[0] == -1).all())

    def test_direct_first_pitch_prefix(self):
        # Use complete, generated codec parameters to check the bound. The
        # reader receives only the mode, two prefix bits and midframe index.
        first, delta = np.indices((1024, 64))
        t0 = 20 + first / 4
        t0 = np.where(t0 > 231.5, 64, t0)  # stock pit_Q_dec error handling
        window_floor = np.clip(np.floor(t0 + .5) - 8, 18, 216)
        restrained = window_floor + delta // 4 > 49
        nonzero_prefix = (first >> 8) != 0
        self.assertTrue(restrained[nonzero_prefix].all())
        # For each relative index, both branches occur within prefix zero.
        self.assertTrue(restrained[:256].any(axis=0).all())
        self.assertFalse(restrained[:256].all(axis=0).any())

        words = np.zeros((*first.shape, 33), np.uint8)
        words[..., 0] = 0x50
        words[..., 6] = first >> 8
        mask = np.zeros_like(words, bool)
        mask[..., [0, 6, 17, 18]] = True
        for code in (0, 375, 376, 383, 384, 407, 408, 439, 440, 511):
            words[..., 17] = code >> 5
            words[..., 18] = (code & 31) << 3
            index, lag, hz = generic_midframe_pitch(words, mask)
            self.assertTrue((index == code).all())
            # Stock abs_pit_dec() in the two quantization resolutions.
            low_range = (34 + code/4 if code < 376 else
                         128 + (code-376)/2 if code < 440 else code-280)
            high_range = (20 + code/4 if code < 384 else
                          116 + (code-384)/2 if code < 408 else code-280)
            truth = np.where(restrained, low_range, high_range)
            expected = np.where(nonzero_prefix | (code >= 440), truth, np.nan)
            np.testing.assert_array_equal(lag, expected)
            np.testing.assert_allclose(hz, 12800/expected)

    def test_rejects_wrong_masks(self):
        for reader in (scaled_innovation_energy,generic_midframe_pitch):
            with self.assertRaises(ValueError):
                reader(np.zeros(33,'u1'), np.ones(33,'u1'))
            with self.assertRaises(ValueError):
                reader(np.zeros(32,'u1'), np.ones(32,bool))


# Link-time observers record the actual stock decoder's decisions. They call
# the original implementations and leave decoder state and output untouched.
PROBE = r"""
#include "prot.h"
static int slot = -1;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State *st,FILE *f,short rw) {
    short ok=__real_read_indices(st,f,rw);
    if(ok && !rw) ++slot;
    return ok;
}
void __real_Es_pred_dec(float*,int,short,short);
void __wrap_Es_pred_dec(float *e,int idx,short n,short noltp) {
    __real_Es_pred_dec(e,idx,n,noltp);
    fprintf(stderr,"ES %d %d %.9g\n",slot,idx,*e);
}
float __real_pit_decode(Decoder_State*,long,short,short,short,short,short*,short*,short*,short*,short*,short);
float __wrap_pit_decode(Decoder_State *s,long br,short io,short len,short sub,short ct,
                       short *limit,short *t,short *frac,short *lo,short *hi,short size) {
    int start=s->next_bit_pos;
    float lag=__real_pit_decode(s,br,io,len,sub,ct,limit,t,frac,lo,hi,size);
    if(sub==128 && ct==GENERIC && s->next_bit_pos-start==9)
        fprintf(stderr,"PIT %d %d %d %.9g\n",slot,start,get_indice(s,start,9),lag);
    return lag;
}
"""


@unittest.skipUnless(os.environ.get('EVS_DIRECT_STOCK')=='1','opt-in stock EVS replay')
class StockEnergyAndPitch(unittest.TestCase):
    def test_authored_audio(self):
        from scipy import signal
        src = ROOT/'work/ref/evs/src/c-code'
        binary = ROOT/'work/evs_gcc_independent'
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            probe = d/'probe.c'
            probe.write_text(PROBE)
            files = [path for lib in ('lib_com','lib_dec') for path in sorted((src/lib).glob('*.c'))]
            hooks = '-Wl,--wrap=read_indices,--wrap=Es_pred_dec,--wrap=pit_decode'
            subprocess.run(['gcc','-O0','-std=gnu99','-fno-strict-aliasing',
                            *['-I'+str(src/p) for p in ('lib_com','lib_dec','lib_enc')],
                            *files,probe,hooks,'-lm','-o',d/'observe'],check=True)
            t = np.arange(16000)/32000
            rng = np.random.default_rng(12345)
            pieces = []
            for i in range(72):
                hz = 90+(i%7)*21
                voice = signal.sawtooth(2*np.pi*hz*t+2*np.sin(4*np.pi*t),width=0.1)
                voice *= np.maximum(0,np.sin(2*np.pi*2.3*t-.6))**.5 + .08
                voice = signal.sosfilt(signal.butter(3,200+i%8*600,fs=32000,output='sos'),voice)
                noise = rng.normal(0,[.001,.01,.02,.08,.2,.4][i%6],len(t))
                pieces.append((voice+noise)*(.75*np.hanning(len(t))**.1))
            pcm = np.concatenate(pieces)
            np.rint(26000*pcm/np.abs(pcm).max()).astype('<i2').tofile(d/'in.pcm')
            subprocess.run([binary/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB',
                            '13200','32',d/'in.pcm',d/'in.192'],check=True,capture_output=True)
            flags = ['-q','-no_delay_cmp','32',d/'in.192']
            trace = subprocess.run([d/'observe',*flags,d/'test.pcm'],check=True,capture_output=True,text=True)
            subprocess.run([binary/'EVS_dec',*flags,d/'stock.pcm'],check=True,capture_output=True)
            self.assertEqual((d/'test.pcm').read_bytes(), (d/'stock.pcm').read_bytes())

            words = np.packbits(np.fromfile(d/'in.192','<u2').reshape(-1,266)[:,2:]==0x81, axis=1)
            mask = np.ones_like(words,bool)
            mask[:,1::3] = False
            direct = np.where(mask, words, 0)
            idx, db = scaled_innovation_energy(direct, mask)
            pitch, lag, _ = generic_midframe_pitch(direct, mask)
            checked_energy, checked_pitch = [], []
            for line in trace.stderr.splitlines():
                z = line.split()
                if z[:1] == ['ES']:
                    slot = int(z[1])
                    if idx[slot] >= 0:
                        self.assertEqual(idx[slot],int(z[2]))
                        self.assertEqual(db[slot],np.float32(z[3]))
                        checked_energy.append(slot)
                elif z[:1] == ['PIT']:
                    slot = int(z[1])
                    if pitch[slot] >= 0:
                        self.assertEqual(int(z[2]),140)
                        self.assertEqual(pitch[slot],int(z[3]))
                        if np.isfinite(lag[slot]):
                            self.assertEqual(lag[slot],float(z[4]))
                        checked_pitch.append(slot)
            np.testing.assert_array_equal(checked_energy, np.flatnonzero(idx>=0))
            np.testing.assert_array_equal(checked_pitch, np.flatnonzero(pitch>=0))
            self.assertTrue(np.isfinite(db[words[:,0]>>3 == 10]).any())
            self.assertTrue(np.isfinite(db[words[:,0]>>3 == 11]).any())
            self.assertTrue(np.isfinite(lag).any())
            self.assertTrue((np.isfinite(lag) & (pitch < 440)).any())
            self.assertTrue((np.isnan(lag) & (pitch >= 0)).any())


if __name__ == '__main__':
    unittest.main()
