"""Time, verify and score only one registered training speaker's first 30 seconds."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from pystoi import stoi

from codec import CHECKPOINT, CONFIG, DEPS, HERE, ROOT, Codec, digest, frames, pcm16

REGISTRY = 'e24dc5ea2fbfe14e04f633c686f216b4d5ccbe62462180376d06ac2da4b0c852'
SOURCE = ROOT / 'work/dec02-spectrum/acoustic-posterior/donors'
WORK = DEPS.parent / 'benchmark'
COUNT = 30 * 32000


def sha_array(arr):
    return sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))


def scores(reference, estimate):
    quality = float(stoi(reference.astype(float), estimate.astype(float), 32000, extended=True))
    return {'estoi': quality, 'snr_db': float(20 * np.log10(rms(reference) / rms(reference - estimate))),
            'estimate_rms': rms(estimate), 'raw_peak': float(np.max(np.abs(estimate))),
            'beyond_rounding_rails': int(np.sum((np.rint(estimate) < -32768) | (np.rint(estimate) > 32767)))}


def difference(a, b):
    delta = np.asarray(a, dtype=float) - b
    return {'rms': rms(delta), 'maximum': float(np.abs(delta).max()),
            'relative_rms': rms(delta) / rms(a), 'fraction_pcm_identical': float(np.mean(pcm16(a) == pcm16(b)))}


def run():
    WORK.mkdir(exist_ok=True)
    assert digest(SOURCE / 'manifest.json') == REGISTRY
    path = SOURCE / 's01/part-0'
    meta = json.loads((path / 'manifest.json').read_bytes())
    for name, rel in [('stock', 'stock.pcm'), ('released', 'released.wav')]:
        assert meta['files'][name]['sha256'] == digest(path / rel)
    stock = np.fromfile(path / 'stock.pcm', dtype='<i2', count=COUNT)
    released, rate = sf.read(path / 'released.wav', frames=COUNT, dtype='int16')
    assert rate == 32000 and stock.shape == released.shape == (COUNT,)
    result = {'donor': 's01', 'source_seconds': [0, 30], 'sample_count': COUNT,
              'source_registry_sha256': REGISTRY, 'input_manifest_sha256': digest(path / 'manifest.json'),
              'source_pcm_sha256': {'stock': sha_array(stock), 'released': sha_array(released)},
              'weights_sha256': CHECKPOINT, 'config_sha256': CONFIG,
              'runtime_sha256': digest(HERE / 'codec.py'), 'bench_sha256': digest(Path(__file__)),
              'clock': [], 'timings_wall_seconds': {}, 'arms_vs_own_input': {},
              'signed_pcm_sha256': {}, 'arms_vs_stock': {}}
    def timed(key, fn):
        t = perf_counter()
        value = fn()
        result['timings_wall_seconds'][key] = round(perf_counter() - t, 5)
        print(key, result['timings_wall_seconds'][key], flush=True)
        return value
    c = timed('initialization', Codec)
    for words in (1, 2, 3, 4, 5):
        x = np.ones(words * 640, dtype='<i2') * 256
        z = c.encode(x)
        y = c.decode_float(z, len(x))
        assert z.shape == ((3 * words + 1) // 2, 128) and y.shape == x.shape
        result['clock'].append([words, len(z), len(y)])
    base = stock.astype(np.float32)
    lev = released.astype(np.float32)
    result['arms_vs_stock']['released_original'] = scores(base, lev)
    result['arms_vs_stock']['src_only'] = scores(base, resample_poly(resample_poly(base, 3, 4), 4, 3))
    sources = {'stock': stock, 'released': released}
    encoded, decoded = {}, {}
    for key, source in sources.items():
        encoded[key] = timed(key + '_encode_chunk', lambda: c.encode(source))
        assert encoded[key].shape == (frames(COUNT), 128)
        decoded[key] = timed(key + '_decode_chunk', lambda: c.decode_float(encoded[key], COUNT))
        result['arms_vs_own_input'][key] = scores(source.astype(np.float32), decoded[key])
        result['arms_vs_stock'][key + '_chunk_copy'] = scores(base, decoded[key])
        result['signed_pcm_sha256'][key] = sha_array(pcm16(decoded[key]))
    rvq = timed('stock_rvq8_decode_chunk', lambda: c.decode_float(encoded['stock'], COUNT, 8))
    result['arms_vs_stock']['stock_rvq8'] = scores(base, rvq)
    # One full-span FP32 pass bypasses the interior resets and determines their numerical cost.
    c.block_frames = None
    full = timed('stock_encode_whole', lambda: c.encode(stock))
    full_wav = timed('stock_decode_whole', lambda: c.decode_float(full, COUNT))
    result['arms_vs_stock']['stock_whole_copy'] = scores(base, full_wav)
    result['whole_vs_chunk_latents'] = {
        'rms': rms(full - encoded['stock']), 'relative_rms': rms(full - encoded['stock']) / rms(full),
        'peak': float(np.max(np.abs(full - encoded['stock'])))}
    result['whole_vs_chunk_wave'] = difference(full_wav, decoded['stock'])
    result['whole_vs_chunk_at_seams'] = []
    for second in (8, 16, 24):
        sl = slice((second * 32000) - 640, (second * 32000) + 640)
        result['whole_vs_chunk_at_seams'].append({'second': second, **difference(full_wav[sl], decoded['stock'][sl])})
    # Verify one independently invoked official forward at 6 kb/s from the same 24 kHz samples.
    short = stock[:64000]
    signed = short.astype(np.float32)
    model_input = resample_poly(signed / 32768, 3, 4)
    with c.torch.inference_mode():
        official = c.model(c.torch.from_numpy(model_input)[None,None,:], bandwidth=6.).audio_values[0,0].numpy()
    control = c.decode_float(c.encode(short), len(short), 8)
    expected = resample_poly(official, 4, 3)[:len(short)] * 32768
    result['official_native_rvq8_vs_wrapper'] = difference(expected, control)
    assert np.max(np.abs(expected - control)) < .2
    # Prove identical signed PCM for a warm, repeated chunk invocation.
    c.block_frames = 600
    rep = c.decode_pcm(c.encode(stock[:96000]), 96000)
    again = c.decode_pcm(c.encode(stock[:96000]), 96000)
    assert np.array_equal(rep, again)
    result['repeat_three_seconds_sha256'] = sha_array(rep)
    receipt = WORK / 'donor.json'
    receipt.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print('result', digest(receipt), json.dumps(result['arms_vs_stock']), flush=True)


if __name__ == '__main__':
    run()
