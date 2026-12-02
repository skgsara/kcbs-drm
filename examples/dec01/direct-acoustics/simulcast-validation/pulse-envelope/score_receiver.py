"""Compare the delivered broadcast PCM16 to AM at a separately measured, fixed delay."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
import soundfile as sf

HERE = Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def run(native, am_path, clip=None):
    timing = json.loads((HERE / 'result.json').read_bytes())
    first, last = timing['broadcast_timing']['blocks']
    if not timing['controls_passed'] or not timing['broadcast_timing']['supported'] or first['offset'] != -326:
        raise ValueError('independent pulse timing is unavailable')
    receive = json.loads((native / 'report.json').read_bytes())
    render = json.loads((native / 'estimated-speech/report.json').read_bytes())
    if (receive['consumed_sample_pairs'] != 3600000 or digest(native / receive['direct_slots']['file']) != timing['drm_projection_sha256']
            or render['projection_sha256'] != timing['drm_projection_sha256']
            or render['model_sha256'] != '70cabf1f23699d4621f3e130a11bf43220d8ae3e1dea3d29cec5ddf4e15c434e'):
        raise ValueError('unexpected receiver run, projection or model')
    start = 3 * 43914151 * 20 + 4750
    for f in render['files']:
        origin = f['first_native_tick'] * 20 + f['first_slot']
        if any(origin + a <= start and start + 950 <= origin + a + n for a, n in f['received_ranges']):
            wav = native / 'estimated-speech' / f['file']
            if digest(wav) != f['sha256'] or sf.info(wav).subtype != 'PCM_16':
                raise ValueError('PCM differs from rendered receipt')
            wave, rate = sf.read(wav, start=(start - origin) * 640, frames=950 * 640)
            break
    else:
        raise ValueError('a contiguous interval of received programme slots is missing')
    if rate != 32000 or len(wave) != 950 * 640:
        raise ValueError('PCM rate or length differs')
    if clip is not None:
        with clip.open('xb') as stream:
            sf.write(stream, wave, rate, format='WAV', subtype='PCM_16')
        clip_pcm, clip_rate = sf.read(clip)
        if clip_rate != rate or not np.array_equal(wave, clip_pcm):
            raise ValueError('exported clip differs from the delivered receiver samples')
    if digest(am_path) != timing['am_sha256']:
        raise ValueError('AM reference differs')
    am, am_rate = sf.read(am_path)
    if am.ndim != 1 or am_rate != 12000:
        raise ValueError('AM format differs')
    at = 70.74 + 19 + first['offset'] / 12800 + np.arange(len(wave)) / rate
    ref = np.interp(at * am_rate, np.arange(len(am)), am)
    scores = {}
    for name, reference in [('aligned', ref), ('shifted_5s', np.roll(ref, 5 * rate))]:
        np.random.seed(20261202)
        scores[name] = float(stoi(reference, wave, rate, extended=True))
    return dict(protocol_sha256=digest(HERE / 'protocol-compiled-wave.md'), scorer_sha256=digest(Path(__file__)),
                timing_receipt_sha256=digest(HERE / 'result.json'), projection_sha256=render['projection_sha256'],
                estimator_sha256=render['model_sha256'], programme_iq_sha256=digest(Path(receive['source'])),
                delivered_wave_sha256=f['sha256'], received_slots=950, samples=len(wave), sample_rate=rate,
                first_tick=start // 20, first_slot=start % 20, delay_samples_at_12800hz=first['offset'],
                independent_second_half_delay_samples=last['offset'], am_sha256=timing['am_sha256'],
                estoi_vs_am=scores, rail_samples=int(np.sum(np.abs(wave) >= 32767 / 32768)))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reception', type=Path)
    p.add_argument('am', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--clip', type=Path, help='save the scored 19 seconds of received DRM estimate as PCM16')
    args = p.parse_args()
    result = run(args.reception, args.am, args.clip)
    with args.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False) + '\n')
