"""Check received SWB/TBE quantizers. Set EVS_DIRECT_STOCK=1 for a reference replay."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from evs_direct_tbe import superhighband_first_lsf, superhighband_gains, superhighband_spectral_tail, superhighband_tenth_lsf


class DirectTbe(unittest.TestCase):
    def test_indices_and_masks(self):
        codes = np.arange(32, dtype=np.uint8)
        words = np.zeros((32, 33), np.uint8)
        words[:,0] = 0x5b
        words[:,29] = (codes << 2) | (codes >> 3)
        words[:,30] = ((codes & 7) << 5) | ((codes & 15) << 1)
        mask = np.zeros_like(words, bool)
        mask[:,[0,29,30]] = True
        shape, frame, subgains, gain = superhighband_gains(words,mask)
        np.testing.assert_array_equal(shape,codes)
        np.testing.assert_array_equal(frame,codes)
        self.assertTrue((subgains>0).all())
        self.assertTrue((np.diff(gain)>0).all())
        np.testing.assert_allclose(gain[[0,31]],[.1,10**3.65],rtol=2e-6)
        lsf_code, lsf = superhighband_first_lsf(words,mask)
        np.testing.assert_array_equal(lsf_code,codes & 15)
        self.assertTrue((np.diff(lsf[:16])>0).all())
        for missing in (0,29,30):
            damaged = mask.copy()
            damaged[:,missing] = False
            shape, frame, _, _ = superhighband_gains(words,damaged)
            li, _ = superhighband_first_lsf(words,damaged)
            self.assertTrue((frame==-1).all())
            self.assertTrue(((shape==-1)==(missing in (0,29))).all())
            self.assertTrue(((li==-1)==(missing in (0,30))).all())

    def test_spectral_tail_depends_only_on_mode_and_final_octet(self):
        words = np.tile(np.arange(33, dtype=np.uint8), (256,1))
        words[:,0] = 0x98
        words[:,32] = np.arange(256)
        mask = np.zeros_like(words, bool)
        mask[:,[0,32]] = True
        low, fifth, spacing, mirror, offset, grid = superhighband_spectral_tail(words,mask)
        combined = (low.astype(np.uint8)<<7) | (fifth<<4) | (mirror<<2) | grid
        np.testing.assert_array_equal(combined.astype(np.uint8),words[:,32])
        self.assertTrue(np.isfinite(spacing).all() and np.isfinite(offset).all())
        for column in (0,32):
            damaged = mask.copy()
            damaged[:,column] = False
            low, fifth, spacing, mirror, offset, grid = superhighband_spectral_tail(words,damaged)
            self.assertTrue(all(np.all(x == -1) for x in (low,fifth,mirror,grid)))
            self.assertTrue(np.isnan(spacing).all() and np.isnan(offset).all())

    def test_tenth_lsf_requires_only_the_direct_second_index_prefix(self):
        words = np.zeros((256,33),np.uint8)
        words[:,0] = 0x52
        words[:,30] = np.arange(256)
        mask = np.zeros_like(words,bool)
        mask[:,[0,30]] = True
        out = superhighband_tenth_lsf(words,mask)
        np.testing.assert_array_equal(np.isfinite(out),words[:,30] % 2 == 1)
        self.assertEqual(out[1].view(np.uint32),0x3ef3f55c)
        self.assertEqual(out[31].view(np.uint32),0x3eccb94e)
        for col in (0,30):
            damaged = mask.copy()
            damaged[:,col] = False
            self.assertTrue(np.isnan(superhighband_tenth_lsf(words,damaged)).all())

    def test_abstains_outside_verified_layouts(self):
        words = np.zeros((256,33), np.uint8)
        words[:,0] = np.arange(256)
        mask = np.ones_like(words, bool)
        shape, _, _, _ = superhighband_gains(words,mask)
        expected = np.isin(words[:,0] & 0xfc, [0x50,0x58,0x98])
        np.testing.assert_array_equal(shape>=0,expected)
        np.testing.assert_array_equal(superhighband_spectral_tail(words,mask)[0]>=0,expected)


@unittest.skipUnless(os.environ.get('EVS_DIRECT_STOCK') == '1','opt-in stock EVS replay')
class StockTbe(unittest.TestCase):
    def test_reference_dequantizer(self):
        from scipy import signal
        root = Path(__file__).resolve().parents[1]
        src = root / 'work/ref/evs/src/c-code'
        evs = root / 'work/evs_gcc_independent'
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            # The reference dequantizer has internal linkage. Add read-only
            # tracing in a temporary source copy and compare its PCM to stock.
            original = src/'lib_dec/swb_tbe_dec.c'
            source = original.read_text(encoding='latin1')
            read = 'idxSubGain = (short)get_next_indice( st, NUM_BITS_SHB_SUBGAINS );'
            match = read + '\n            idxFrameGain = (short)get_next_indice( st, NUM_BITS_SHB_FRAMEGAIN );'
            end = '*Q_framegrain = (float) pow(10.0, *Q_framegrain);'
            self.assertEqual(source.count(match),1)
            self.assertEqual(source.count(end),1)
            source = source.replace(match, 'int p = st->next_bit_pos;\n' + match + '''
                extern int observer_slot;
                fprintf(stderr,"TP %d %d %d %d\\n",observer_slot,p,idxSubGain,idxFrameGain);
            ''')
            source = source.replace(end, end + '''
                extern int observer_slot;
                fprintf(stderr,"TV %d %d %d %.9g %.9g %.9g %.9g %.9g %.9g %.9g\\n",observer_slot,
                        st->next_bit_pos,lsf_idx[0],lsf_q[0],*Q_framegrain,
                        Q_subgain[0],Q_subgain[4],Q_subgain[8],Q_subgain[12],Q_lsf[9]);
            ''')
            mapping = 'Dequant_mirror_point(lsf_q, m_idx, &m);'
            self.assertEqual(source.count(mapping),1)
            source = source.replace(mapping, mapping + '''
                extern int observer_slot;
                fprintf(stderr,"TS %d %d %d %.9g %d %.9g %d\\n",observer_slot,
                        lsf_idx[3] & 1, lsf_idx[4], lsf_q_cb[4][lsf_idx[4]],
                        m_idx,mirror_point_q_cb[m_idx],grid_idx);
            ''')
            patched = d/original.name
            patched.write_text(source, encoding='latin1')
            shim = d/'observer.c'
            shim.write_text('''#include "prot.h"
int observer_slot=-1;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State*s,FILE*f,short rw) {
    short ok=__real_read_indices(s,f,rw);
    if (ok && !rw) ++observer_slot;
    return ok;
}
''')
            files = [p for lib in ('lib_com','lib_dec') for p in sorted((src/lib).glob('*.c')) if p!=original]
            includes = ['-I'+str(src/lib) for lib in ('lib_com','lib_dec','lib_enc')]
            subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',*includes,*files,
                            patched,shim,'-Wl,--wrap=read_indices','-lm','-o',d/'probe'],check=True)
            rng = np.random.default_rng(367)
            t = np.arange(32000)/32000
            segments = []
            for i in range(21):
                f = 60+27*(i%11)
                env = np.maximum(0,np.sin(2*np.pi*2.3*t-.6))**.5
                v = signal.sawtooth(2*np.pi*f*t+2*np.sin(4*np.pi*t),width=.1)*env
                voice = signal.sosfilt(signal.butter(3,800+i%6*600,fs=32000,output='sos'),v)
                noise = rng.normal(0,1,len(t))
                if i%7 == 1:
                    x = noise*.001
                elif i%7 == 2:
                    x = np.zeros_like(t)
                elif i%7 == 3:
                    x = noise*np.abs(np.sin(2*np.pi*.4*t))**8*.03
                elif i%7 == 4:
                    x = (voice+.04*noise)*(1-t)**5
                elif i%7 == 5:
                    x = rng.uniform(-.001,.001,len(t))
                else:
                    x = voice+[.003,.02,.1,.22][i%4]*noise
                segments.append(x)
            pcm = np.concatenate(segments)
            np.rint(28700*pcm/np.abs(pcm).max()).astype('<i2').tofile(d/'in.pcm')
            subprocess.run([evs/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB','13200','32',
                            d/'in.pcm',d/'in.192'],check=True,capture_output=True)
            args = ['-q','-no_delay_cmp','32',d/'in.192']
            trace = subprocess.run([d/'probe',*args,d/'observed.pcm'],check=True,capture_output=True,text=True)
            subprocess.run([evs/'EVS_dec',*args,d/'stock.pcm'],check=True,capture_output=True)
            self.assertEqual((d/'observed.pcm').read_bytes(),(d/'stock.pcm').read_bytes())
            bits = np.fromfile(d/'in.192','<u2').reshape(-1,266)[:,2:]
            words = np.packbits(bits==0x81,axis=1)
            mask = np.ones_like(words,bool)
            mask[:,1::3] = False
            direct = np.where(mask,words,0)
            shape, fr, sub, gain = superhighband_gains(direct,mask)
            li, lsf = superhighband_first_lsf(direct,mask)
            tenth = superhighband_tenth_lsf(direct,mask)
            tail = superhighband_spectral_tail(direct,mask)
            seen = {'TP': [], 'TV': [], 'TS': []}
            transition_starts = set()
            for line in trace.stderr.splitlines():
                z = line.split()
                if not z or z[0] not in seen:
                    continue
                slot = int(z[1])
                if (words[slot,0] & 0xfc) == 0x60 and z[0]=='TP':
                    transition_starts.add(int(z[2]))
                if shape[slot] < 0:
                    continue
                seen[z[0]].append(slot)
                if z[0] == 'TP':
                    self.assertEqual(tuple(map(int,z[2:])),(233,shape[slot],fr[slot]))
                elif z[0] == 'TS':
                    np.testing.assert_array_equal(np.array(z[2:],np.float32),[a[slot] for a in tail])
                else:
                    self.assertEqual(tuple(map(int,z[2:4])),(264,li[slot]))
                    np.testing.assert_array_equal(np.array(z[4:-1],np.float32),[lsf[slot],gain[slot],*sub[slot]])
                    if np.isfinite(tenth[slot]):
                        self.assertEqual(np.float32(z[-1]),tenth[slot])
            for slots in seen.values():
                np.testing.assert_array_equal(slots,np.flatnonzero(shape>=0))
            self.assertEqual(set(words[shape>=0,0] & 0xfc),{0x50,0x58,0x98})
            self.assertGreater(len(transition_starts),1)


if __name__ == '__main__':
    unittest.main()
