"""Check stationary-tone frequency recognition over independently varied input levels."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from score import HERE, LABELS, ORIGIN, ROOT, VISIBLE, bank_pass, fingerprint, stock_words


def describe(words, adjacent=None):
    bits = np.unpackbits(words, axis=-1)
    changed = bits[..., :-1, :] != bits[..., 1:, :]
    if adjacent is not None:
        changed = changed[..., adjacent, :]
    return np.concatenate((bits.mean(axis=-2), changed.mean(axis=-2)), axis=-1)


def train(bank, mode_only=False):
    data = np.vstack(bank)
    model = ExtraTreesClassifier(n_estimators=384, max_features=.6, class_weight="balanced", random_state=20261202)
    cols = np.r_[0:8, 176:184] if mode_only else np.arange(352)
    return model.fit(data[:, cols], np.tile(LABELS, len(bank))), cols


def trained_models(encoder, temp):
    bank = [bank_pass(encoder, temp, db, 0, 20 + i * 2 + j, background, describe)
            for i, db in enumerate(range(-5, -42, -3)) for j, background in enumerate((None, -50))]
    return dict(label=train(bank), mode=train(bank, mode_only=True))


def score(data, models):
    rows = [{} for _ in data]
    for key, (model, cols) in models.items():
        votes = model.predict_proba(np.asarray(data)[:, cols])
        for row, prob in zip(rows, votes, strict=True):
            best = prob.argmax()
            row[key] = str(model.classes_[best])
            row[key + '_votes'] = float(prob[best])
    return rows


def broadcast(projection, models):
    with np.load(projection, allow_pickle=False) as z:
        slots = (20 * z["ticks"].astype(np.int64)[:, None] + np.arange(20)).ravel()
        use = z["direct_octet_mask"][..., VISIBLE].all(axis=-1).ravel()
        words = z["direct_octets"][..., VISIBLE].reshape(-1, 22)[use]
    slots = slots[use] - ORIGIN
    result = {}
    for start, end in ((20, 80), (100, 220)):
        rows, data, eligible = [], [], []
        for second in range(start, end, 2):
            left, right = np.searchsorted(slots, [50 * second, 50 * second + 100])
            adjacent = np.diff(slots[left:right]) == 1
            rows.append(dict(start_second=second, observed=int(right - left), adjacent=int(adjacent.sum())))
            if right - left >= 75 and adjacent.sum() >= 60:
                data.append(describe(words[left:right], adjacent))
                eligible.append(rows[-1])
        if data:
            for row, prediction in zip(eligible, score(data, models), strict=True):
                row.update(prediction)
        result[f"{start}-{end}s"] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projection", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    protocol = fingerprint(HERE / "level-protocol.md")
    if protocol != "d5420b64298aa48a5c94d28fc40f5c409487ad620a7fc3ca0175e9132960bbb8":
        raise ValueError("unexpected level protocol")
    encoder = ROOT / "work/evs_gcc_independent/EVS_cod"
    with TemporaryDirectory() as work:
        temp = Path(work)
        models = trained_models(encoder, temp)
        synthetic = []
        for i, db in enumerate((-9.5, -18.5, -27.5, -36.5)):
            for j, background in enumerate((None, -53)):
                detune = (1 if i % 2 == 0 else -1) if j else 0
                test = bank_pass(encoder, temp, db, detune, 90 + 2*i + j, background, describe)
                synthetic.extend(dict(truth=truth, level=db, offset=detune, background=background, **row)
                                 for truth, row in zip(LABELS, score(test, models), strict=True))
    speech = {}
    for source in json.loads((HERE.parent / "issue4-acelp/result.json").read_text())["sources"]:
        name = source['name']
        path = ROOT / 'work/dec01-iq/issue4-acelp/run1' / name / 'speech.192'
        if fingerprint(path) != source['stream_sha256']:
            raise ValueError(f"speech source mismatch {name}")
        words = stock_words(path)
        speech[name] = score([describe(words[i:i+100]) for i in range(0, len(words) - 99, 100)], models)
    radio = broadcast(args.projection, models)
    tones = [row for row in synthetic if row['truth'].isdigit()]
    natural = Counter(r['label'] for rows in speech.values() for r in rows)
    intervals = [[r['label'] for r in rows if 'label' in r] for rows in radio.values()]
    gates = dict(synthetic_bin=sum(r['truth'] == r['label'] for r in tones) >= .9*len(tones),
                 synthetic_1000=all(r['label'] == '1000' for r in tones if r['truth'] == '1000'),
                 speech_false_detections=natural['1000'] < .05 * natural.total(),
                 tone_interval=len(intervals[0]) >= 20 and intervals[0].count('1000') >= .8 * len(intervals[0]),
                 quiet_interval=len(intervals[1]) >= 30 and intervals[1].count('1000') < .05 * len(intervals[1]))
    result = dict(protocol_sha256=protocol, scorer_sha256=fingerprint(Path(__file__)),
                  generator_sha256=fingerprint(HERE/'score.py'), projection_sha256=fingerprint(args.projection),
                  encoder_sha256=fingerprint(encoder), labels=LABELS, synthetic=synthetic, natural_speech=speech,
                  broadcast=radio, gates=gates)
    with args.output.open('x') as out:
        out.write(json.dumps(result, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
