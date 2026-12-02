"""Focused mask and boundary checks for direct TCX-LTP pitch intervals."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields
from received_acoustic_fields import export_acoustic_fields


class DirectPitch(unittest.TestCase):
    def setUp(self):
        self.word=bytearray(33)
        self.mask=[i in (0,6) for i in range(33)]
        self.word[0]=0xfe
        self.word[6]=0x1d

    def test_mode_receipt_and_two_enables(self):
        for missing in (0,6):
            mask=self.mask.copy()
            mask[missing]=False
            self.assertEqual(tcx_ltp_pitch_fields(self.word,mask),{})
        for flags in (0x00,0x08,0x10):
            self.word[6]=flags
            self.assertEqual(tcx_ltp_pitch_fields(self.word,self.mask),{})
        self.word[0],self.word[6]=0xfa,0x1d
        self.assertEqual(tcx_ltp_pitch_fields(self.word,self.mask),{})

    def test_disjoint_intervals_and_protected_suffix(self):
        fields=tcx_ltp_pitch_fields(self.word,self.mask)
        self.assertEqual(fields["short_index"],(416,447))
        self.assertEqual(fields["long_index"],(320,383))
        self.assertEqual(fields["short_lag_samples"],(145.,167.))
        self.assertEqual(fields["long_lag_samples"],(109.,128.5))
        self.assertEqual(fields["scientific_pitch_octave"],2)
        poison=bytearray(b if self.mask[i] else 255 for i,b in enumerate(self.word))
        self.assertEqual(fields,tcx_ltp_pitch_fields(poison,self.mask))

    def test_upper_and_lower_frequency_endpoints(self):
        self.word[6]=0x1f
        f=tcx_ltp_pitch_fields(self.word,self.mask)
        self.assertEqual(f["long_lag_samples"],(168.,231.))
        self.assertEqual(f["short_lag_samples"],(200.,231.))
        self.assertAlmostEqual(f["long_hz"][0],12800/231)
        self.assertAlmostEqual(f["long_hz"][1],12800/168)
        self.assertLess(f["span_semitones"],6.)

    def test_receiver_csv_preserves_both_layouts_and_abstains_without_evidence(self):
        words = np.zeros((1, 20, 33), dtype=np.uint8)
        mask = np.zeros(words.shape, dtype=bool)
        words[0, :4, 0] = 0xff
        words[0, :4, 6] = [0x1d, 0x1d, 0x10, 0x18]
        mask[0, :4, 0] = True
        mask[0, [0, 2, 3], 6] = True
        with tempfile.TemporaryDirectory() as raw:
            p = Path(raw)
            np.savez(p/"input.npz", ticks=np.array([123]), direct_octets=words, direct_octet_mask=mask)
            report = export_acoustic_fields(p/"input.npz", p/"fields.csv")
            with (p/"fields.csv").open(newline="") as f:
                reader = csv.DictReader(f)
                columns = reader.fieldnames
                rows = list(reader)
        new = columns[columns.index("fec_class_from_history")+1:]
        self.assertEqual(len(new), 14)
        self.assertTrue(all(k.startswith("tcx_ltp_") for k in new))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["tcx_ltp_pitch_short_index_low"], "416")
        self.assertEqual(rows[0]["tcx_ltp_pitch_long_index_high"], "383")
        self.assertEqual(float(rows[0]["tcx_ltp_pitch_short_lag_samples_high"]), 167.)
        self.assertAlmostEqual(float(rows[0]["tcx_ltp_pitch_long_hz_high"]), 12800/109.)
        self.assertEqual(rows[0]["tcx_ltp_enabled"], "1")
        self.assertEqual(rows[0]["tcx_ltp_scientific_pitch_octave"], "2")
        self.assertTrue(all(rows[i][k] == "" for i in (1,2) for k in new))
        self.assertEqual(rows[3]["tcx_ltp_scientific_pitch_octave"], "")
        self.assertEqual(report["by_field"]["tcx_ltp_pitch_span_semitones"], 2)

if __name__=="__main__":
    unittest.main()
