"""Author two packet observations whose complementary CRC failures split one literal record."""
from binascii import crc_hqx
from contextlib import redirect_stdout
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from direct_kcbs_text import scan_assembled_text, scan_direct_text
from salvage_msc_packets import salvage


SERVICE = [dict(service_id="A00002", short_id=0, service="data", audio_ca=0, data_ca=0)]
TEXT = "오늘의 방송입니다"


def add_crc(data):
    return bytes(data) + (crc_hqx(data, 0xffff) ^ 0xffff).to_bytes(2, "big")


def make_control(root, *, wrong_text_crc=False):
    """Create two native observations of three phases before rollover and one after."""
    root = Path(root).resolve()
    body = TEXT.encode("utf-16le")
    message = bytearray(add_crc(bytes([0x20 | len(body)//16, len(body)%16]) + body))
    if wrong_text_crc:
        message[-1] ^= 1
    message.extend(bytes(32-len(message)))
    native = []
    for i, tail in enumerate((bytes(16), bytes(16), message[:16], message[16:])):
        phase = i % 3
        du = bytearray(714)
        du[1] = phase << 4
        if phase == 0:
            du[664:668] = (0xffffffff if i == 0 else 0).to_bytes(4, "big")
        du[698:714] = tail
        du = add_crc(du)
        native.append(b"".join(add_crc(bytes([h]) + du[q*179:(q+1)*179])
                               for q, h in enumerate((0x80, 1, 2, 0x43))))
    paths = []
    for receiver, missing in enumerate((1, 2)):
        rows = [bytearray(r) for r in native]
        rows[1][183] ^= 1             # phase 1 missing in both observations
        rows[2][182*missing+1] ^= 1  # complementary failures in phase 2
        path = root / f"pass-{receiver}.msc"
        path.write_bytes(b"".join(struct.pack("<I",len(row)) + row for row in rows))
        paths.append(path)
    out = root / "transport"
    with (root/"assembly.log").open("w") as log, redirect_stdout(log):
        salvage(paths, out, transport_only=True, save_packets=True)
    return out, {p: SERVICE for p in paths}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    directory = parser.parse_args().out.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    transport, passes = make_control(directory)
    native_counts = [scan_direct_text(p, dict(fac_services=s))["blocks_checked"] for p,s in passes.items()]
    result = scan_assembled_text(transport, passes)
    assert native_counts == [0, 0]
    assert len(result["records"]) == 1 and result["records"][0]["text"] == TEXT
    assert result["blocks_checked"] == 3 and result["incomplete_units_skipped"] == 1
    (directory/"assembled-text.json").write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps(dict(native_blocks=native_counts, **result), indent=2, ensure_ascii=False))
