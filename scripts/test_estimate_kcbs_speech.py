"""Counter placement, unknown-octet isolation and PCM delivery of IQ-only estimates."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import numpy as np

from estimate_kcbs_speech import DIRECT, MODEL_SHA, ROOT, load_waveform_profile, observed, render, write_run
from kcbs_glottal_waveform import HOP, SPAN, ordered_onsets


def fixture_prediction(words, model, *, return_bands=False):
    raw = np.tile(np.sin(.03 * np.arange(HOP)) * 4000, len(words))
    audit = {'gain': 2.25}
    if return_bands:
        return raw, audit, np.zeros((len(words), 32))
    return raw, audit


class EstimatedSpeech(unittest.TestCase):
    def test_missing_slots_stay_silent_and_counter_jump_starts_a_new_file(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            words = np.full((3, 20, 33), 7, dtype=np.uint8)
            mask = np.zeros_like(words, dtype=bool)
            mask[0, 18:] = DIRECT
            mask[1, 1:3] = DIRECT
            mask[2, :1] = DIRECT
            mask[1, 0] = DIRECT
            mask[1, 0, 2] = False
            path = root / 'p.npz'
            np.savez(path, ticks=np.array([10, 11, 4000]), direct_octets=words, direct_octet_mask=mask)
            def predict(rows, model):
                self.assertTrue((rows[:, ~DIRECT] == 0).all())
                self.assertTrue((rows[:, DIRECT] == 7).all())
                return np.full(len(rows) * 640, 16384.), {'gain': 2.}
            out = root / 'estimate'
            info = render(path, out, predict)
            self.assertEqual((info['received_slots'], info['silence_samples'], info['saturated_samples']), (5, 640, 3200))
            a, b = info['files']
            self.assertEqual((a['first_native_tick'], a['first_slot'], a['received_ranges']), (10, 18, [[0, 2], [3, 2]]))
            self.assertEqual((b['first_native_tick'], b['first_slot'], b['received_ranges']), (4000, 0, [[0, 1]]))
            with wave.open(str(out / a['file'])) as reader:
                samples = np.frombuffer(reader.readframes(3200), dtype='<i2')
                self.assertEqual(reader.getframerate(), 32000)
            np.testing.assert_array_equal(samples.reshape(5, 640)[:, 0], [32767, 32767, 0, 32767, 32767])

    def test_empty_projection_and_unexpected_direct_column(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            w = np.zeros((1, 20, 33), dtype=np.uint8)
            path = root / 'p.npz'
            np.savez(path, ticks=[2], direct_octets=w, direct_octet_mask=w.astype(bool))
            self.assertEqual(render(path, root / 'out', None)['files'], [])
            w[0, 0, 1] = 1
            np.savez(path, ticks=[2], direct_octets=w, direct_octet_mask=w.astype(bool))
            with self.assertRaises(ValueError):
                observed(path)

    def test_long_run_chunk_overlap_preserves_every_output_sample(self):
        class Counts:
            size = 0
            def writeframesraw(self, data):
                self.size += len(data)
        counter = Counts()
        sizes = []
        def predict(words, model):
            sizes.append(len(words))
            n = len(words) * 640
            return np.zeros(n, dtype=np.float32), {'gain': 1}
        write_run(counter, np.zeros((6101, 33), np.uint8), predict)
        self.assertEqual(sizes, [6050, 151])
        self.assertEqual(counter.size, 2 * 640 * 6101)

    def test_glottal_context_at_chunk_cuts_and_ends(self):
        words = np.zeros((6003, 33), dtype=np.uint8)
        rows = np.array([0, 5999, 6000, 6001, 6002])
        words[rows, 0] = [0x62, 0x63, 0x62, 0x63, 0x62]
        words[rows, 8] = [0, 31, 75, 125, 255]
        words[rows, 9] = [0, 200, 59, 64, 255]
        raw, audit, bands = fixture_prediction(words, None, return_bands=True)
        baseline = np.rint(raw * audit['gain']).astype('<i2')
        expected = baseline.copy()
        for row, onset in ordered_onsets(words, bands, baseline):
            begin = row * HOP
            expected[begin:begin + SPAN] = np.clip(onset, -32767, 32767)
            self.assertEqual(expected[begin], baseline[begin])
            self.assertEqual(expected[begin + SPAN - 1], baseline[begin + SPAN - 1])
            self.assertGreater(np.sum(expected[begin:begin + SPAN] != baseline[begin:begin + SPAN]), 100)
        class Stream(BytesIO):
            writeframesraw = BytesIO.write
        stream = Stream()
        counts = dict(glottal_onset_slots=0, glottal_saturated_samples=0)
        saturated = write_run(stream, words, fixture_prediction, counts)
        self.assertEqual(counts['glottal_onset_slots'], len(rows))
        self.assertEqual(saturated, counts['glottal_saturated_samples'])
        self.assertEqual(stream.getvalue(), expected.tobytes())

    def test_onsets_reset_filter_at_gaps_and_require_all_direct_octets(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            words = np.zeros((1, 20, 33), dtype=np.uint8)
            words[0, :, 0] = 0x62
            words[0, 4, 0] = 0x61
            mask = np.zeros_like(words, dtype=bool)
            mask[0, :5] = DIRECT
            mask[0, 1, 8] = mask[0, 3, 9] = False
            path = root / 'p.npz'
            np.savez(path, ticks=[15], direct_octets=words, direct_octet_mask=mask)
            info = render(path, root / 'out', fixture_prediction, glottal_onsets=True)
            self.assertEqual((info['glottal_onset_slots'], info['silence_samples']), (2, 2 * HOP))
            row = info['files'][0]
            self.assertEqual(row['glottal_onset_slots'], 2)
            with wave.open(str(root / 'out' / row['file'])) as f:
                pcm = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(-1, HOP)
            np.testing.assert_array_equal(pcm[0], pcm[2])
            self.assertFalse(pcm[[1, 3]].any())
            raw, audit = fixture_prediction(words[0, :1], None)
            expected = np.rint(raw * audit['gain']).astype('<i2')
            np.testing.assert_array_equal(pcm[4], expected)
            self.assertGreater(np.count_nonzero(pcm[0] != expected), 100)
            np.testing.assert_array_equal(pcm[0, SPAN:], expected[SPAN:])

    def test_waveform_profile_cli_reproduces_a_study_wave_across_a_gap(self):
        # Eight synthetic words evaluated separately with the registered Ridge,
        # duration correction, waveform adapter, ordered carrier and donor gain.
        # The fixed digest is the 5,120 resulting little-endian PCM16 samples.
        reference = 'c4a872bd8f2d1214dd7863bdf90808e77f5456b62aee6a1136d06fe3fabb31b5'
        words = ((np.arange(8*33,dtype=np.uint16)*13+17) % 256).astype(np.uint8).reshape(8,33)
        words[:,0] = [0x58,0x50,0x63,0x61,0x51,0x5a,0x98,0x58]
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            grid = np.zeros((1,20,33),dtype=np.uint8)
            mask = np.zeros_like(grid,dtype=bool)
            grid[0,:8] = words
            grid[0,9:17] = words
            # Differing filler in a repeated valid run; one missing direct
            # octet at slot eight forces a gap, then a fresh carrier state.
            grid[0,9:17,~DIRECT] ^= 255
            mask[0,:17] = DIRECT
            mask[0,8,2] = False
            path = folder/'input.npz'
            np.savez(path,ticks=np.array([17]),direct_octets=grid,direct_octet_mask=mask)
            env = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
            env.pop('PYTHONPATH',None)
            subprocess.run([sys.executable,'-B',ROOT/'scripts/estimate_kcbs_speech.py',path,
                            folder/'out','--waveform-speech'],env=env,check=True,capture_output=True)
            info = json.loads((folder/'out/report.json').read_bytes())
            profile_receipt = json.loads((ROOT/'models/received-waveform-speech-v1.json').read_bytes())
            self.assertEqual(info['waveform_profile_sha256'],profile_receipt['sha256'])
            self.assertEqual((info['received_slots'],info['estimated_samples'],info['silence_samples']),(16,16*HOP,HOP))
            row, = info['files']
            self.assertEqual((row['first_native_tick'],row['first_slot'],row['received_ranges']), (17,0,[[0,8],[9,8]]))
            with wave.open(str(folder/'out'/row['file'])) as f:
                self.assertEqual((f.getnframes(),f.getframerate(),f.getsampwidth()),(17*HOP,32000,2))
                data = f.readframes(f.getnframes())
            self.assertEqual(sha256(data[:8*HOP*2]).hexdigest(),reference)
            self.assertEqual(data[8*HOP*2:9*HOP*2],bytes(HOP*2))
            self.assertEqual(data[:8*HOP*2],data[9*HOP*2:])

    def test_waveform_profile_rejects_wrong_parent_or_file(self):
        with TemporaryDirectory() as temp:
            asset = Path(temp)/'profile.npz'
            asset.write_bytes(b'changed coefficients')
            with patch('estimate_kcbs_speech.WAVEFORM_MODEL',asset):
                for fingerprint,parent in (('bad',MODEL_SHA), (sha256(asset.read_bytes()).hexdigest(),'bad')):
                    with self.subTest(fingerprint=fingerprint,parent=parent):
                        asset.with_suffix('.json').write_text(json.dumps(dict(sha256=fingerprint,parent_sha256=parent)))
                        with self.assertRaisesRegex(ValueError,'unexpected waveform estimator coefficients'):
                            load_waveform_profile()
