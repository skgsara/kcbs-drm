import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from evs_direct_fec import generic_fec_class, generic_fec_history
from received_acoustic_fields import export_acoustic_fields, gsc_parameters


class AcousticFieldTests(unittest.TestCase):
    def test_fec_class_indices_with_and_without_history(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, :4, 0] = [0x50, 0x53, 0x98, 0x9b]
        words[0, :4, 6] = [0, 64, 128, 192]
        known[0, :4, 0] = known[0, :4, 6] = True
        with TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "slots.npz", Path(tmp) / "fields.csv"
            np.savez(src, ticks=[8], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(src, dest)
            with dest.open() as stream:
                rows = list(csv.DictReader(stream))
        self.assertEqual([row["fec_class_index"] for row in rows], ["0", "1", "2", "3"])
        self.assertEqual([row["fec_class"] for row in rows], ["UNVOICED_CLAS", "", "", "ONSET"])
        self.assertEqual([row["fec_class_from_history"] for row in rows],
                         ["", "UNVOICED_TRANSITION", "VOICED_CLAS", ""])
        self.assertEqual(report["fec_class_options_by_index"]["2"], ["VOICED_CLAS", "SIN_ONSET"])

    def test_class_history_carries_only_through_observed_consecutive_slots(self):
        words = np.zeros((3, 20, 33), np.uint8)
        words[:, :, 0] = 0x50
        words[:, :, 6] = 2 << 6
        known = np.ones_like(words, bool)
        known[0, 3, 6] = False
        words[0, 6, 0] = 0x58  # VOICED determines the next last_good.
        words[0, 8, 6] = 0  # GENERIC code 0, followed by two code 2 words.
        known[0, 19, 0] = False
        words[1, 19, 6] = 0
        ticks = [5, 6, 8]
        read = generic_fec_history(ticks, words, known, generic_fec_class(words, known))
        self.assertEqual(read[0, :11].tolist(), [
            "", "VOICED_CLAS", "VOICED_CLAS", "", "", "VOICED_CLAS", "", "VOICED_CLAS",
            "", "SIN_ONSET", "VOICED_CLAS"])
        self.assertEqual((read[1, 0], read[2, 0]), ("", ""))
        read = generic_fec_history([5, 6, 7], words, known, generic_fec_class(words, known))
        self.assertEqual(read[2, 0], "SIN_ONSET")

    def test_direct_midpoint_lsf_and_adaptive_excitation_have_independent_evidence(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        # GENERIC, only its 5-bit midpoint index. Stock table row 1 ends below zero.
        words[0, 0, [0, 5]] = [0x9b, 1]
        known[0, 0, [0, 5]] = True
        # GENERIC, only a full-band selector for subframe 0.
        words[0, 1, [0, 8]] = [0x50, 0x80]
        known[0, 1, [0, 8]] = True
        # VOICED, midpoint index zero and two independently observed low-pass selectors.
        words[0, 2, 0] = 0x59
        known[0, 2, [0, 5, 12, 18]] = True
        words[0, 3, 0] = 0x58
        known[0, 3, [5, 8, 12, 18]] = True  # no mode
        words[0, 4, 0] = 0x60
        known[0, 4, [0, 5, 8, 12, 18]] = True  # TRANSITION
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "direct.npz", Path(tmp) / "fields.csv"
            np.savez(source, ticks=[0], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(source, dest)
            with dest.open() as stream:
                midpoint, adaptive, voiced = csv.DictReader(stream)
        self.assertEqual([r["mode_hex"] for r in (midpoint, adaptive, voiced)], ["9B", "50", "59"])
        self.assertEqual([r["branch"] for r in (midpoint, adaptive, voiced)],
                         ["swb_generic_tbe_unsharpened", "swb_generic_tbe", "swb_voiced_tbe"])
        self.assertEqual(midpoint["midpoint_lsf_weight_index"], "1")
        self.assertEqual(voiced["midpoint_lsf_weight_index"], "0")
        self.assertEqual([float(midpoint[f"midpoint_lsf_weight_{i}"]) for i in range(16)],
                         [0.4612, 0.2591, 0.4370, 0.5153, 0.3171, 0.5653, 0.3472, 0.5987,
                          0.6648, 0.5528, 0.6331, 0.7603, 0.7581, 0.6949, 0.7584, -0.5701])
        self.assertEqual(float(voiced["midpoint_lsf_weight_15"]), 1.4353)
        self.assertEqual(adaptive["midpoint_lsf_weight_index"], "")
        self.assertTrue(all(adaptive[f"midpoint_lsf_weight_{i}"] == "" for i in range(16)))
        for row, expected in ((midpoint, [""]*4), (adaptive, ["1", "", "", ""]),
                              (voiced, ["", "0", "0", ""])):
            self.assertEqual([row[f"adaptive_excitation_full_band_sf{s}"] for s in range(4)], expected)
        self.assertEqual(report["subframes_with_direct_adaptive_excitation_filter"], 3)
        self.assertEqual(report["slots_with_direct_midpoint_lsf"], 2)
        self.assertEqual(report["by_field"].get("energy_index", 0), 0)
        self.assertEqual(report["by_field"]["midpoint_lsf_weight_15"], 2)

    def test_noisy_gsc_requires_direct_mode_and_band_before_energy(self):
        word = np.zeros(33, np.uint8)
        known = np.zeros(33, bool)
        word[[0, 5, 6]] = [0x68, 0b10011011, 0x80]  # noisy, band 3, energy index 7
        known[[0, 5, 6]] = True
        fields = gsc_parameters(word, known)
        self.assertEqual((fields["pitch_band_index"], fields["pitch_band_edge_hz"]), (3, 2375))
        self.assertEqual(fields["energy_index"], 7)
        known[6] = False
        self.assertEqual(gsc_parameters(word, known), {k: v for k, v in fields.items()
                                                       if k not in ("energy_index", "scaled_innovation_energy_db")})
        known[5] = False
        self.assertEqual(gsc_parameters(word, known), {})
        known[5] = True
        word[5] = 0xff
        self.assertEqual(gsc_parameters(word, known), {})

    def test_gsc_no_pitch_and_group_coordinate(self):
        ticks = np.array([302], dtype=np.int64)
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, 17, [0, 5, 6]] = [0x74, 0xc0, 0xfc]
        known[0, 17, [0, 5, 6]] = True
        words[0, 18] = words[0, 17]  # no observations on this slot
        with TemporaryDirectory() as tmp:
            projection = Path(tmp) / "direct-slots.npz"
            dest = Path(tmp) / "fields.csv"
            np.savez(projection, ticks=ticks, direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(projection, dest)
            with dest.open() as stream:
                row, = csv.DictReader(stream)
        self.assertEqual((report["slots_with_observed_mode"], report["slots_with_fields"]), (1, 1))
        self.assertEqual([row[k] for k in ("counter", "phase", "cycle", "position")], ["100", "2", "4", "2"])
        self.assertEqual(row["mean_gain_index"], "63")
        self.assertEqual(row["pitch_band_index"], "0")
        self.assertEqual(row["pitch_band_edge_hz"], "")
        self.assertEqual(row["scaled_innovation_energy_db"], "")

    def test_sparse_joint_gains_require_their_index_octets_and_mode(self):
        words = np.full((1, 20, 33), 0xff, np.uint8)
        words[0, :4, 0] = [0x50, 0x58, 0x58, 0x50]
        known = np.zeros_like(words, bool)
        known[0, 0, [0, 11, 12]] = True  # GENERIC sf0
        known[0, 1, [0, 17, 18]] = True  # VOICED sf1, with no sf0 observation
        known[0, 2, [17, 18]] = True     # gain bytes alone, no mode
        known[0, 3, :] = True            # full-word control for sf2 and sf3
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "direct.npz", Path(tmp) / "fields.csv"
            np.savez(source, ticks=[4], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(source, dest)
            with dest.open() as stream:
                rows = list(csv.DictReader(stream))
        self.assertEqual([r["position"] for r in rows], ["1", "2", "4"])
        self.assertEqual([r["branch"] for r in rows], ["swb_generic_tbe", "swb_voiced_tbe", "swb_generic_tbe"])
        for row, expected in zip(rows, ({0}, {1}, {0, 1, 2, 3}), strict=True):
            for sub in range(4):
                columns = [row[f"{name}_sf{sub}"] for name in ("joint_gain_index", "pitch_gain", "innovation_factor")]
                if sub in expected:
                    self.assertEqual(columns[0], "63")
                    self.assertAlmostEqual(float(columns[1]), 1.1911, places=5)
                    self.assertAlmostEqual(float(columns[2]), 0.6722, places=5)
                else:
                    self.assertEqual(columns, ["", "", ""])
        self.assertEqual(report["by_field"]["joint_gain_index_sf0"], 2)

    def test_sparse_superhighband_tail_is_independent_of_earlier_fields(self):
        words = np.zeros((1, 20, 33), np.uint8)
        mask = np.zeros_like(words, bool)
        words[0, :3, 0] = (0x98,0x62,0x58)
        words[0, :3, 32] = 0xd9
        mask[0, :2, 0] = True
        mask[0, :3, 32] = True
        with TemporaryDirectory() as tmp:
            projection, out = Path(tmp)/"direct.npz", Path(tmp)/"fields.csv"
            np.savez(projection,ticks=[0],direct_octets=words,direct_octet_mask=mask)
            report = export_acoustic_fields(projection,out)
            with out.open() as f:
                tail, = csv.DictReader(f)
        self.assertEqual(report["slots_with_direct_shb_parameters"],1)
        self.assertEqual(tail["shb_first_prototype_lsf_index"],"")
        self.assertEqual(tail["shb_fourth_spacing_index_low_bit"],"1")
        self.assertEqual(tail["shb_fifth_spacing_index"],"5")
        self.assertEqual(tail["shb_mirror_offset_index"],"2")
        self.assertEqual(tail["shb_grid_index"],"1")

    def test_sparse_superhighband_fields(self):
        words = np.full((1, 20, 33), 0xff, np.uint8)
        known = np.zeros_like(words, bool)
        words[0, :7, 0] = [0x98, 0x59, 0x53, 0x60, 0x74, 0x50, 0x98]
        known[0, :5, 0] = known[0, 6, 0] = True
        known[0, 0, 30] = True   # unsharpened GENERIC, prototype LSF only
        known[0, 1, 29] = True   # VOICED, temporal shape only
        known[0, 2:6, 29:31] = True  # also covers an unsupported TRANSITION, GSC FD-BWE and a missing mode
        with TemporaryDirectory() as tmp:
            projection, out = Path(tmp) / "direct.npz", Path(tmp) / "fields.csv"
            np.savez(projection, ticks=[0], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(projection, out)
            with out.open() as stream:
                spectral, temporal, complete, fd_bwe = csv.DictReader(stream)
        self.assertEqual(report["slots_with_observed_mode"], 6)
        self.assertEqual(report["slots_with_fields"], 4)
        self.assertEqual(fd_bwe["fd_bwe_class"], "harmonic")
        self.assertEqual(report["slots_with_direct_shb_parameters"], 3)
        self.assertEqual(spectral["branch"], "swb_generic_tbe_unsharpened")
        self.assertEqual(spectral["shb_first_prototype_lsf_index"], "15")
        self.assertAlmostEqual(float(spectral["shb_first_prototype_lsf_cycles_per_sample"]), 0.10014875)
        self.assertEqual(spectral["shb_shape_index"], "")
        self.assertEqual(temporal["shb_shape_index"], "31")
        self.assertEqual(temporal["shb_frame_gain"], "")
        self.assertEqual(temporal["shb_first_prototype_lsf_index"], "")
        self.assertEqual(complete["shb_frame_gain_index"], "31")
        self.assertGreater(float(complete["shb_frame_gain"]), 0)
        for sub in range(4):
            self.assertEqual(report["by_field"][f"shb_subgain_sf{sub}"], 2)
        self.assertEqual(report["by_field"]["shb_frame_gain"], 1)

    def test_export_preserves_fractional_pitch_period(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, 0, [0, 6, 17, 18]] = [0x50, 1, 0, 8]
        known[0, 0, [0, 6, 17, 18]] = True
        with TemporaryDirectory() as tmp:
            projection = Path(tmp) / "direct-slots.npz"
            dest = Path(tmp) / "fields.csv"
            np.savez(projection, ticks=[0], direct_octets=words, direct_octet_mask=known)
            export_acoustic_fields(projection, dest)
            with dest.open() as stream:
                row, = csv.DictReader(stream)
        self.assertEqual(float(row["midframe_lag_samples"]), 34.25)
        self.assertAlmostEqual(float(row["midframe_pitch_hz"]), 12800 / 34.25)

    def test_relative_pitch_indices_and_absolute_sample_periods_have_separate_columns(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        # Two copies of a final GENERIC subframe index, only one with its
        # pitch window determined by the preceding subframe (lag 160).
        words[0, :2, 0] = 0x50
        words[0, :2, 23] = 0x2c
        words[0, 1, [6, 17, 18]] = [1, 13, 192]
        known[0, :2, 0] = known[0, :2, 23] = True
        known[0, 1, [6, 17, 18]] = True
        # For VOICED the raw index of subframe 2 is differential.
        words[0, 2, [0, 18]] = [0x58, 0x7c]
        known[0, 2, [0, 18]] = True
        # With no mode an otherwise readable index supplies no CSV row.
        words[0, 3] = words[0, 1]
        known[0, 3, 23] = True
        with TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "direct.npz", Path(tmp) / "fields.csv"
            np.savez(source, ticks=[67], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(source, dest)
            with dest.open() as stream:
                unknown_window, known_window, voiced = csv.DictReader(stream)
        self.assertEqual(unknown_window["relative_pitch_index_sf3"], "11")
        self.assertEqual((unknown_window["pitch_lag_samples_sf3"], unknown_window["pitch_hz_sf3"]), ("", ""))
        self.assertEqual(known_window["midframe_pitch_index"], "440")
        self.assertEqual(known_window["relative_pitch_index_sf2"], "")
        self.assertEqual(float(known_window["pitch_lag_samples_sf3"]), 154.75)
        self.assertAlmostEqual(float(known_window["pitch_hz_sf3"]), 12800 / 154.75)
        self.assertEqual(voiced["relative_pitch_index_sf2"], "31")
        self.assertEqual((voiced["midframe_pitch_index"], voiced["pitch_lag_samples_sf2"]), ("", ""))
        self.assertEqual(report["by_field"]["relative_pitch_index_sf3"], 2)
        self.assertEqual(report["by_field"]["pitch_lag_samples_sf3"], 1)

    def test_tcx_fields_preserve_layout_ambiguity_and_missing_octets(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, :3, 0] = 0xff
        words[0, :3, 5:7] = [[0x22, 0x60], [0xff, 0xff], [0xff, 0xff]]
        known[0, :3, [0, 5, 6]] = True
        known[0, 2, 5] = False
        with TemporaryDirectory() as tmp:
            src, dest = Path(tmp) / "projection.npz", Path(tmp) / "fields.csv"
            np.savez(src, ticks=[0], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(src, dest)
            with dest.open() as stream:
                ambiguous, exact, partial = csv.DictReader(stream)
        self.assertEqual((ambiguous["tcx_gain_index_low"], ambiguous["tcx_gain_index_high"],
                          ambiguous["tcx_gain_index"]), ("34", "68", ""))
        self.assertEqual((exact["tcx_gain_index"], exact["tcx_noise_filling_factor"]), ("127", "0.65625"))
        self.assertEqual((partial["tcx_gain_index_low"], partial["tcx_noise_index"]), ("", "7"))
        self.assertEqual(report["by_field"]["tcx_gain_index"], 1)

    def test_direct_transform_headers_and_missing_mode(self):
        words = np.zeros((1, 20, 33), np.uint8)
        known = np.zeros_like(words, bool)
        words[0, :8, 0] = [0xfc, 0xfd, 0xfe, 0xff, 0xf8, 0xfa, 0xfc, 0xf8]
        known[0, :6, 0] = True
        with TemporaryDirectory() as tmp:
            projection = Path(tmp) / "direct-slots.npz"
            dest = Path(tmp) / "fields.csv"
            np.savez(projection, ticks=[0], direct_octets=words, direct_octet_mask=known)
            report = export_acoustic_fields(projection, dest)
            with dest.open() as stream:
                rows = list(csv.DictReader(stream))
        self.assertEqual(report["slots_with_observed_mode"], 6)
        self.assertEqual(report["by_branch"], {"swb_tcx20": 4, "swb_hq": 1})
        self.assertEqual(report["by_field"], {"tcx_coder_type": 4, "tcx_vad": 4, "hq_class_high_bit": 1})
        self.assertEqual([(r["mode_hex"], r["tcx_coder_type"], r["tcx_vad"], r["hq_class_high_bit"])
                          for r in rows],
                         [("FC", "inactive", "0", ""), ("FD", "unvoiced", "1", ""),
                          ("FE", "voiced", "1", ""), ("FF", "generic", "1", ""), ("F8", "", "", "0")])
