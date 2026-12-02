"""Compare the complete archive bytes with its catalogue, range receipts and MP4 clock."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zlib


def read_json(path):
    return json.loads(path.read_text())


def run(folder):
    prior = read_json(folder / "reference.json")
    fetch = read_json(folder / "complete-original.json")
    meta = read_json(folder / "metadata.json")
    raw = folder / fetch["stored_file"]
    original, = [f for f in meta["files"] if f["name"] == prior["source"]["original"]["name"]]
    assert raw.stat().st_size == int(original["size"]) == fetch["bytes"]
    digests = {k: hashlib.new(k) for k in ("sha1", "md5", "sha256")}
    crc = 0
    ledger = [json.loads(line) for line in (folder / "full-download-ranges.jsonl").read_text().splitlines()]
    with raw.open("rb") as src:
        for row in ledger:
            assert src.tell() == row["start"]
            block = src.read(row["stop"] - row["start"])
            assert src.tell() == row["stop"]
            assert hashlib.sha256(block).hexdigest() == row["sha256"]
            for h in digests.values():
                h.update(block)
            crc = zlib.crc32(block, crc)
        assert src.tell() == raw.stat().st_size and src.read(1) == b""
        for label, extent in prior["ranges"].items():
            src.seek(extent["start"])
            block = src.read(extent["stop"] - extent["start"])
            assert block == (folder / (label + ".bin")).read_bytes()
            assert hashlib.sha256(block).hexdigest() == extent["sha256"]
    computed = {k: v.hexdigest() for k,v in digests.items()}
    computed["crc32"] = f"{crc:08x}"
    assert all(computed[k] == original[k] for k in ("sha1", "md5", "crc32"))
    assert computed["sha256"] == fetch["sha256"]
    recorded = read_json(folder / "stream.json")["streams"][0]
    fields = ("profile", "sample_rate", "channels", "time_base", "start_pts", "duration_ts", "nb_frames")
    checked = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=" + ",".join(fields), "-of", "json", str(raw)
    ]))["streams"][0]
    assert all(checked[k] == recorded[k] for k in fields)
    result = dict(original=raw.name, bytes=raw.stat().st_size, computed= computed,
                  downloaded_ranges_rechecked=len(ledger), original_excerpt_ranges_rechecked=list(prior["ranges"]),
                  complete_stream_index=checked, catalogue_metadata_sha256=hashlib.sha256((folder / "metadata.json").read_bytes()).hexdigest(),
                  code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (folder / "reference-complete-audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
