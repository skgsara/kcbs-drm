"""Score float/fixed EVS agreement on two independent, reproducible compositions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import correlate, correlation_lags

RATE = 32000
SECONDS = 24
GROUP = 38400  # 60 frames of 20 ms at 32 kHz
MAX_LAG = 2560  # 80 ms on either side of zero
GROUP_GATE = 0.999
ROOT = Path(__file__).resolve().parents[3]


def compose(notes, beat, bass, seed):
    """Mix pitched voices, a changing bass, and short percussion attacks."""
    rng = np.random.default_rng(seed)
    time = np.arange(RATE * SECONDS) / RATE
    signal = np.zeros_like(time)
    for onset in np.arange(0, SECONDS, beat):
        n = round(onset / beat)
        segment = slice(round(onset * RATE), min(len(time), round((onset + 1.7 * beat) * RATE)))
        dt = time[segment] - onset
        envelope = np.minimum(1, np.maximum(dt, 0) / .008) * np.exp(-dt / (.52 * beat))
        hz = 440 * 2 ** ((notes[n % len(notes)] - 69) / 12)
        signal[segment] += envelope * (
            np.sin(2*np.pi*hz*dt + .18*np.sin(2*np.pi*6*dt)) + .26*np.sin(4*np.pi*hz*dt)
            + .12*np.sin(6*np.pi*hz*dt) + .04*np.sin(10*np.pi*hz*dt))
        signal[segment] += .45 * envelope * np.sin(2*np.pi*(hz * 1.5)*dt)
        if n % 2 == 0:
            low = 440 * 2 ** ((bass[(n // 2) % len(bass)] - 69) / 12)
            signal[segment] += .75 * envelope * np.sin(2*np.pi*low*dt)
        noise = rng.normal(size=len(dt))
        signal[segment] += .09 * np.exp(-dt / .027) * np.diff(noise, prepend=0)
    return np.rint(signal * (20500 / np.max(np.abs(signal)))).astype('<i2')


def overlap(x, y, lag):
    start_x, start_y = max(0, lag), max(0, -lag)
    size = min(len(x) - start_x, len(y) - start_y)
    return x[start_x:start_x + size], y[start_y:start_y + size]


def pearson(x, y):
    return float(np.corrcoef(x, y)[0, 1])


def compare(x, y):
    correlation = correlate(x - x.mean(), y - y.mean(), mode='full', method='fft')
    lags = correlation_lags(len(x), len(y))
    allowed = np.flatnonzero(np.abs(lags) <= MAX_LAG)
    lag = int(lags[allowed[np.argmax(correlation[allowed])]])
    left, right = overlap(x, y, lag)
    return dict(lag_samples=lag, pearson_r=pearson(left, right), samples=len(left))


def run(args, log):
    with log.open('wb') as out:
        subprocess.run(args, stdout=out, stderr=subprocess.STDOUT, check=True)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def experiment(codecs, out):
    out.mkdir(parents=True, exist_ok=False)
    scores = {}
    decoded = {}
    sources = {
        'A': compose([69,72,76,74,67,71,74,78,76,72,69,67], .375, [45,48,43,47], 340),
        'B': compose([62,67,71,73,66,69,64,71,59,67,62,64,74], .295, [38,43,40,45,47], 214),
    }
    for name, source in sources.items():
        input_pcm = out / (name + '.s16le')
        stream = out / (name + '.192')
        source.tofile(input_pcm)
        run([codecs['encoder'], '-q', '-max_band', 'SWB', '13200', '32', input_pcm, stream],
            out / (name + '.enc.log'))
        outputs = {}
        clips = {}
        for key in ('float_decoder', 'fixed_decoder'):
            pcm = out / f'{name}.{key}.s16le'
            run([codecs[key], '-q', '32', stream, pcm], out / f'{name}.{key}.log')
            outputs[key] = np.fromfile(pcm, '<i2').astype(float)
            if len(outputs[key]) != len(source):
                raise ValueError(f'{key} PCM length differs from the source timeline')
            clips[key] = int(np.count_nonzero((outputs[key] == -32768) | (outputs[key] == 32767)))
        floating, fixed = outputs['float_decoder'], outputs['fixed_decoder']
        cross = compare(floating, fixed)
        left, right = overlap(floating, fixed, cross['lag_samples'])
        per_group = [pearson(left[i:i+GROUP], right[i:i+GROUP]) for i in range(0, len(left)-GROUP+1, GROUP)]
        decoded[name] = floating
        scores[name] = dict(source_sha256=digest(input_pcm), g192_sha256=digest(stream),
                            input_samples=len(source), float_vs_fixed=cross,
                            float_vs_source=compare(floating, source.astype(float)),
                            fixed_vs_source=compare(fixed, source.astype(float)),
                            float_vs_fixed_groups=per_group,
                            groups_above_0_999=sum(r > GROUP_GATE for r in per_group),
                            full_scale_samples=clips)
    for name, other in [('A', 'B'), ('B', 'A')]:
        lag = scores[name]['float_vs_source']['lag_samples']
        left, right = overlap(decoded[name], sources[other].astype(float), lag)
        scores[name]['float_vs_other_source_at_own_delay'] = pearson(left, right)
    result = dict(sample_rate_hz=RATE, clip_seconds=SECONDS, group_samples=GROUP,
                  alignment_search_samples=MAX_LAG, group_threshold_exclusive=GROUP_GATE,
                  codec_sha256={key: digest(path) for key, path in codecs.items()}, controls=scores)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory for encoded streams, PCM, logs and results')
    parser.add_argument('--fixed-decoder', required=True, type=Path)
    parser.add_argument('--float-decoder', type=Path, default=ROOT/'work/evs_gcc_independent/EVS_dec')
    parser.add_argument('--encoder', type=Path, default=ROOT/'work/evs_gcc_independent/EVS_cod')
    args = parser.parse_args()
    codecs = {key: getattr(args, key).resolve(strict=True) for key in ('fixed_decoder', 'float_decoder', 'encoder')}
    result = experiment(codecs, args.output.resolve())
    for name, score in result['controls'].items():
        print(f"{name}: float/fixed r={score['float_vs_fixed']['pearson_r']:.9f}, "
              f"{score['groups_above_0_999']}/{len(score['float_vs_fixed_groups'])} groups above 0.999")
