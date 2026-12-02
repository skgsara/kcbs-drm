"""Identify a steady audio frequency from the distribution of 22 received EVS octets."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
VISIBLE = np.arange(33) % 3 != 1
TONES = tuple(range(250, 3501, 125))
LABELS = tuple(map(str, TONES)) + ("silence", "noise")
ORIGIN = 25463983 * 60


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def stock_words(path):
    rows = np.fromfile(path, "<u2").reshape(-1, 266)
    if not np.all(rows[:, :2] == [0x6b21, 264]):
        raise ValueError("expected continuous 13.2 kb/s G.192")
    received = rows[:, 2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(received, [0x7f, 0x81]).all():
        raise ValueError("unexpected G.192 bits")
    return np.packbits(received == 0x81, axis=1)


def features(words):
    return np.unpackbits(words, axis=-1).mean(axis=-2)


def bank_pass(encoder, temp, db, detune, seed, background=None, extract=features):
    rng = np.random.default_rng([20261202, seed])
    time = np.arange(3 * 32000) / 32000
    classes = rng.permutation(LABELS).tolist()
    amp = 32767 * 10 ** (db / 20)
    pcm = temp / "input.pcm"
    with pcm.open("wb") as file:
        for label in classes:
            if label == "silence":
                x = np.zeros(len(time))
            elif label == "noise":
                x = np.clip(rng.normal(0, 1 / 3, len(time)), -1, 1)
            else:
                x = np.sin(2 * np.pi * (int(label) + detune) * time + rng.uniform(0, 2 * np.pi))
            signal = amp * x
            if background is not None and label.isdigit():
                signal += rng.normal(0, 32767 * 10 ** (background / 20), len(time))
            file.write(np.rint(np.clip(signal, -32768, 32767)).astype("<i2").tobytes())
    stream = temp / "encoded.192"
    subprocess.run([encoder, "-q", "-max_band", "SWB", "13200", "32", pcm, stream],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    words = stock_words(stream)
    # The reference encoder may append a flush frame. All interior boundaries
    # and complete three-second segments are indexed from the start of input.
    count = len(classes) * 150
    if not count <= len(words) <= count + 1:
        raise ValueError("unexpected stock encoder duration")
    frames = words[:count].reshape(len(classes), 150, -1)[:, 50:]
    return extract(frames)[[classes.index(label) for label in LABELS]]


def predict(x, bank):
    dist = np.square(bank - x).sum(axis=-1).min(axis=0)
    mode = np.square(bank[..., :8] - x[:8]).sum(axis=-1).min(axis=0)
    first = int(np.argmin(dist))
    return dict(label=LABELS[first], mode_only=LABELS[int(np.argmin(mode))],
                squared_distance=float(dist[first]), distances=dist.tolist())


def broadcast(projection, bank):
    with np.load(projection, allow_pickle=False) as z:
        slots = (20 * z["ticks"].astype(np.int64)[:, None] + np.arange(20)).ravel()
        use = z["direct_octet_mask"][..., VISIBLE].all(axis=-1).ravel()
        words = z["direct_octets"][..., VISIBLE].reshape(-1, 22)[use]
    slots = slots[use] - ORIGIN
    results = {}
    for start, stop in ((20, 80), (100, 220)):
        rows = []
        for second in range(start, stop, 2):
            left, right = np.searchsorted(slots, [50 * second, 50 * second + 100])
            row = dict(start_second=second, observed=int(right - left))
            if right - left >= 75:
                row.update(predict(features(words[left:right]), bank))
            rows.append(row)
        results[f"{start}-{stop}s"] = rows
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projection", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    protocol = fingerprint(HERE / "protocol.md")
    if protocol != "1356d4997bd30408d90fef830ecf64d21e2e628ed7bc1d7b8aae56fc944aea42":
        raise ValueError("unexpected protocol")
    encoder = ROOT / "work/evs_gcc_independent/EVS_cod"
    with TemporaryDirectory() as work:
        temp = Path(work)
        bank = np.stack([bank_pass(encoder, temp, db, 0, i) for i, db in enumerate((-12, -22, -32))])
        synth = []
        for i, (db, offset) in enumerate(((-17, 0), (-27, 0), (-17, 1), (-27, -1)), 3):
            test = bank_pass(encoder, temp, db, offset, i)
            synth.extend(dict(truth=label, db=db, offset=offset, **predict(row, bank))
                         for label, row in zip(LABELS, test, strict=True))
    pins = json.loads((HERE.parent / "issue4-acelp/result.json").read_text())["sources"]
    speech = {}
    for pin in pins:
        name = pin["name"]
        path = ROOT / "work/dec01-iq/issue4-acelp/run1" / name / "speech.192"
        if fingerprint(path) != pin["stream_sha256"]:
            raise ValueError(f"speech source mismatch {name}")
        words = stock_words(path)
        speech[name] = [predict(features(words[i:i + 100]), bank) for i in range(0, len(words) - 99, 100)]
    radio = broadcast(args.projection, bank)
    tone = [r for r in synth if r['truth'].isdigit()]
    speech_counts = Counter(r['label'] for rows in speech.values() for r in rows)
    good = [[r for r in rows if 'label' in r] for rows in radio.values()]
    gates = dict(synthetic_bin=sum(r['truth'] == r['label'] for r in tone) >= .9 * len(tone),
                 synthetic_1000=all(r['label'] == '1000' for r in tone if r['truth'] == '1000'),
                 speech_false_detections=speech_counts['1000'] < .05 * speech_counts.total(),
                 tone_interval=len(good[0]) >= 20 and sum(r['label'] == '1000' for r in good[0]) >= .8 * len(good[0]),
                 quiet_interval=len(good[1]) >= 30 and sum(r['label'] == '1000' for r in good[1]) < .05 * len(good[1]))
    result = dict(protocol_sha256=protocol, scorer_sha256=fingerprint(Path(__file__)), encoder_sha256=fingerprint(encoder),
                  projection_sha256=fingerprint(args.projection), labels=LABELS, mean_bit_templates=bank.tolist(),
                  synthetic=synth, speech=speech, broadcast=radio, gates=gates)
    with args.output.open('x') as out:
        out.write(json.dumps(result, allow_nan=False, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
