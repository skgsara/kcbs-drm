"""Replay one original broadcast in a fresh directory containing just receiver code, weights and Dream."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq', type=Path, help='the original centered November 28 6140 kHz IQ WAV')
    parser.add_argument('dream', type=Path, help='the working finite-input Dream executable')
    parser.add_argument('output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--glottal-onsets', action='store_true')
    mode.add_argument('--waveform-speech', action='store_true')
    args = parser.parse_args()
    ledger = 'replays.json'
    flag = '--estimate-speech'
    if args.glottal_onsets:
        ledger, flag = 'glottal-replays.json', '--glottal-onsets'
    if args.waveform_speech:
        ledger, flag = 'waveform-replays.json', '--waveform-speech'
    pinned = json.loads((HERE / ledger).read_bytes())['nov28']
    if digest(args.iq) != pinned['source_sha256']:
        raise ValueError('unexpected IQ WAV')
    assets = json.loads((HERE / 'runtime-files.json').read_bytes())
    with TemporaryDirectory() as location:
        stage = Path(location)
        for name, expected in assets.items():
            source = ROOT / name
            if digest(source) != expected:
                raise ValueError(f'different receiver dependency: {name}')
            destination = stage / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        binary = stage / 'build/dream-src/dream'
        binary.parent.mkdir(parents=True)
        shutil.copy2(args.dream, binary)
        shutil.copyfile(args.iq, stage / 'input.wav')
        env = {k:v for k,v in os.environ.items() if not k.startswith('KCBS_') and k != 'PYTHONPATH'}
        env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        with (stage / 'receiver.log').open('w') as log:
            command = [sys.executable, '-B', 'scripts/receive_drm_iq.py', 'input.wav', 'output', flag]
            result = subprocess.run(command, cwd=stage, env=env, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError((stage / 'receiver.log').read_text()[-4000:])
        out = stage / 'output'
        report = json.loads((out / 'report.json').read_bytes())
        projection = digest(out / report['direct_slots']['file'])
        wav = digest(out / report['estimated_speech']['files'][0])
        if projection != pinned['projection_sha256'] or wav != pinned['files'][0]['sha256']:
            raise ValueError('standalone output differs')
        receipt = dict(runtime_manifest_sha256=digest(HERE / 'runtime-files.json'), receiver_files=len(assets),
                       iq_sha256=pinned['source_sha256'], dream_sha256=digest(binary), native_projection_sha256=projection,
                       transition_innovation_sha256=digest(out / report['direct_transition_innovation']['file']),
                       transition_tbe_sha256=digest(out / report['direct_transition_tbe']['file']),
                       observed_transition_tbe_words=report['direct_transition_tbe']['observed_transition_words'],
                       playback_pcm_sha256=wav, consumed_iq_pairs=report['consumed_sample_pairs'],
                       estimated_samples=report['estimated_speech']['estimated_samples'],
                       verified_audio_words=report['audio']['supplied_words'])
        if args.glottal_onsets:
            receipt['glottal_onset_slots'] = report['estimated_speech']['glottal_onset_slots']
            if receipt['glottal_onset_slots'] != pinned['glottal_onset_slots']:
                raise ValueError('different number of directly observed onsets')
        if args.waveform_speech:
            receipt['waveform_profile_sha256'] = report['estimated_speech']['waveform_profile_sha256']
            if receipt['waveform_profile_sha256'] != pinned['waveform_profile_sha256']:
                raise ValueError('different numerical spectral correction')
    with args.output.open('x') as f:
        f.write(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    main()
