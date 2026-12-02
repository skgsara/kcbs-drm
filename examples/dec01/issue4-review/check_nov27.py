"""Check float/fixed EVS agreement on the already published November 27 music stream."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def measure(a, b):
    if a.shape != b.shape or not a.size:
        raise ValueError("different or empty sample spans")
    r = np.corrcoef(a, b)[0, 1]
    clips = [int(np.count_nonzero((x == -32768) | (x == 32767))) for x in (a, b)]
    return dict(samples=len(a), pearson_r=float(r), full_scale_samples=clips)


def compare(float_decoder, fixed_decoder):
    directory = Path(__file__).resolve().parents[2] / "nov27"
    manifest = json.loads((directory / "replay.json").read_bytes())
    ledger = directory / "frames.csv"
    if digest(ledger.read_bytes()) != manifest["frames_csv_sha256"]:
        raise ValueError("frame ledger differs from published replay")
    with ledger.open() as f:
        rows = list(csv.DictReader(f))
    entry = manifest["streams"]["programme"]
    packed = (directory / entry["file"]).read_bytes()
    words = gzip.decompress(packed)
    if digest(packed) != entry["compressed_sha256"] or digest(words) != entry["g192_sha256"]:
        raise ValueError("stream differs from published replay")
    counters = np.array([int(row["counter"]) for row in rows])
    supplied = np.array([row["source"] != "erasure" for row in rows])
    report = dict(input_g192_sha256=digest(words), float_decoder_sha256=digest(float_decoder.read_bytes()),
                  fixed_decoder_sha256=digest(fixed_decoder.read_bytes()), rates={})
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "programme.192"
        source.write_bytes(words)
        for rate in (16000, 32000):
            data = []
            for decoder in (float_decoder, fixed_decoder):
                raw = Path(tmp) / "out.pcm"
                subprocess.run([decoder.resolve(), "-q", "-no_delay_cmp", str(rate // 1000), source, raw],
                               check=True, capture_output=True)
                if rate == 16000 and not data and digest(raw.read_bytes()) != entry["pcm_sha256"]:
                    raise ValueError("published floating point PCM does not reproduce")
                data.append(np.fromfile(raw, dtype="<i2"))
            if any(x.size != len(rows) * (rate // 50) for x in data):
                raise ValueError("unexpected duration")
            groups = []
            for counter in np.unique(counters):
                ii = np.flatnonzero(counters == counter)
                if len(ii) == 60 and supplied[ii].all():
                    if not np.all(np.diff(ii) == 1):
                        raise ValueError("noncontiguous group")
                    sl = slice(ii[0] * (rate // 50), (ii[-1] + 1) * (rate // 50))
                    groups.append(dict(counter=int(counter), **measure(data[0][sl], data[1][sl])))
            if len(groups) != manifest["fully_supplied_group_count"]:
                raise ValueError("fully supplied group count disagrees with manifest")
            report["rates"][rate] = dict(full_timeline=measure(*data), fully_supplied_groups=groups,
                groups_over_0999_and_no_full_scale=sum(g["pearson_r"] > .999 and not any(g["full_scale_samples"]) for g in groups),
                pcm_sha256=[digest(x.astype("<i2", copy=False).tobytes()) for x in data])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("float_decoder", type=Path)
    parser.add_argument("fixed_decoder", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.float_decoder, args.fixed_decoder), indent=2, allow_nan=False))
