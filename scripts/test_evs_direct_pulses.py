"""Verify exact fixed-codebook tracks; set EVS_DIRECT_STOCK=1 for codec replay."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from evs_direct_pulses import fixed_codebook_pulses


ROOT = Path(__file__).resolve().parents[1]


class DirectPulses(unittest.TestCase):
    def test_missing_and_observed_tracks(self):
        words = np.zeros((3, 33), np.uint8)
        words[:, 0] = [0x50, 0x5b, 0x60]
        mask = np.ones_like(words, bool)
        mask[:, 1::3] = False
        pulses, known = fixed_codebook_pulses(words, mask)
        expected = [
            [(1, 2), (2, 3), (0, 3), (0,)],
            [(2, 3), (2,), (0, 3), (0,)],
            [(), (), (), ()],
        ]
        for slot, subs in enumerate(expected):
            for sub, tracks in enumerate(subs):
                self.assertEqual(tuple(np.flatnonzero(known[slot, sub])), tracks)
                for t in tracks:
                    # All-zero one-pulse index puts +1 at the first position.
                    # The two-pulse index puts +2 there.
                    self.assertIn(pulses[slot, sub, t], (1, 2))
                    self.assertTrue((pulses[slot, sub, t+4::4] == 0).all())
        # An octet covering both generic subframe-1 tracks becomes unavailable.
        mask[0, 14] = False
        _, fewer = fixed_codebook_pulses(words, mask)
        self.assertFalse(fewer[0, 1].any())
        # Unknown placeholders must not affect any value or its evidence mask.
        missing_values = np.where(mask, words, 0xff).astype(np.uint8)
        other, other_known = fixed_codebook_pulses(missing_values, mask)
        original, original_known = fixed_codebook_pulses(words, mask)
        np.testing.assert_array_equal(other, original)
        np.testing.assert_array_equal(other_known, original_known)

    def test_single_pulses_and_no_mode(self):
        # Exercise all one-pulse signed ranks of GEN subframe-1 track 2,
        # carried at word bits [112,117).
        words = np.zeros((32, 33), np.uint8)
        words[:, 0] = 0x50
        words[:, 14] = np.arange(32, dtype=np.uint8) << 3
        mask = np.zeros_like(words, bool)
        mask[:, [0, 14]] = True
        pulses, known = fixed_codebook_pulses(words, mask)
        self.assertTrue(known[:, 1, 2].all())
        for rank in range(32):
            expected = np.zeros(16, np.int8)
            expected[rank // 2] = -1 if rank % 2 else 1
            np.testing.assert_array_equal(pulses[rank, 1, 2::4], expected)
        mask[:, 0] = False
        self.assertFalse(fixed_codebook_pulses(words, mask)[1].any())

    def test_scalar_and_empty(self):
        for shape in ((33,), (0, 20, 33)):
            p, k = fixed_codebook_pulses(np.zeros(shape, np.uint8), np.ones(shape, bool))
            self.assertEqual(p.shape, shape[:-1] + (4, 64))
            self.assertEqual(k.shape, shape[:-1] + (4, 4))


PROBE = r"""
#include "prot.h"
static int slot = -1;
short __real_read_indices(Decoder_State*,FILE*,short);
short __wrap_read_indices(Decoder_State *s, FILE *fp, short rw) {
    short ok = __real_read_indices(s, fp, rw);
    if (ok && !rw) ++slot;
    return ok;
}
void __real_dec_acelp_4t64(Decoder_State*,short,float*,short);
void __wrap_dec_acelp_4t64(Decoder_State *s, short n, float *code, short io) {
    __real_dec_acelp_4t64(s, n, code, io);
    fprintf(stderr, "PULSES %d", slot);
    for (int k=0; k<64; ++k) fprintf(stderr, " %g", code[k]);
    fputc('\n', stderr);
}
"""


@unittest.skipUnless(os.environ.get('EVS_DIRECT_STOCK') == '1', 'opt-in stock EVS replay')
class StockPulses(unittest.TestCase):
    def test_against_pre_shaping_vectors(self):
        from scipy import signal
        src = ROOT / 'work/ref/evs/src/c-code'
        evs = ROOT / 'work/evs_gcc_independent'
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            probe = d / 'observer.c'
            probe.write_text(PROBE)
            includes = ['-I' + str(src / lib) for lib in ('lib_com', 'lib_dec', 'lib_enc')]
            files = [p for lib in ('lib_com', 'lib_dec') for p in sorted((src/lib).glob('*.c'))]
            subprocess.run(['gcc', '-O0', '-std=gnu99', '-fno-strict-aliasing', *includes, *files,
                            probe, '-Wl,--wrap=read_indices,--wrap=dec_acelp_4t64',
                            '-lm', '-o', d/'observe'], check=True)
            # An authored signal with moving harmonics, syllabic modulation and noise.
            rng = np.random.default_rng(12345)
            t = np.arange(16000) / 32000
            pieces = []
            for i in range(72):
                f = 90 + (i % 7) * 21
                voice = signal.sawtooth(2*np.pi*f*t + 2*np.sin(4*np.pi*t), width=.1)
                voice *= np.maximum(0, np.sin(2*np.pi*2.3*t - .6))**.5 + .08
                lowpass = signal.butter(3, 200 + i%8*600, fs=32000, output='sos')
                voice = signal.sosfilt(lowpass, voice)
                noise = rng.normal(0, [.001, .01, .02, .08, .2, .4][i % 6], len(t))
                pieces.append((voice + noise) * (.75*np.hanning(len(t))**.1))
            pcm = np.concatenate(pieces)
            np.rint(26000*pcm / np.abs(pcm).max()).astype('<i2').tofile(d/'in.pcm')
            subprocess.run([evs/'EVS_cod', '-q', '-no_delay_cmp', '-max_band', 'SWB', '13200',
                            '32', d/'in.pcm', d/'stream.192'], check=True, capture_output=True)
            args = ['-q', '-no_delay_cmp', '32', d/'stream.192']
            trace = subprocess.run([d/'observe', *args, d/'test.pcm'], check=True, capture_output=True, text=True)
            subprocess.run([evs/'EVS_dec', *args, d/'stock.pcm'], check=True, capture_output=True)
            self.assertEqual((d/'test.pcm').read_bytes(), (d/'stock.pcm').read_bytes())
            bits = np.fromfile(d/'stream.192', '<u2').reshape(-1, 266)[:, 2:]
            words = np.packbits(bits == 0x81, axis=1)
            modes = words[:, 0] & 0xfc
            self.assertTrue((modes == 0x50).any())
            self.assertTrue((modes == 0x58).any())
            eligible = (modes == 0x50) | (modes == 0x58)
            subframe_count = np.zeros(len(words), int)
            observed = np.zeros((len(words), 4, 64), np.int8)
            for line in trace.stderr.splitlines():
                row = line.split()
                if row[:1] == ['PULSES']:
                    slot = int(row[1])
                    if eligible[slot]:
                        observed[slot, subframe_count[slot]] = np.array(row[2:], dtype=np.int8)
                        subframe_count[slot] += 1
            self.assertTrue((subframe_count[eligible] == 4).all())
            for mask_hidden in (False, True):
                mask = np.ones_like(words, bool)
                if mask_hidden:
                    mask[:, 1::3] = False
                pulses, known = fixed_codebook_pulses(np.where(mask, words, 0), mask)
                self.assertFalse(known[~eligible].any())
                if not mask_hidden:
                    self.assertTrue(known[eligible].all())
                self.assertTrue(known[eligible].any(axis=-1).all())
                exact = np.tile(known, (1, 1, 16))
                np.testing.assert_array_equal(pulses[exact], observed[exact])


if __name__ == '__main__':
    unittest.main()
