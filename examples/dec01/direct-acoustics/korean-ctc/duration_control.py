"""Check accidental word agreement with length-matched, independently permuted transcripts."""
import argparse
from pathlib import Path

import numpy as np

from score import ARMS, engine, lex, metric, reference_rows


def exact_words(reference, hypothesis):
    previous = [0] * (len(reference) + 1)
    for word in hypothesis:
        row = [0]
        for index, target in enumerate(reference, 1):
            if word == target:
                row.append(previous[index - 1] + 1)
            else:
                row.append(max(row[-1], previous[index]))
        previous = row
    return previous[-1]


def permutations(lengths, rng, wanted=9999):
    # Near-equal-size strata. No utterance can draw its own reference in a null trial.
    bins = np.array_split(np.argsort(lengths, kind='stable'), 4)
    result = np.empty((wanted, len(lengths)), dtype=np.int32)
    for indices in bins:
        filled = 0
        while filled < wanted:
            draws = np.argsort(rng.random((wanted - filled, len(indices))), axis=1)
            keep = (draws != np.arange(len(indices))).all(axis=1)
            accepted = indices[draws[keep]]
            result[filled:filled + len(accepted), indices] = accepted
            filled += len(accepted)
    if (np.sort(result, axis=1) != np.arange(len(lengths))).any() or (result == np.arange(len(lengths))).any():
        raise ValueError('invalid reference permutation')
    return result


def evaluate(name, sources, seed):
    folder = engine.FOLDERS[name]
    seal = engine.read(folder/'frozen.json')
    refs = reference_rows(name, seal)
    starts = np.asarray([r['start_sample'] for r in seal['utterances']])
    durations = np.asarray([r['end_sample'] for r in seal['utterances']]) - starts
    swaps = permutations(durations, np.random.default_rng(seed))
    result = {}
    for arm in ARMS:
        record = sources[f'{name}-{arm}']
        if record['wav_sha256'] != seal['files'][arm]['sha256']:
            raise ValueError('changed input waveform')
        timed = lex.assigned(record['words'], starts, seal['samples'])
        words = [[w for s in segment if (w := metric.hangul(s))] for segment in timed]
        sim = np.array([[exact_words(r, h) for r in refs] for h in words])
        exact = int(np.trace(sim))
        rotated = sim[np.arange(len(words)), swaps].sum(axis=1)
        exceed = int(np.sum(rotated >= exact))
        result[arm] = dict(matched=exact, null_median=float(np.median(rotated)),
                           null_95=float(np.percentile(rotated,95)), null_max=int(np.max(rotated)),
                           null_equal_or_better=exceed, empirical_tail=(exceed+1)/(len(swaps)+1))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    token_file = engine.WORK/'tokens.json'
    if engine.digest(token_file) != engine.read(engine.WORK/'results.json')['token_sha256']:
        raise ValueError('incorrect blind hypotheses')
    tokens = engine.read(token_file)['sources']
    engine.save(args.out, dict(draws=9999, strata=4, statistic='ordered exact words',
                               kss=evaluate('kss', tokens, 202612028), fleurs=evaluate('fleurs', tokens, 202612029)))
