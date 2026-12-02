"""Exercise literal A00002 text, including all three CRC layers and run boundaries."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import struct
import tempfile
import unittest

import numpy as np

from direct_kcbs_text import scan_assembled_text, scan_direct_text
from salvage_msc_packets import salvage
from test_discover_ef0201 import add_crc, group, row
from test_text_records import make_record


FAC = dict(fac_services=[dict(service_id="A00002", service="data", short_id=0, audio_ca=0, data_ca=0)])


def with_tail(wire, tail):
    du = bytearray(b"".join(wire[i + 1:i + 180] for i in range(0, 728, 182)))
    du[698:714] = tail
    du = add_crc(du[:-2])
    return b"".join(add_crc(wire[182*p:182*p+1] + du[179*p:179*(p+1)]) for p in range(4))


class DirectTextTests(unittest.TestCase):
    def scan(self, rows):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "native.msc"
            path.write_bytes(b"".join(struct.pack("<I", len(r)) + r for r in rows))
            return scan_direct_text(path, FAC)

    def spanning(self, next_counter=0, content=None):
        if content is None:
            content = make_record("오늘의 방송입니다".encode("utf-16le"), final=True)
        self.assertEqual(len(content), 32)
        rows = group(0xffffffff) + group(next_counter)
        rows[2] = with_tail(rows[2], content[:16])
        rows[3] = with_tail(rows[3], content[16:])
        return rows

    def test_spanning_record_and_native_provenance_with_counter_rollover(self):
        result = self.scan(self.spanning())
        self.assertEqual((result["blocks_checked"], len(result["native_runs"])), (6, 1))
        [record] = result["records"]
        self.assertEqual(record["text"], "오늘의 방송입니다")
        self.assertEqual((record["counter"], record["phase"], record["native_row"],
                          record["last_native_row"]), (0xffffffff, 2, 2, 3))
        self.assertEqual(record["crc_offset"], 32 + 2 + len(record["text"].encode("utf-16le")))

    def test_rejects_splicing_across_repeated_or_skipped_counters_and_rows(self):
        rows = self.spanning()
        for broken in (self.spanning(0xffffffff), self.spanning(5), rows[:3] + [b"x"] + rows[3:]):
            result = self.scan(broken)
            self.assertEqual((result["blocks_checked"], len(result["native_runs"]), result["records"]),
                             (6, 2, []))

    def test_neither_bad_header_bad_packet_bad_du_nor_bad_phase_admits_a_triple(self):
        rows = self.spanning()
        first = rows[0]
        for damage in (add_crc(b"\x00" + first[1:180]) + first[182:],
                       b"\x00" + first[1:], row(0xffffffff, 0, bad_unit_crc=True), row(0xffffffff, 1)):
            result = self.scan([damage, *rows[1:]])
            self.assertEqual((result["blocks_checked"], result["records"]), (3, []))

    def test_rejects_bad_text_crc_inside_intact_transport(self):
        content = bytearray(make_record("오늘의 방송입니다".encode("utf-16le"), final=True))
        content[4] ^= 1
        result = self.scan(self.spanning(content=content))
        self.assertEqual((result["blocks_checked"], result["records"]), (6, []))

    def test_rejects_missing_or_ambiguous_service_observations(self):
        services = FAC["fac_services"]
        for observations in ([], [*services, dict(services[0], service_id="EF0201")]):
            with self.assertRaisesRegex(ValueError, "A00002"):
                scan_direct_text(Path("absent.msc"), dict(fac_services=observations))


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples/receiver-control/assembled-text"))
from assembled_text_control import make_control, TEXT


class AssembledTextTests(unittest.TestCase):
    def fixture(self, **kwargs):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return make_control(Path(temp.name), **kwargs)

    def test_complementary_packets_partial_group_and_rollover(self):
        directory, passes = self.fixture()
        self.assertTrue(all(scan_direct_text(p, dict(fac_services=s))["blocks_checked"] == 0
                            for p,s in passes.items()))
        report = scan_assembled_text(directory, passes)
        self.assertEqual((report["blocks_checked"], report["incomplete_units_skipped"]), (3, 1))
        [record] = report["records"]
        self.assertEqual((record["text"], record["counter"], record["phase"]), (TEXT, 0xffffffff, 2))
        self.assertEqual(record["ticks"], [3 * 2**32 - 1, 0])

    def test_crc_valid_payloads_with_invalid_text_crc_do_not_supply_text(self):
        directory, passes = self.fixture(wrong_text_crc=True)
        self.assertEqual(scan_assembled_text(directory, passes)["records"], [])

    def test_incomplete_or_missing_block_breaks_a_coordinate_run(self):
        directory, passes = self.fixture()
        path = directory / "packets.npz"
        with np.load(path, allow_pickle=False) as z:
            snapshot = {k: z[k] for k in z.files}
        # Keep the exact real tail to catch any implementation ignoring a missing
        # packet elsewhere in the same data unit.
        snapshot["packet_ok"][0, 1] = False
        np.savez(path, **snapshot)
        self.assertEqual(scan_assembled_text(directory, passes)["records"], [])
        np.savez(path, **{k:v[1:] for k,v in snapshot.items()})
        self.assertEqual(scan_assembled_text(directory, passes)["records"], [])

    def test_crc_valid_conflicting_copies_stay_quarantined(self):
        directory, passes = self.fixture()
        _, second = list(passes)
        dump = bytearray(second.read_bytes())
        # Different but CRC-valid packet 3 in phase 2. Another packet of
        # this same native row is already damaged in the authored pass.
        position = 2 * (4+728) + 4 + 3*182
        conflict = bytearray(dump[position:position+180])
        conflict[10] ^= 1
        dump[position:position+182] = add_crc(conflict)
        second.write_bytes(dump)
        alternate = directory.parent / "conflicting-assembly"
        with redirect_stdout(io.StringIO()):
            salvage(list(passes), alternate, transport_only=True, save_packets=True)
        salvaged = json.loads((alternate / "report.json").read_bytes())
        self.assertIn([0xffffffff, 2], salvaged["conflicting_data_units"])
        self.assertEqual(scan_assembled_text(alternate, passes)["records"], [])

    def test_corrupt_du_conflicting_receipts_and_unidentified_dump(self):
        directory, passes = self.fixture()
        provenance = directory / "provenance.json"
        ledger = json.loads(provenance.read_bytes())
        # The other pass's packet at this row was damaged before assembly.
        first, second = list(passes)
        key = "4294967295,2,1"
        self.assertEqual(ledger[key], [[str(second), 2]])
        with self.assertRaisesRegex(ValueError, "unknown dump"):
            scan_assembled_text(directory, {first: passes[first]})
        with self.assertRaisesRegex(ValueError, "A00002"):
            scan_assembled_text(directory, {first: passes[first], second: []})
        ledger[key].append([str(first), 2])
        provenance.write_text(json.dumps(ledger))
        with self.assertRaisesRegex(ValueError, "provenance mismatch"):
            scan_assembled_text(directory, passes)
        del ledger[key]
        provenance.write_text(json.dumps(ledger))
        with self.assertRaisesRegex(ValueError, "no packet provenance"):
            scan_assembled_text(directory, passes)
        path = directory / "packets.npz"
        with np.load(path, allow_pickle=False) as z:
            snapshot = {k: z[k] for k in z.files}
        snapshot["packets"][0, 2, 0] ^= 1
        np.savez(path, **snapshot)
        with self.assertRaisesRegex(ValueError, "data-unit CRC"):
            scan_assembled_text(directory, passes)


if __name__ == "__main__":
    unittest.main()
