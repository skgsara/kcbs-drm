"""Replay the seven registered short inputs and out-of-range controls through the ordinary CLI."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf

import prefix
import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    output = run.WORK / 'integrated'
    output.mkdir()
    samples = output / 'sample-inputs'
    samples.mkdir()
    sources = {name: run.source(name)[0] for name in run.PINS}
    for name, path in sources.items():
        if run.sha(path) != run.PINS[name]:
            raise ValueError(f'changed input {name}')
    comparisons = {}
    for name in prefix.SOURCES:
        old = run.BASE / (name + '-diversity') if name != '173139' else run.BASE / 'receiver/nov19-transition'
        source = Path(run.read(old / 'report.json')['source'])
        if run.sha(source) != prefix.SOURCES[name]:
            raise ValueError(f'changed prefix source {name}')
        if name == '173139':
            path = samples / '173139-54s.cs8'
            count = 54 * 912000 * 2
            with source.open('rb') as original, path.open('xb') as raw:
                chunk = original.read(count)
                if len(chunk) != count:
                    raise ValueError('short raw prefix')
                raw.write(chunk)
        else:
            path = run.WORK / 'prefix/first' / name / ('centered.wav' if name == '3205' else 'original-prefix.wav')
            frames = 54 * sf.info(source).samplerate
            original, rate = sf.read(source, frames=frames, dtype='int16')
            readback, prefix_rate = sf.read(path, dtype='int16')
            if rate != prefix_rate or not np.array_equal(original, readback):
                raise ValueError('short WAV prefix differs from the original samples')
        sources['prefix-' + name] = path
        if name == '3205':
            sources['above-72s'] = source
            sub = samples / '3205-15s.wav'
            sf.write(sub, original[:15*rate], rate, subtype='PCM_16')
            sources['below-20s'] = sub
            sources['below-20s-diversity'] = sub

    def replay(item):
        name, source = item
        cmd = [sys.executable, '-B', str(run.ROOT/'scripts/receive_drm_iq.py'), str(source), str(output/name),
               '--diversity' if name.endswith('-diversity') else '--reacquire', '--dream', str(run.DREAM)]
        if source.suffix == '.cs8':
            cmd.extend(['--sample-rate', '912000'])
        if name in run.RAW:
            cmd.extend(['--waveform-speech', '--estimate-music'])
        with (output/(name+'.log')).open('xb') as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True,
                           env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1'))
        received = run.read(output/name/'report.json')
        print(name, received['status'], flush=True)
        return name, dict(source_sha256=run.sha(source), options=cmd[5:],
                          sample_rate=received['sample_rate_hz'], samples=received['sample_pairs'])

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        comparisons.update(executor.map(replay, sources.items()))
    run.save(output/'commands.json',dict(receiver_sha256=run.sha(run.ROOT/'scripts/receive_drm_iq.py'),
                                          dream_sha256=run.sha(run.DREAM), sources=comparisons))


if __name__ == '__main__':
    main()
