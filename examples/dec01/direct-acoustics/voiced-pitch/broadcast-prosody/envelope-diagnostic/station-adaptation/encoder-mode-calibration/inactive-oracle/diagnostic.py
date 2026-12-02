"""Inside-mask, cross-sideband oracle on source-verified station speech."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
STATION = HERE.parents[1]
ENVELOPE = STATION.parent
PROSODY = ENVELOPE.parent
sys.path[:0] = [str(HERE.parent), str(ENVELOPE), str(PROSODY)]
import calibrate as calibration
import diagnose as oracle
from evaluate import load_module

PIN = '92eccfbd522d323f2c2b717d3d18a608595ae1b8a32377bd71f3ff82e6effa5a'
RATE, HALF = 32000, 320
SIDES = ('upper', 'lower')
PANELS = oracle.PANELS


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def other_mask(target, available):
    chosen = np.zeros_like(target)
    fallback = 0
    spans = sorted(runs(target), key=lambda t: (t[0]-t[1], t[0]))
    assert np.count_nonzero(available) >= np.count_nonzero(target)
    for a, b in spans:
        size = b-a
        separated = available & ~chosen & ~np.r_[False, chosen[:-1]] & ~np.r_[chosen[1:], False]
        proposals = []
        for lo, hi in runs(separated):
            if hi-lo >= size:
                first = np.clip(a, lo, hi-size)
                proposals.append((abs(first-a), first))
        if proposals:
            start = min(proposals)[1]
            chosen[start:start+size] = True
        else:
            candidates = np.flatnonzero(available & ~chosen)
            ix = np.argsort(abs(candidates-(a+b-1)/2), kind='stable')[:size]
            chosen[candidates[ix]] = True
            fallback += 1
    assert chosen.sum() == target.sum() and not (chosen & target).any()
    return chosen, fallback


def native(source, first, total):
    with np.load(source, allow_pickle=False) as npz:
        positions = (20*npz['ticks'].astype('i8')[:, None] + np.arange(20) - first).ravel()
        octets = npz['direct_octets'][:, :, 0].ravel()
        received = npz['direct_octet_mask'][:, :, 0].ravel()
    known = np.zeros(total, bool)
    inactive = known.copy()
    wanted = received & (positions >= 0) & (positions < total)
    coordinates = positions[wanted]
    assert np.unique(coordinates).size == coordinates.size
    known[coordinates] = True
    label = [calibration.LABELS[i].split('/')[2] for i in octets[wanted]]
    inactive[coordinates] = np.array(label) == 'INACTIVE'
    return known, inactive


def window(mask):
    out = np.zeros(len(mask)*HALF)
    ramp = np.sin(np.linspace(0, np.pi/2, HALF//2))**2
    for a, b in runs(mask):
        lo, hi = a*HALF, b*HALF
        out[lo:hi] = 1
        out[lo:lo+len(ramp)] = ramp
        out[hi-len(ramp):hi] = ramp[::-1]
    return out


def arm(source, corrected, mask, reference):
    inside = np.repeat(mask, HALF)
    silent = np.repeat(~source.reshape(-1, HALF).any(axis=1), HALF)
    mixed = source + window(mask) * (corrected-source)
    changed = source.copy()
    rounded = np.rint(mixed[inside])
    clipped = (abs(rounded) > 31456).sum()
    changed[inside] = np.clip(rounded, -31456, 31456).astype('<i2')
    assert not np.any(changed[~inside] != source[~inside]) and not changed[silent].any()
    return dict(estoi=oracle.estoi(reference, changed), signed_pcm_sha256=calibration.sha(changed),
                changed_samples=int(np.count_nonzero(changed != source)), clipped_samples=int(clipped),
                outside_samples_checked=int((~inside).sum()), silent_samples_checked=int(silent.sum()),
                altered_outside_samples=0, altered_silent_samples=0)


def activity(reference, cuts, mask):
    levels = {s: np.sqrt(np.mean(ref.reshape(-1, 640)**2, axis=1)) for s, ref in reference.items()}
    strength = {s: 20*np.log10(np.maximum(1e-30, value/cuts[s])) for s, value in levels.items()}
    x, y = [reference[k].reshape(-1, 640) for k in SIDES]
    x, y = x-x.mean(axis=1, keepdims=True), y-y.mean(axis=1, keepdims=True)
    corr = np.sum(x*y, axis=1)/np.maximum(1e-30, np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1))
    active = {s: v > 0 for s, v in strength.items()}
    both = active['upper'] & active['lower']
    def quant(v):
        return np.quantile(v[mask], [.1, .5, .9]).tolist() if mask.any() else []
    return dict(words=int(mask.sum()), upper_above=int((active['upper'] & mask).sum()),
                lower_above=int((active['lower'] & mask).sum()), both_above=int((both & mask).sum()),
                both_and_correlation_above_070=int((both & mask & (corr > .70)).sum()),
                sideband_correlation_p10_median_p90=quant(corr),
                db_relative_to_threshold_p10_median_p90={k: quant(v) for k,v in strength.items()})


def run_summary(mask):
    return dict(halfwords=int(mask.sum()), run_lengths_halfwords={str(k): v for k, v in sorted(
        Counter(map(int, np.diff(runs(mask), axis=1).ravel())).items())}, mask_sha256=calibration.sha(mask))


def main():
    assert calibration.digest(HERE/'protocol.md') == PIN
    prior = calibration.read(STATION/'results.json')['radio']['lower']['panels']
    panel = load_module('station_windows', PROSODY/'quality-windows/station/measure.py')
    waves, first = panel.signals()
    baseline = waves['graph']
    del waves
    projected = calibration.read(STATION/'held.json')['files']['nov28']['direct']
    physical = calibration.ROOT/projected['path']
    assert calibration.digest(physical) == projected['sha256']
    support, inactive = native(physical, first, len(baseline)//640)
    am = load_module('conditional_am', oracle.AC/'simulcast-validation/sideband-reference/listening/compare.py')
    sides = am.sidebands()
    refs = {p: {s: am.aligned(sides[s], p[0], RATE*(p[1]-p[0])) for s in SIDES} for p in PANELS}
    threshold = {s: np.percentile(np.concatenate([panel.levels(refs[p][s]) for p in PANELS]), 95)*10**(-25/20) for s in SIDES}
    results = {}
    for a,b in PANELS:
        key = f'{a}-{b}'
        src = baseline[a*RATE:b*RATE]
        region = slice(a*50, b*50)
        known, mode = support[region], inactive[region]
        nonsilent = src.reshape(-1, HALF).any(axis=1)
        eligible = np.repeat(known, 2) & nonsilent
        target = np.repeat(mode, 2) & eligible
        control, fallback = other_mask(target, np.repeat(known & ~mode, 2) & nonsilent)
        reference = refs[a,b]
        scores = {}
        for guide, scoring in (SIDES, SIDES[::-1]):
            score = oracle.estoi(reference[scoring], src)
            if scoring == 'lower':
                np.testing.assert_allclose(score, prior[key]['estoi']['received'], rtol=0, atol=1e-10)
            data = {}
            for shift in (0, 5):
                guide_wave = reference[guide] if shift == 0 else am.aligned(sides[guide], a+shift, len(src))
                corrected = oracle.corrected(src.astype(float), guide_wave)
                for name, mask in [('inactive', target), ('other', control), ('all', eligible)]:
                    data[f'{name}_{shift}'] = arm(src, corrected, mask, reference[scoring])
            gains = {k: v['estoi']-score for k, v in data.items()}
            scores[guide] = dict(scored_against=scoring, baseline=score, arms=data, gains=gains,
                                  inactive_fraction_of_whole_gain=gains['inactive_0']/gains['all_0'] if gains['all_0'] else None)
        results[key] = dict(received_words=int(known.sum()), missing_words=int((~known).sum()),
                            silent_baseline_halfwords=int((~nonsilent).sum()), silent_inactive_halfwords=int((np.repeat(mode, 2) & ~nonsilent).sum()),
                            inactive=run_summary(target), other=run_summary(control), fallback_placements=fallback,
                            activity={'inactive': activity(reference, threshold, mode), 'other': activity(reference, threshold, known & ~mode)},
                            scores=scores)
        print('Scored', key, int(target.sum()), flush=True)
    gate = {}
    for side in SIDES:
        primary = [results[f'{a}-{b}']['scores'][side]['gains'] for a,b in PANELS[:2]]
        secondary = [results[f'{a}-{b}']['scores'][side]['gains']['inactive_0'] for a,b in PANELS[2:]]
        weighted = float(np.average(secondary, weights=[b-a for a,b in PANELS[2:]]))
        gate[side] = dict(primary_both_minimum=all(row['inactive_0'] >= .010 for row in primary),
                          primary_both_above_shift=all(row['inactive_0'] > row['inactive_5'] for row in primary),
                          weighted_secondary_gain=weighted)
    passed = all(g['primary_both_minimum'] and g['primary_both_above_shift'] and g['weighted_secondary_gain'] > 0 for g in gate.values())
    case = dict(protocol_sha256=PIN, experiment_sha256=calibration.digest(Path(__file__)),
                calibration_sha256=calibration.digest(HERE.parent/'results.json'),
                baseline_pcm=calibration.sha(baseline), native=projected, first_native_word=first,
                am_iq_sha256=am.am.IQ, weighted_am_npy_sha256=am.REFERENCE_PIN,
                clock='am_12k_sample = 12000 * drm_seconds - 63120 - 326*15/16',
                threshold_reference_rms=threshold, gate=gate, passed=passed, panels=results)
    calibration.save(HERE/'results.json', case)
    print('Decision', passed, gate, flush=True)


if __name__ == '__main__':
    main()
