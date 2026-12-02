"""Estimate acoustic evidence from both observable TCX pitch-field placements."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from predict import BASE, GRID, HZ, ROOT, VISIBLE, WORK, digest, fit, path, periods, raw, sonify, write_json
sys.path.insert(0, str(ROOT / 'scripts'))
import kcbs_music_repeat_rate as rt
from evs_direct_tcx_pitch import _lag


def bank():
    proximity = np.empty((256, len(GRID)), np.uint8)
    for octet in range(256):
        bins = []
        for flag, low, high in ((0x10, (octet & 15) * 32, (octet & 15) * 32 + 31),
                                (0x08, (octet & 7) * 64, (octet & 7) * 64 + 63)):
            if not octet & flag:
                bins.append(np.full(len(GRID), 3))
                continue
            lower, upper = 12800 / _lag(high), 12800 / _lag(low)
            distance = 1200 * np.maximum.reduce([np.zeros(len(GRID)), np.log2(lower / HZ), np.log2(HZ / upper)])
            bins.append(np.searchsorted([50., 150.], distance, side='left'))
        proximity[octet] = 4 * bins[0] + bins[1]
    return proximity


def flags(words):
    octets = words[:, 6]
    tcx = (words[:, 0] & 252) == 252
    return np.where(tcx, (octets >> 3) & 3, 0)


def train(categories):
    donors = BASE / 'music-donor-spectrum/donors'
    manifest = fit.load(donors / 'manifest.json', fit.prior.DONORS)
    true = np.zeros((4, 16))
    shuffled = np.zeros_like(true)
    receipts = {}
    rng = np.random.default_rng(721893)
    for name, row in sorted(manifest['sources'].items()):
        with np.load(fit.prior.verified(donors / row['file'], row['sha256'])) as z:
            words, pcm = z['words'], z['stock']
        if raw(words) != row['words_sha256'] or raw(pcm) != row['stock_pcm_sha256']:
            raise ValueError('donor hash mismatch')
        f, s, amp = periods(pcm, 32000)
        pattern = flags(words)
        good = (s >= .55) & (amp > amp.max() * 10 ** (-50 / 20)) & (pattern > 0)
        if not np.any(good):
            receipts[name] = [0, 0, 0]
            continue
        weight = 1000 / np.count_nonzero(good)
        receipts[name] = []
        for g in (1, 2, 3):
            include = good & (pattern == g)
            pitch = 69 + 12 * np.log2(f[include] / 440)
            nearest = np.abs(pitch[:, None] - GRID).argmin(axis=1) if len(pitch) else np.array([], int)
            obs = words[include, 6]
            true[g] += weight * np.bincount(categories[obs, nearest], minlength=16)
            for _ in range(31):
                shuffled[g] += weight / 31 * np.bincount(categories[obs, rng.permutation(nearest)], minlength=16)
            receipts[name].append(len(obs))
    ratio = np.clip((true + 1) / (shuffled + 1), .125, 8.)
    return ratio, receipts


def snapshots():
    for name, source, pin, start, n, word_pin in fit.inputs():
        yield name, source, pin, start, n, word_pin
        if name in ('3205', '6140'):
            yield name + '-next', source, pin, start + n, n, None


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    categories = bank()
    ratio, training = train(categories)
    meta = json.loads((WORK / 'forecast/forecast.json').read_bytes())['forecasts']
    next_meta = json.loads((WORK / 'album/continuation/forecast.json').read_bytes())['forecasts']
    model_file = ROOT / 'models/kcbs-music-repeat-rate-v1.npz'
    model = rt.load_model(fit.prior.verified(model_file, '92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053'))
    ledger = {}
    for name, src, pin, first, count, word_pin in snapshots():
        with np.load(fit.prior.verified(src, pin)) as source:
            coordinate = (source['ticks'][:, None] * 20 + np.arange(20)).ravel()
            selected = (coordinate >= first) & (coordinate < first + count)
            words = source['direct_octets'].reshape(-1, 33)[selected]
            mask = source['direct_octet_mask'].reshape(-1, 33)[selected]
        if not np.array_equal(coordinate[selected], np.arange(first, first + count)) or not np.all(mask == VISIBLE):
            raise ValueError('missing native receive coordinates')
        if word_pin and raw(words) != word_pin:
            raise ValueError('visible word digest changed')
        pattern = flags(words)
        score = np.vstack([scores for _, scores, _ in rt.scores(words, model)])
        emission = np.sqrt(ratio[pattern[:, None], categories[words[:,6]]])
        waves = dict(baseline=path(score), ordered=path(score * emission), shifted=path(score * np.roll(emission, 100, axis=0)))
        if name.endswith('-next'):
            rec = next_meta[name.split('-')[0]]
            old = WORK / 'album/continuation' / rec['file']
        else:
            rec = meta[name]
            old = WORK / 'forecast' / rec['file']
        with np.load(fit.prior.verified(old, rec['sha256'])) as candidate:
            np.testing.assert_array_equal(waves['baseline'], candidate['sequence'])
            np.testing.assert_array_equal(sonify(waves['baseline']), candidate['waveform'])
        file = out / (name+'.npz')
        np.savez_compressed(file, **waves, pattern=pattern)
        ledger[name] = dict(file=file.name, sha256=digest(file), projection_sha256=pin, start=int(first),
                            counts=np.bincount(pattern, minlength=4).tolist(), words_sha256=raw(words))
    for a, b in [('3205', '6140'), ('3205-next', '6140-next'), ('mixed-a', 'mixed-b'), ('fresh-a', 'fresh-b')]:
        if ledger[a]['sha256'] != ledger[b]['sha256']:
            raise ValueError('independent RF forecasts differ')
    write_json(out / 'forecast.json', dict(protocol_sha256=digest(HERE/'protocol.md'), code_sha256=digest(Path(__file__)),
                                           training_counts=training, likelihood_ratios=ratio.tolist(), forecasts=ledger))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('fresh_output', type=Path)
    run(p.parse_args().fresh_output)
