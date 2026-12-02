"""Prepare the second four-minute segment of twelve registered Seoul training interviews."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import scipy
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = HERE.parents[3]
CORPUS = ROOT / 'work/dec01-iq/seoul-speech'
OUT = ROOT / 'work/dec02-spectrum/speech-donor-duration/later'
BINARY = ROOT / 'work/evs_gcc_independent'
DONORS = ('s01','s06','s07','s12','s16','s17','s21','s22','s26','s31','s32','s37')
SECONDS, INPUT_RATE, RATE = 240, 22050, 32000
FRAME_SAMPLES, FRAMES = 640, 12000
SOURCE_SAMPLES = SECONDS * INPUT_RATE
ENCODER_SHA = '3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7'
DECODER_SHA = 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
PINNED = ACOUSTICS/'seoul-spectrum/receipt.json'
PIN_SHA = 'dc8fee2190bfeccda1ba40dc0cae9e3762b959416049632fe039a06eb6339309'
FILE_PINS = {
    ACOUSTICS/'vowel-korean/prepare.py':'450facb9631cc5afd56d0b15c196b650c5849d01ca6262421104b9d2700ea76a',
    ACOUSTICS/'speech-generalization/physical_features.py':'384998a60a09fbbc9f202d55fb527c14c10b626664428c027185c7efaba7b1c0',
    ACOUSTICS/'synthesis/score.py':'3aa3db0376e80f2b9f481f222729b1792111d977e57cd702cb5be7e220b6506f',
    ACOUSTICS/'intelligibility-training/objective.py':'241865dc09f5ddfd11ff9f25a36d62654f7e569373ae7e8de9d531ac72cd4ef6',
    BINARY/'EVS_cod':ENCODER_SHA, BINARY/'EVS_dec':DECODER_SHA, PINNED:PIN_SHA,
}
sys.path[:0] = [str(ACOUSTICS/'speech-generalization'), str(ACOUSTICS/'intelligibility-training')]
from prepare_korean import VISIBLE, direct_words, prior
from physical_features import physical_features
from objective import third_octaves


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'published source hash differs: {path}')


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def level_and_input(first):
    rms = float(np.sqrt(np.mean(first ** 2)))
    peak = float(np.max(np.abs(first)))
    gain = min(.1/rms, 10**(-1/20)/peak)
    return rms, peak, gain


def quantize(signal, gain):
    raw = np.rint(signal * gain * 32768)
    clipped = np.count_nonzero((raw < -32768) | (raw > 32767))
    return np.clip(raw, -32768, 32767).astype('<i2'), int(clipped)


def make_input(path, pin, dest):
    check(path, pin['source_sha256'])
    # Each crop gets its own resampler boundary, as in the published initial crop.
    with sf.SoundFile(path) as src:
        if (src.channels, src.samplerate, src.subtype) != (1, INPUT_RATE, 'PCM_16') or len(src) < 2*SOURCE_SAMPLES:
            raise ValueError(f'invalid original recording format or duration: {path}')
        metadata = dict(frames=len(src), seconds=len(src)/src.samplerate, channels=src.channels,
                        rate=src.samplerate, subtype=src.subtype, format=src.format)
        first = resample_poly(src.read(SOURCE_SAMPLES, dtype='float64'), 640, 441)
        rms, peak, gain = level_and_input(first)
        pcm, _ = quantize(first, gain)
        if len(pcm) != SECONDS*RATE or sha256(pcm.tobytes()).hexdigest() != pin['input_sha256']:
            raise ValueError(f'cannot reproduce the original first-four-minute input: {path}')
        del first, pcm
        if src.tell() != SOURCE_SAMPLES:
            raise ValueError('source sample boundary mismatch')
        second = resample_poly(src.read(SOURCE_SAMPLES, dtype='float64'), 640, 441)
    pcm, clipped = quantize(second, gain)
    if len(pcm) != RATE*SECONDS:
        raise ValueError('later crop has unexpected resampled length')
    pcm.tofile(dest)
    return dict(original=metadata, first_crop_pcm_sha256=pin['input_sha256'], first_crop_rms=rms,
                first_crop_peak=peak, frozen_gain=gain, later_input_samples=len(pcm),
                later_input_clipped_samples=clipped, later_input_clipped_fraction=clipped/len(pcm))


def features(stream, stock, dest):
    words = direct_words(stream)
    pcm = np.fromfile(stock, '<i2')
    if words.shape != (FRAMES,33) or pcm.shape != (FRAMES*FRAME_SAMPLES,) or np.any(words[:,~VISIBLE]):
        raise ValueError('segment has unexpected projection or stock-decoder length')
    observed = np.broadcast_to(VISIBLE, words.shape)
    # Compute physical and spectral features in bounded batches. A one-frame halo
    # retains the full centered spectral window at every interior batch edge.
    physical, mel = [], []
    for start in range(0, FRAMES, 1024):
        end = min(start+1024, FRAMES)
        physical.append(physical_features(words[start:end], observed[start:end]))
        a, b = max(0,start-1), min(FRAMES,end+1)
        mel.append(prior.spectral_labels(pcm[a*FRAME_SAMPLES:b*FRAME_SAMPLES])[start-a:end-a])
    linear = np.concatenate(physical)
    bands = np.concatenate(mel)
    octave = third_octaves(pcm)
    for values, width in ((linear,315),(bands,32),(octave,15)):
        if values.shape != (FRAMES,width) or values.dtype != np.float32 or not np.isfinite(values).all():
            raise ValueError('invalid feature shape or values')
    np.savez_compressed(dest, words=words, observed=observed, physical=linear, mel=bands, octave=octave,
                        coords=np.arange(FRAMES,2*FRAMES,dtype=np.int64))
    return dict(direct_octets_sha256=sha256(words[:,VISIBLE].tobytes()).hexdigest(),
                physical_sha256=sha256(linear.tobytes()).hexdigest(), mel_sha256=sha256(bands.tobytes()).hexdigest(),
                octave_sha256=sha256(octave.tobytes()).hexdigest())


def prepare_source(task):
    pin, root = task
    name = pin['speaker']
    if name not in DONORS or pin['recording'][:3] != name:
        raise ValueError('source outside the correction-donor cohort')
    out = root/name
    if out.exists():
        row = json.loads((out/'manifest.json').read_bytes())
        if (row['script_sha256'] != digest(Path(__file__)) or row['recording'] != pin['recording']
                or row['source_sha256'] != pin['source_sha256'] or row['first_crop_pcm_sha256'] != pin['input_sha256']):
            raise ValueError(f'{name}: incompatible earlier preparation in output directory')
        for k, h in row['files'].items():
            check(out/k, h)
        return row
    source = CORPUS/'source'/(pin['recording']+'.flac')
    with TemporaryDirectory(prefix=f'.{name}-', dir=root) as scratch:
        stage = Path(scratch)/'output'
        stage.mkdir()
        raw, stream, stock = (stage/f for f in ('input.pcm','speech.192','stock.pcm'))
        prep = make_input(source, pin, raw)
        subprocess.run([BINARY/'EVS_cod','-q','-max_band','SWB','13200','32',raw,stream], check=True, capture_output=True)
        subprocess.run([BINARY/'EVS_dec','-q','32',stream,stock], check=True, capture_output=True)
        info = features(stream, stock, stage/'features.npz')
        files = {k:digest(stage/k) for k in ('input.pcm','speech.192','stock.pcm','features.npz')}
        row = dict(speaker=name, recording=pin['recording'], frames=FRAMES, source_sha256=pin['source_sha256'],
                   script_sha256=digest(Path(__file__)), files=files, **prep, **info)
        dump(stage/'manifest.json', row)
        stage.rename(out)
    print(f'{name}: {FRAMES} frames, {row["later_input_clipped_samples"]} input samples saturated', flush=True)
    return row


def run(root, workers):
    for path, sha in FILE_PINS.items():
        check(path, sha)
    pins = {r['speaker']:r for r in json.loads(PINNED.read_bytes())['speakers'] if r['speaker'] in DONORS}
    if set(pins) != set(DONORS):
        raise ValueError('prior receipt lacks one of the stipulated 12 donors')
    root.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(prepare_source, [(pins[n],root) for n in DONORS]))
    receipt = dict(corpus='OpenSLR 113, Seoul Corpus of Spontaneous Speech recording 1, CC BY-NC 2.0',
                   url='https://openslr.org/113/', source_interval_seconds=[240,480],
                   raw_source_samples_half_open=[SOURCE_SAMPLES,2*SOURCE_SAMPLES],
                   later_label_origin_frame=FRAMES, frame_hop_samples=FRAME_SAMPLES, sample_rate=RATE,
                   stock_codec_reset_at_start=True, resample='separate zero-padded scipy.signal.resample_poly, up=640, down=441',
                   source_gain='frozen from separately resampled first 240s, reproducing published signed-16 input hash',
                   encoder_options=['-q','-max_band','SWB','13200','32'],decoder_options=['-q','32'],
                   numpy=np.__version__, scipy=scipy.__version__, soundfile=sf.__version__,
                   files={str(p.relative_to(ROOT)):h for p,h in FILE_PINS.items()}, prepare_sha256=digest(Path(__file__)),
                   donors=rows, total_frames=sum(r['frames'] for r in rows),
                   total_input_clipped_samples=sum(r['later_input_clipped_samples'] for r in rows))
    dump(root/'manifest.json',receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    run(args.output.resolve(), args.workers)
