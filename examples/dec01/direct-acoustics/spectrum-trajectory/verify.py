"""Verify repeatability of the fitted weights, forecast WAVs, RF replay and scores."""
import argparse
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work/dec02-spectrum/spectrum-trajectory'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require_equal(observed, expected, label):
    if observed != expected:
        raise ValueError(f'{label} differs')


def verify():
    seal_path = WORK / 'sealed.json'
    fit_path = WORK / 'fit.json'
    donor_path = WORK / 'donors/manifest.json'
    audit_path = WORK / 'audit/receipt.json'
    radio_path = WORK / 'radio-replay/report.json'
    seal = read(seal_path)
    fit = read(fit_path)
    radio = read(radio_path)
    require_equal(digest(HERE / 'protocol.md'), seal['protocol_sha256'], 'protocol')
    require_equal(digest(donor_path), fit['donors_sha256'], 'donors')
    require_equal(digest(fit_path), seal['fit_sha256'], 'fit')
    require_equal(digest(WORK / 'trajectory.npz'), seal['model_sha256'], 'model')
    for filename in ('fit.json', 'trajectory.npz'):
        require_equal(digest(WORK / 'repeat' / filename), digest(WORK / filename), filename)
    checks = {}
    for name, source in seal['sources'].items():
        arms = dict(source['files'])
        arms['released'] = dict(path=source['shipped_file'], sha256=source['shipped_wav_sha256'])
        checks[name] = {}
        for arm, row in arms.items():
            path = ROOT / row['path']
            require_equal(digest(path), row['sha256'], f'{name}/{arm}')
            first = WORK / 'first-pass' / name / path.name
            require_equal(digest(first), row['sha256'], f'first render of {name}/{arm}')
            checks[name][arm] = row['sha256']
    compare = radio['estimates']
    require_equal(compare['projection_sha256'], seal['sources']['nov28']['projection_sha256'], 'fresh RF demodulation')
    require_equal(compare['shipped_wav_sha256'], checks['nov28']['released'], 'fresh RF release WAV')
    require_equal(digest(ROOT / compare['shipped_file']), checks['nov28']['released'], 'released RF samples')
    for arm, row in compare['files'].items():
        require_equal(row['sha256'], checks['nov28'][arm], f'{arm} fresh RF WAV receipt')
        require_equal(digest(ROOT / row['path']), checks['nov28'][arm], f'{arm} fresh RF WAV samples')
    require_equal(digest(WORK / 'acoustic-replay.json'), digest(HERE / 'acoustic.json'), 'acoustic score replay')
    audit = read(audit_path)
    sources = read(donor_path)['sources']
    bw = {mode: sum(row['bandwidth'].get(mode, 0) for row in sources.values()) for mode in ('WB', 'SWB')}
    return {
        'protocol_sha256': seal['protocol_sha256'],
        'donor_protocol_sha256': digest(HERE / 'donor-protocol.md'),
        'donor_manifest_sha256': fit['donors_sha256'],
        'donor_bandwidth_frame_counts': bw,
        'donor_full_replay_sha256': digest(audit_path),
        'donor_full_replay_samples': {k: v['signed_samples_checked'] for k, v in audit.items()},
        'fit_replay_sha256': seal['fit_sha256'],
        'weights_replay_sha256': seal['model_sha256'],
        'forecast_seal_sha256': digest(seal_path),
        'repeated_forecast_wavs': sum(map(len, checks.values())),
        'repeated_source_sha256': checks,
        'solver_maximum_absolute_error': seal['max_abs_error_banded_vs_dense'],
        'nov28_rf_replay': {
            'report_sha256': digest(radio_path),
            'iq_sha256': radio['iq_sha256'],
            'dream_sha256': radio['dream_sha256'],
            'projection_sha256': compare['projection_sha256'],
            'reception': radio['reception'],
            'words': compare['words'],
            'first_word': compare['first_word'],
            'last_word': compare['last_word'],
            'samples': compare['files']['candidate']['samples'],
            'rate': compare['rate'],
            'saturated_samples': compare['files']['candidate']['saturated_samples'],
            'matching_arms': list(checks['nov28']),
        },
        'cepstral_check_sha256': digest(HERE / 'cepstral.json'),
        'acoustic_score_replay_sha256': digest(HERE / 'acoustic.json'),
        'lexical_gate_sha256': digest(HERE / 'lexical/gate.json'),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    receipt = verify()
    with args.output.open('x') as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write('\n')
