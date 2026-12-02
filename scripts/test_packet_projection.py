"""Compare a compact packet projection with the established per-counter view."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from project_evs_group import project_group, save_packet_projection
from test_project_evs_group import COUNTER, fixture


class PacketProjectionTests(unittest.TestCase):
    def test_saves_only_witnessed_coordinates_and_octets(self):
        # The third row belongs to a later counter. Its intervening phases and
        # counters have no packet receipt.
        ticks = np.array([3 * COUNTER, 3 * COUNTER + 1, 3 * (COUNTER + 5) + 2])
        flags = np.array([[True, False, False, True], [True] * 4, [False, True, True, False]])
        bodies = np.array([list(fixture(phase)[0]) for phase in (0, 1, 2)],
                          dtype=np.uint8).reshape(-1, 4, 179)
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "packets.npz"
            for missing_byte in (0x00, 0xab):
                bodies[~flags] = missing_byte
                np.savez(source, ticks=ticks, packet_ok=flags, packets=bodies)
                output = Path(tmp) / f"projection-{missing_byte}.npz"
                report = save_packet_projection(source, output)
                with np.load(output, allow_pickle=False) as result:
                    np.testing.assert_array_equal(result["ticks"], ticks)
                    np.testing.assert_array_equal(result["packet_ok"], flags)
                    for name, dtype in (("direct_octets", np.uint8), ("direct_octet_mask", np.bool_),
                                        ("received_octet_mask", np.bool_)):
                        self.assertEqual(result[name].shape, (3, 20, 33))
                        self.assertEqual(result[name].dtype, dtype)
                    self.assertEqual(report["received_phases"], 3)
                    self.assertEqual(report["partial_phases"], 2)
                    self.assertEqual(report["full_clear_words"], 0)
                    self.assertEqual(report["confirmed_direct_bits"], int(result["direct_octet_mask"].sum()) * 8)
                    # The fixture constructs each clear word independently of the projection.
                    full = np.array([list(word) for word in fixture(1)[1]], dtype=np.uint8)
                    witnessed_columns = np.arange(33) % 3 != 1
                    np.testing.assert_array_equal(result["direct_octets"][1][:, witnessed_columns],
                                                  full[:, witnessed_columns])
                    self.assertEqual(result["direct_octet_mask"][0, 8].sum(), 1)
                    self.assertTrue(result["direct_octet_mask"][0, 8, 0])
                    for index, tick in enumerate(ticks):
                        counter, phase = divmod(int(tick), 3)
                        group = project_group(source, counter, packets=True)
                        tokens = np.array([row["octets"].split() for row in group["slots"]
                                           if row["phase"] == phase])
                        received = tokens != "--"
                        direct = received & (tokens != "??")
                        octets = np.zeros((20, 33), dtype=np.uint8)
                        octets[direct] = [int(token, 16) for token in tokens[direct]]
                        np.testing.assert_array_equal(result["received_octet_mask"][index], received)
                        np.testing.assert_array_equal(result["direct_octet_mask"][index], direct)
                        np.testing.assert_array_equal(result["direct_octets"][index], octets)

    def test_channel_aware_count_uses_witnessed_mode_bytes(self):
        from render_continuous import MODE_POSITIONS
        modes = np.arange(260) % 256
        units = np.array([list(fixture(i % 3)[0]) for i in range(13)], dtype=np.uint8)
        units[:, MODE_POSITIONS] = modes.reshape(13, 20)
        for i, unit in enumerate(units):
            if i % 3 == 0:
                unit[664:668] = list((COUNTER + i // 3).to_bytes(4, "big"))
        received = np.ones((13, 4), bool)
        received[9, 0] = False
        known = received[:, np.array(MODE_POSITIONS) // 179].ravel()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            packets = units.reshape(13, 4, 179)
            # Recompute DU CRCs after writing the synthetic mode bytes.
            from tail_fill_audit import crc
            for unit in packets.reshape(-1, 716):
                unit[-2:] = list(crc(unit[:-2].tobytes()).to_bytes(2, "big"))
            np.savez(root / "packets.npz", ticks=3 * COUNTER + np.arange(13), packet_ok=received,
                     packets=packets)
            report = save_packet_projection(root / "packets.npz", root / "projection.npz")
        self.assertEqual(report["observed_mode_octets"], int(known.sum()))
        self.assertEqual(report["channel_aware_mode_octets"], int(np.sum(known & (modes >= 0xa8) & (modes <= 0xe7))))

    def test_empty_packet_snapshot_has_zero_rows(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "empty.npz"
            output = Path(tmp) / "projection.npz"
            np.savez(source, ticks=np.empty(0, dtype=np.int64), packets=np.empty((0, 4, 179), np.uint8),
                     packet_ok=np.empty((0, 4), np.bool_))
            report = save_packet_projection(source, output)
            self.assertEqual(report["confirmed_direct_bits"], 0)
            self.assertEqual(report["slots_with_direct_bits"], 0)
            with np.load(output, allow_pickle=False) as result:
                self.assertEqual(result["ticks"].shape, (0,))
                self.assertEqual(result["packet_ok"].shape, (0, 4))
                for name in ("direct_octets", "direct_octet_mask", "received_octet_mask"):
                    self.assertEqual(result[name].shape, (0, 20, 33))


if __name__ == "__main__":
    unittest.main()
