import unittest

from evs_hq_switch_gain import hq_switch_fields, hq_switch_gain


class SwitchGainTests(unittest.TestCase):
    def test_authored_gain_indices(self):
        for index in range(64):
            for delay_tail in range(4):
                word = bytes([0xfa]) + bytes(31) + bytes([(delay_tail << 6) | index])
                result = hq_switch_gain(word, [True] + [False] * 31 + [True])
                self.assertEqual(result["switch_bwe_gain_index"], index)
                self.assertAlmostEqual(result["switch_bwe_gain"], index * 5 / 63 - 2.5, places=6)

    def test_unsupported_or_missing_inputs(self):
        for mode, header, tail in [(0xf8, True, True), (0xfb, True, True),
                                   (0xfc, True, True), (0xfa, False, True), (0xfa, True, False)]:
            self.assertIsNone(hq_switch_gain(bytes([mode]) + bytes(32), [header] + [False] * 31 + [tail]))

    def test_switch_filter_and_gain_require_independent_receipts(self):
        for value, selection in [(0xbf, "low_pass"), (0x40, "bypass")]:
            word = bytearray(33)
            word[0], word[26], word[32] = 0xfa, value, 0xff
            known = [False] * 33
            for has_filter in (True, False):
                for has_gain in (True, False):
                    known[0], known[26], known[32] = True, has_filter, has_gain
                    want = {"switch_bwe_gain_index": 63, "switch_bwe_gain": 2.5} if has_gain else {}
                    if has_filter:
                        want["switch_excitation_filter"] = selection
                    self.assertEqual(hq_switch_fields(word, known), want)
                    known[0] = False
                    self.assertEqual(hq_switch_fields(word, known), {})
            known[:] = [True] * 33
            word[0] = 0xf8
            self.assertEqual(hq_switch_fields(word, known), {})
