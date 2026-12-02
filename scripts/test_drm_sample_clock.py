"""Regression checks for signed rational rate conversion and conservative native merges."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from drm_sample_clock import correct_rate, nominal_channel
import receive_drm_iq as receiver
from test_salvage_msc_packets import row


class SampleClockTests(unittest.TestCase):
    def test_native_signed_scipy_reference_on_eof_and_rational_phase_seams(self):
        rng = np.random.default_rng(6140)
        with TemporaryDirectory() as scratch:
            work = Path(scratch)
            src = work/'input.wav'
            samples = rng.integers(-32768, 32768, (174731, 2), dtype=np.int16)
            samples[[0,-1]] = [[32767,-32768],[-32768,32767]]
            sf.write(src, samples, 12000, subtype='PCM_16')
            for ppm in (0., -13.257575757575758, 74.81060606060606, -450.9449578418349, 450.9449578418349):
                with self.subTest(ppm=ppm):
                    ratio = Fraction(1 + ppm/1e6).limit_denominator(100000)
                    ref = np.rint(resample_poly(samples.astype(float), ratio.numerator, ratio.denominator, axis=0))
                    clipped = np.count_nonzero((ref < -32768) | (ref > 32767))
                    out = work/'rate.wav'
                    record = correct_rate(src, out, ppm, block_frames=10000)
                    actual, rate = sf.read(out, dtype='int16')
                    np.testing.assert_array_equal(actual, np.clip(ref,-32768,32767).astype(np.int16))
                    self.assertEqual((rate,record['clipped_components'],record['output_frames']),(12000,clipped,len(ref)))
                    self.assertEqual(record['actual_ratio'], [ratio.numerator,ratio.denominator])

    def test_flac_preserves_signed_precision_through_native_channel_filter(self):
        rng = np.random.default_rng(48000)
        with TemporaryDirectory() as scratch:
            work = Path(scratch)
            for rate in (11998, 48000):
                with self.subTest(rate=rate):
                    # Exercise the least significant stored bit in both channels.
                    samples = rng.integers(-8388608,8388608,(18319,2),dtype=np.int32) << 8
                    samples[0] = [-2147483648, 2147483392]
                    filtered = []
                    for extension in ('wav','flac'):
                        folder = work/f'{rate}-{extension}'; folder.mkdir()
                        src = folder/f'original.{extension}'
                        sf.write(src,samples,rate,subtype='PCM_24')
                        path = nominal_channel(src,folder)
                        filtered.append(path.read_bytes())
                        self.assertEqual(sf.info(path).samplerate, 12000)
                        self.assertFalse((folder/'native-clock-source.wav').exists())
                    self.assertEqual(filtered[0],filtered[1])

    def test_raw_off_center_uses_selected_iq_but_container_can_use_its_declared_clock(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            rate = 48000
            t = np.arange(8192)/rate
            z = .6*np.exp(2j*np.pi*12453*t)
            samples = np.column_stack((z.real,z.imag)).astype('<f4')
            raw = root/'wide.cf32'; samples.tofile(raw)
            wav = root/'original.wav'; sf.write(wav,samples,rate,subtype='FLOAT')
            seen = []
            def profiles(iq, out, dream, counts, stat, *args, **kw):
                self.assertTrue(kw['recover_sample_clock'] and kw['recover_fades'] and kw['recover_narrow_lines'])
                data, fs = sf.read(iq, dtype='float32')
                seen.append((kw['clock_survey_input'],data,fs)); return {}
            blank = dict(services=[], service_labels=[], native_rows=0, rows_728_bytes=0, crc_valid_packets=0)
            with patch.object(receiver,'offline_dream',return_value=Path('dream')), \
                 patch.object(receiver,'native_pass',return_value=(None,blank)), \
                 patch.object(receiver,'combine_profiles',side_effect=profiles):
                receiver.receive(raw,root/'raw-out',None,None,sample_rate=rate,offset_hz=12000.,recover_sample_clock=True)
                receiver.receive(wav,root/'wav-out',None,None,recover_sample_clock=True)
            self.assertIsNone(seen[0][0]); self.assertEqual(seen[1][0], wav)
            self.assertEqual(seen[0][2], rate)
            np.testing.assert_allclose(seen[0][1][:,0]+1j*seen[0][1][:,1],.6*np.exp(2j*np.pi*453*t),atol=1.e-7)
            np.testing.assert_array_equal(seen[1][1],samples)

    def test_quarantined_clock_profile_preserves_earlier_and_later_valid_evidence(self):
        with TemporaryDirectory() as scratch:
            base = Path(scratch); div = base/'diversity'; div.mkdir()
            stage = div/'prior'; stage.mkdir()
            def trace(name,parts):
                path = div/name/'rf/msc.bin';path.parent.mkdir(parents=True);path.write_bytes(b''.join(parts));return path
            def group(counter):
                return b''.join(row(p,counter) for p in range(3))
            original = trace('baseline',[group(100)])
            accepted = trace('clock-measured-wiener',[group(101)])
            conflict = trace('clock-inverted-wiener',[row(0,101,variant=1),group(102)])
            other = trace('clock-inverted-linear-time',[group(103)])
            origin = {original:[]}; added = {trace:[] for trace in (accepted,conflict,other)}
            def entry(p):
                return {'directory':str(p.parent.parent.relative_to(base))}
            clock = {'arms':[{'status':'eligible','passes':[entry(accepted)]},
                             {'status':'eligible','passes':[entry(conflict),entry(other)]}]}
            before = receiver.assemble(list(origin),stage)
            final,wires = receiver.assemble_clock_union(div,stage,before,origin,added,clock)
            self.assertEqual(set(wires),{original,accepted,other})
            self.assertEqual(final['unique_complete_counters'],3)
            self.assertEqual([p['transport_status'] for a in clock['arms'] for p in a['passes']],
                             ['combined','quarantined','combined'])
            with np.load(div/'transport/groups.npz') as z:
                np.testing.assert_array_equal(z['counters'],[100,101,103])


if __name__=='__main__':
    unittest.main()
