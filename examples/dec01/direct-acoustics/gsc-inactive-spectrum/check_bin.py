"""Recompute acoustic checks and preserve time and group while testing the received rank."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from scipy.stats import rankdata
import soundfile as sf

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3] / 'work/dec02-spectrum/gsc-inactive-spectrum'
REG = 'ba1cf934a034045a23ff48abc358d8a1013540e29e2c4d1ed9518486fe882fc2'
ARCHIVE = 'd2cd436dba7c30abfbb395dd27caebebf6a37b37f3ac472d80cca2f1b4300a8e'
ORIGIN = 2634849060
HALF = np.arange(256) + .5
BASIS = np.sqrt(2 / 256) * np.cos((np.pi / 256) * HALF[:, None] * HALF)
WORD = np.arange(256)


def digest(path):
    with path.open('rb') as fd:
        return file_digest(fd, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def coefficients(am, offsets):
    return am[offsets[:, None] + WORD] @ BASIS.T


def evidence(spectrum, bins):
    group_values = spectrum[np.arange(len(bins))[:, None], (bins // 16 * 16)[:, None] + np.arange(16)]
    group_level = np.linalg.norm(group_values, axis=1)
    if not np.all(group_level > 1e-14):
        raise ValueError('Unexpected word with zero AM energy')
    ranks = bins % 16
    normalized = group_values / group_level[:, None]
    return normalized, normalized[np.arange(len(ranks)), ranks], group_level


def check_values(got, expected):
    for key, value in got.items():
        np.testing.assert_allclose(value, expected[key], rtol=0, atol=1e-11)


def check_wav(path, local, bins, amplitude):
    rate, pcm = wavfile.read(path)
    frames = np.zeros((950, 256), np.int16)
    frames[local] = np.rint(BASIS[bins] * amplitude[:, None]).astype(np.int16)
    assert rate == 12800 and pcm.dtype == np.int16
    np.testing.assert_array_equal(frames.ravel(), pcm)


def bin_specificity(spectrum, bins):
    normalized, selected, _ = evidence(spectrum, bins)
    magnitude = np.abs(normalized)
    matched = float(np.mean(np.abs(selected)))
    comparison = float(np.mean((magnitude.sum(axis=1) - np.abs(selected)) / 15))
    means = []
    for group in (7, 8):
        idx = np.flatnonzero(bins // 16 == group)
        ranks = bins[idx] % 16
        order = np.arange(len(idx))
        means.append(np.array([magnitude[idx, ranks[(order-shift) % len(idx)]].sum()
                               for shift in order]) / len(bins))
    table = means[0][:, None] + means[1]
    np.testing.assert_allclose(table[0, 0], matched, atol=1e-14, rtol=0)
    num = int(np.count_nonzero(table >= table[0, 0] - 1e-13))
    tail = num / table.size
    return dict(matched=matched, other_fifteen_mean=comparison, shift_count=table.size,
                at_least_matched=num, tail_fraction=tail, peak=float(table.max()),
                passes=bool(matched > comparison and tail <= .025))


def level_check(spectrum, bins, signed):
    _, _, envelope = evidence(spectrum, bins)
    val = spectrum[np.arange(len(bins)), bins]
    if not np.all(val != 0):
        raise ValueError('Unexpected zero reference coefficient')
    x, y, g = np.log(np.abs(signed)), np.log(np.abs(val)), np.log(envelope)
    design = np.column_stack((np.ones(len(g)), g))
    residual = lambda v: v - design @ np.linalg.lstsq(design, v, rcond=None)[0]
    return dict(log_magnitude_pearson=float(np.corrcoef(x, y)[0,1]),
                magnitude_spearman=float(np.corrcoef(rankdata(x), rankdata(y))[0,1]),
                signed_coefficient_cosine=float(signed @ val / (np.linalg.norm(signed)*np.linalg.norm(val))),
                log_am_band_norm_pearson=float(np.corrcoef(x, g)[0,1]),
                partial_correlation_conditioned_on_log_am_band_norm=float(np.corrcoef(residual(x), residual(y))[0,1]))


def run():
    assert digest(HERE/'bin-control.md') == REG
    report_dir = WORK/'ordinary-final-nov28'
    report = read(report_dir/'report.json')
    archive = report_dir/report['direct_gsc_inactive_pulses']['file']
    assert digest(archive) == ARCHIVE
    direct = report_dir/report['direct_slots']['file']
    seal = read(HERE/'midpoint-seal.json')
    assert digest(direct) == seal['normal_direct_sha256'] and ORIGIN == seal['origin']
    with np.load(archive, allow_pickle=False) as z:
        coords = 20*z['ticks'].astype(np.int64) + z['slots']
        bins = z['physical_bin'].copy()
        sign = z['pulse'].copy()
        total = z['final_core_bound_mask']
        gains = z['difference_bounds'].astype(float).mean(axis=1)
        np.testing.assert_array_equal(z['center_hz'], (bins+.5)*25)
        np.testing.assert_array_equal(bins, 16*z['group'].astype(int) + z['rank'])
    with np.load(direct, allow_pickle=False) as z:
        ticks = z['ticks']
        r, j = np.searchsorted(ticks, coords//20), coords%20
        np.testing.assert_array_equal(ticks[r],coords//20)
        if not z['direct_octet_mask'][r,j,29].all():
            raise ValueError('Missing on-air signed pulse')
        np.testing.assert_array_equal(sign,np.where(z['direct_octets'][r,j,29]>>7,-1,1))
    am_path = WORK.parent/'simulcast-validation/comparison/6100.wav'
    older = read(HERE/'results.json')
    bounds = read(HERE/'midpoint-results.json')
    assert digest(am_path) == older['fixed_am_reference_sha256'] == bounds['am_sha256']
    pcm, rate = sf.read(am_path)
    assert rate==12000 and pcm.ndim==1
    am = resample_poly(pcm, 16, 15)
    records = {}
    for a, b in ((57,76),(95,114)):
        key = f'{a}-{b}'
        clocks = coords-ORIGIN
        idx = np.flatnonzero((clocks>=50*a)&(clocks<50*b))
        times = clocks[idx]*256 - round((5.26 + 326/12800)*12800)
        physical = bins[idx]
        signs = sign[idx]
        spec = coefficients(am, times)
        late = coefficients(am, times+64000)
        for kind, source, shift in [('matched',spec,0),('five_seconds_late',late,0),('half',spec,len(idx)//2)]:
            _, picks, _ = evidence(source,np.roll(physical,shift))
            check_values(dict(signed=float(np.mean(picks*np.roll(signs,shift))),magnitude=float(np.mean(abs(picks)))),
                         older['fixed_am'][key][kind])
        if a==57:
            check_wav(HERE/'nov28-57-76-signed-innovation.wav', clocks[idx]-50*a, physical, .8*32767*signs)
        eligible = total[idx]
        selected = idx[eligible]
        signed = gains[selected]
        exact_bins = bins[selected]
        check_wav(HERE/f'nov28-{key}-core-midpoints.wav',clocks[selected]-50*a,exact_bins,signed)
        for kind, source, shift in [('matched',spec,0),('five_seconds_late',late,0),
                                    ('shifted_fields',spec,len(selected)//2)]:
            levels = level_check(source[eligible],np.roll(exact_bins,shift),np.roll(signed,shift))
            old = bounds['windows'][key][kind]
            check_values({field:value for field,value in levels.items() if field in old},old)
        records[key]=dict(native_words=len(idx),whole_core_words=len(selected),
                          relative_bin=bin_specificity(spec, physical),midpoint_level=level_check(spec[eligible],exact_bins,signed))
    return dict(protocol_sha256=REG,program_sha256=digest(Path(__file__)),source_archive_sha256=ARCHIVE,
                windows=records,both_pass=all(v['relative_bin']['passes'] for v in records.values()),
                independently_matched_waveform_samples=3*950*256,
                earlier_unit_and_midpoint_controls_independently_match=True)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=run()
    with args.output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')
