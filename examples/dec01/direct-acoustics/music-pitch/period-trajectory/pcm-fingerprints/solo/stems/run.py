"""Freeze native inputs and score the registered Mother’s Voice source comparison."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2] / 'performance-stems'
sys.path.insert(0, str(BASE))
from pitches import FIELD, OUT as CAL, checked, mono16, pitches, read, save, sha
from score import bootstrap, combine_contrasts, passes, summarize, trials, two_roles

PROTOCOL = 'ba7dd365c7e47454e317d70ff3b315f48743b093e5bd175e13ee8d43a5bb72f7'
PREVIOUS = 'd86179aea89756b89fe4a6f23c24f8b813763f31448e945b753dbfb617a090a0'
REFERENCE = '201767fd7f877f1561dea1c0a0794fbe331fca0eb1cdbf674445fc95ec7cf7be'
OUT = FIELD / 'music-period-trajectory/pcm-fingerprints/solo/stems'
NORMAL = FIELD / 'programme-listening/nov19-solo-reacquire'
ESTIMATOR = FIELD / 'nov19-received-period/173139/estimated-repeat-rate'
SECTIONS = {'first-half': (0, 2750), 'second-half': (55, 2750), 'adjacent': (110, 750)}
CLOCK = 147.95
CROP = 144
ARMS = ('signed', 'ordered', 'ordered_tcx', 'oscillator', 'oscillator_tcx')
ROLES = ('voice', 'bass')


def register():
    checked(HERE / 'protocol.md', PROTOCOL)
    OUT.mkdir(parents=True, exist_ok=True)


def native():
    base = read(HERE.parent / 'queries.json')
    rep = read(checked(NORMAL / 'report.json', base['normal_report']))
    tone = read(ESTIMATOR / 'report.json')
    assert base['iq_sha256'] == rep['iq_sha256']
    assert base['projection'] == tone['projection_sha256'] == rep['music']['projection_sha256']
    assert rep['music']['period_model_sha256'] == tone['model_sha256']
    w, osc = rep['music']['files'][0], tone['files'][0]
    for key in ('first_native_tick', 'first_slot', 'received_ranges', 'timeline_slots'):
        assert w[key] == osc[key]
    origin = 20*w['first_native_tick'] + w['first_slot']
    assert base['first_native_word'] == origin
    path = checked(NORMAL / w['file'], base['whole_listening_files'][w['file']])
    oscpath = checked(ESTIMATOR / osc['file'], osc['sha256'])
    trackpath = checked(ESTIMATOR / tone['track_file'], tone['track_sha256'])
    words = w['timeline_slots']
    obs = np.zeros(words, bool)
    for i, length in w['received_ranges']:
        obs[i:i+length] = True
    with np.load(trackpath, allow_pickle=False) as track:
        ix = track['native_word'].astype('i8') - origin
        np.testing.assert_array_equal(np.flatnonzero(obs), ix)
        ordered = np.full(words, np.nan)
        tcx = np.zeros(words, bool)
        ordered[ix] = track['repeat_hz']
        tcx[ix] = track['tcx_support']
    signed = {}
    for label, src in [('mixed', path), ('oscillator', oscpath)]:
        sr, sig = wavfile.read(src)
        assert sr == 32000 and sig.dtype == np.int16 and sig.shape == (words*640,)
        assert not np.any(sig.reshape(words, 640)[~obs])
        signed[label] = sig
    assert int(obs.sum()) == base['total_received_words']
    for name, (start, n) in SECTIONS.items():
        i = 50*start
        assert int(obs[i:i+n].sum()) == base['panels'][name]['received_words']
    out = OUT / 'native.npz'
    np.savez(out, **signed, ordered=ordered, tcx=tcx, observed=obs)
    seal = dict(protocol=PROTOCOL, native_sha256=sha(out), normal_report=base['normal_report'],
                oscillator_report=sha(ESTIMATOR/'report.json'), native_first=origin, iq_sha256=base['iq_sha256'],
                projection=base['projection'], mixed_sha256=sha(path), oscillator_sha256=sha(oscpath),
                periods_sha256=sha(trackpath), whole_received_words=int(obs.sum()), timeline_words=words)
    save(OUT/'native.json', seal)
    save(HERE/'native.json', seal)


def separate_reference():
    import torch
    import torchaudio
    import separate
    opened = read(OUT/'native.json')
    checked(OUT/'native.npz', opened['native_sha256'])
    model_path = checked(CAL/'demucs.pt', separate.MODEL_HASH)
    source = checked(FIELD/'nov19-received-period/reference/173139-audio.wav', REFERENCE)
    torch.set_num_threads(2)
    model = torchaudio.models.hdemucs_high(sources=['drums', 'bass', 'other', 'vocals'])
    model.load_state_dict(torch.load(model_path, map_location='cpu', weights_only=True))
    model.eval()
    mixed = separate.ffread(source, start=CROP, duration=132)
    voice, bass = separate.separate(model, mixed)
    assert mixed.shape == (132*44100, 2) and np.isfinite(voice).all() and np.isfinite(bass).all()
    dest = OUT/'separated.npz'
    np.savez(dest, voice=voice, bass=bass, mix=mixed.mean(1))
    save(OUT/'reference.json', dict(protocol=PROTOCOL, native_seal=sha(OUT/'native.json'),
         reference_sha256=REFERENCE, crop=[CROP, CROP+132], rate=44100, samples=len(mixed),
         model_sha256=sha(model_path), stem_sha256=sha(dest), separator_code_sha256=sha(BASE/'separate.py')))


def envelope(sig, start, n):
    first = round(start*16000)
    frames = sig[first:first+n*320].reshape(n, 320)
    freq = np.fft.rfftfreq(320, 1/16000)
    spec = np.fft.rfft(frames * np.hanning(320), axis=1)
    power = (np.abs(spec[:, (freq >= 300) & (freq <= 3000)])**2).sum(axis=1)
    return 10*np.log10(np.maximum(1e-20, power.reshape(-1, 10).mean(axis=1)))


def query():
    seal = read(OUT/'native.json')
    rows = {}
    with np.load(checked(OUT/'native.npz', seal['native_sha256']), allow_pickle=False) as inp:
        mixed = resample_poly(inp['mixed'].astype(float)/32768, 1, 2).astype('f4')
        osc = resample_poly(inp['oscillator'].astype(float)/32768, 1, 2).astype('f4')
        for key, (start, n) in SECTIONS.items():
            segment = slice(start*50, start*50+n)
            observed = inp['observed'][segment]
            tcx = inp['tcx'][segment]
            ordered = inp['ordered'][segment]
            signed = np.where(observed, pitches(mixed, start, n, 'query'), np.nan)
            oscillator = np.where(observed, pitches(osc, start, n, 'query'), np.nan)
            dest = OUT/f'query-{key}.npz'
            np.savez(dest, observed=observed, signed=signed, ordered=ordered, oscillator=oscillator,
                     ordered_tcx=np.where(tcx, ordered, np.nan), oscillator_tcx=np.where(tcx, oscillator, np.nan),
                     mixed_db=envelope(mixed, start, n))
            rows[key] = sha(dest)
            print('native pitch', key, flush=True)
    save(OUT/'query.json', dict(protocol=PROTOCOL, native_seal=sha(OUT/'native.json'), rows=rows,
                               pyin_code_sha256=sha(BASE/'pitches.py')))


def target():
    ref = read(OUT/'reference.json')
    rows = {}
    with np.load(checked(OUT/'separated.npz', ref['stem_sha256']), allow_pickle=False) as z:
        mix, voc, bass = [mono16(z[key]) for key in ('mix', 'voice', 'bass')]
    for key, (start, n) in SECTIONS.items():
        pos = CLOCK + start - CROP
        dest = OUT/f'target-{key}.npz'
        np.savez(dest, voice=pitches(voc, pos, n, 'voice', mix), bass=pitches(bass, pos, n, 'bass', mix),
                 voice_db=envelope(voc, pos, n), accompaniment_db=envelope(mix-voc, pos, n))
        rows[key] = sha(dest)
        print('source pitch', key, flush=True)
    save(OUT/'target.json', dict(protocol=PROTOCOL, reference_seal=sha(OUT/'reference.json'), rows=rows,
                                pyin_code_sha256=sha(BASE/'pitches.py')))


def partial(query, wished, other):
    """Pearson correlation after removal of intercept and other-source level."""
    design = np.c_[np.ones(len(other)), other]
    pair = np.column_stack([query, wished])
    residual = pair-design @ np.linalg.lstsq(design, pair, rcond=None)[0]
    if np.any(np.std(residual, axis=0) == 0):
        return None
    return float(np.corrcoef(residual.T)[0, 1])


def dynamics(keys, arrays):
    roles = ('voice_db', 'accompaniment_db')
    totals = {}
    bins = {key:int(arrays[key][0]['observed'].reshape(-1, 10).all(1).sum()) for key in keys}
    for pos, role in enumerate(roles):
        candidate = []
        other = roles[1-pos]
        for key in keys:
            q, _ = arrays[key]
            mask = q['observed'].reshape(-1, 10).all(1)
            candidate.append(q['mixed_db'][mask])
        result = {}
        for label, shift in [('match', 0), ('early', 10), ('late', -10)]:
            wanted, rest = [], []
            for key in keys:
                q, r = arrays[key]
                mask = q['observed'].reshape(-1, 10).all(1)
                wanted.append(np.roll(r[role], shift)[mask])
                rest.append(np.roll(r[other], shift)[mask])
            result[label] = partial(np.concatenate(candidate), np.concatenate(wanted), np.concatenate(rest))
        totals[role] = result
    return dict(eligible_bins=bins, partial_pearson=totals)


def analyze(keys, arrays, calibration):
    by_arm = {}
    for arm in ARMS:
        contrast = combine_contrasts([two_roles(arrays[k][0][arm], arrays[k][1]['voice'], arrays[k][1]['bass'])
                                     for k in keys])
        by_arm[arm] = {'distinct_roles':contrast}
        for i, role in enumerate(ROLES):
            groups = [trials(arrays[k][0][arm], arrays[k][1][role]) for k in keys]
            total = summarize(groups)
            supported = sum(g['match'][:, 0].any() for g in groups)
            passed = passes(total, supported, len(keys), False) and calibration[role]['passed']
            distinct = contrast[role]['joint_words']
            leads = (distinct >= 25 and
                     contrast[role]['fraction'] - contrast[ROLES[1-i]]['fraction'] >= .15)
            attributed = passed and all(c['passed'] for c in calibration.values()) and leads
            by_arm[arm][role] = dict(results=total, passed_time_pitch=bool(passed), source_attributable=bool(attributed),
                eligible_sections=int(supported), bootstrap=bootstrap(groups))
    return by_arm


def score():
    cq, cr = read(OUT/'query.json'), read(OUT/'target.json')
    assert cq['protocol'] == cr['protocol'] == PROTOCOL
    calibrated = read(checked(BASE/'results.json', PREVIOUS))
    calibration = calibrated['calibration']['by_known_role']
    assert len(calibrated['calibration']['tracks']) == 16
    arrays = {}
    coverage = {}
    for key, (start, n) in SECTIONS.items():
        with np.load(checked(OUT/f'query-{key}.npz', cq['rows'][key]), allow_pickle=False) as q0, \
             np.load(checked(OUT/f'target-{key}.npz', cr['rows'][key]), allow_pickle=False) as r0:
            q, r = dict(q0), dict(r0)
        assert q['observed'].shape == (n,) and q['mixed_db'].shape == (n//10,)
        arrays[key] = q, r
        coverage[key] = dict(elapsed_start=start, archive_start=CLOCK+start, words=n, observed=int(q['observed'].sum()),
                            query={a:int(np.isfinite(q[a]).sum()) for a in ARMS},
                            reference={a:int(np.isfinite(r[a]).sum()) for a in ROLES})
    panels = {name:[name] for name in SECTIONS}
    panels['primary'] = ['first-half', 'second-half']
    results = {k:analyze(seq, arrays, calibration) for k, seq in panels.items()}
    energy = {k:dynamics(seq, arrays) for k, seq in panels.items()}
    e = energy['primary']
    for role, vals in e['partial_pearson'].items():
        good_halves = all(energy[k]['partial_pearson'][role]['match'] > 0 for k in panels['primary'])
        enough = sum(e['eligible_bins'].values()) >= 100 and min(e['eligible_bins'].values()) >= 25
        vals['passed_timing_association'] = bool(enough and vals['match'] >= .30 and
                                  vals['match'] - max(vals['early'], vals['late']) >= .15 and good_halves)
    report = dict(protocol=PROTOCOL, code=sha(__file__), parent_calibration_sha256=PREVIOUS,
                  parent_score_code_sha256=sha(BASE/'score.py'), calibration=calibration,
                  native=read(OUT/'native.json'), reference=read(OUT/'reference.json'), query=cq, targets=cr,
                  coverage=coverage, pitch_results=results, energy_results=energy)
    save(HERE/'results.json', report)
    save(OUT/'results.json', report)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=['native', 'query', 'reference', 'target', 'score'])
    register()
    steps = dict(native=native, query=query, reference=separate_reference, target=target, score=score)
    steps[cli.parse_args().action]()
