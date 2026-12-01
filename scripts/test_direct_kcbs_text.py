"""Exercise literal A00002 text, including all three CRC layers and run boundaries."""
from pathlib import Path
import struct
import tempfile
import unittest

from direct_kcbs_text import scan_direct_text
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


if __name__ == "__main__":
    unittest.main()
