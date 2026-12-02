"""Check existing matched Korean erasure files independently of decoding and scoring.

Reads the two named, fully authored G.192 streams, their original stock controls
and the generated calibration variants. No receiver forecast, words or labels
are an input to this check.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct
from zlib import crc32

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
WORK = ROOT/'work/dec02-spectrum'
HERE = Path(__file__).resolve().parent
DECODER_SHA = 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
SEEDS = (2026120307, 2026120308, 2026120309)
RATES = (0, 25, 50, 75)
HEADER = Struct('<HH')
WORDS_PER_RECORD = 266
PCM_BYTES_PER_FRAME = 640 * 2
DATA = {
    'kss': ('kss-readback-labelled', 'speech.192', 7560,
            'cae7937b2fc07b1fd5169afd054365e6c7820bf8f64b1a828877fd72a475cedf',
            '85ecc3f512997a0b0ea1703482fc5ea4f7866eb419c5933f5b3050e567bb3038'),
    'fleurs': ('korean-readback/bandwidth-control', 'forced/speech.192', 15660,
               '19bcb386dbdec7903524bfb3062927fb6f13ac5f0f9cf8b5ef922c49e2c7c207',
               'c336631b9dca8e5ff88fd595598fa4c9dac05af8a565081b748581cf4c66972a'),
}


def checksum(data):
    return {'sha256': sha256(data).hexdigest(), 'crc32': f'{crc32(data):08x}'}


def reference(name):
    directory, stream_file, frames, stream_sha, pcm_sha = DATA[name]
    original = (WORK/directory/stream_file).read_bytes()
    sound = (WORK/directory/'stock.pcm').read_bytes()
    if sha256(original).hexdigest() != stream_sha or sha256(sound).hexdigest() != pcm_sha:
        raise ValueError(f'{name} baseline hash differs')
    if len(original) != frames * WORDS_PER_RECORD * 2 or len(sound) != frames * PCM_BYTES_PER_FRAME:
        raise ValueError(f'{name} baseline duration differs')
    records = np.frombuffer(original, '<u2').reshape(frames, WORDS_PER_RECORD)
    if not ((records[:, 0] == 0x6B21).all() and (records[:, 1] == 264).all()
            and np.isin(records[:, 2:], [0x007F, 0x0081]).all()):
        raise ValueError(f'{name} baseline has non-good or non-13.2 kbit/s words')
    return original, sound, frames


def inspect_stream(annotated, original, dropped):
    """Match retained records verbatim and reject extra symbols after erased frames."""
    size = WORDS_PER_RECORD * 2
    cursor = 0
    supplied = memoryview(annotated)
    clean = memoryview(original)
    for frame, lost in enumerate(dropped):
        expected = (0x6B20, 0) if lost else (0x6B21, 264)
        if len(annotated)-cursor < HEADER.size or HEADER.unpack_from(supplied, cursor) != expected:
            raise ValueError(f'Wrong G.192 frame header at {frame}')
        if lost:
            cursor += HEADER.size
        else:
            if supplied[cursor:cursor+size] != clean[frame*size:(frame+1)*size]:
                raise ValueError(f'Retained record changed at {frame}')
            cursor += size
    if cursor != len(annotated):
        raise ValueError('Unparsed trailing G.192 data')


def check_dataset(base, name, tag):
    original, stock, frames = reference(name)
    rows = []
    for seed in SEEDS:
        # Independent implementation of Generator.random: recover its uniform
        # double from the top 53 bits of one PCG64 uint64 per full stream frame.
        bits = np.random.PCG64(np.random.SeedSequence([seed, tag])).random_raw(frames)
        uniform = (bits >> 11).astype(np.float64) / (1 << 53)
        last = np.zeros(frames, dtype=bool)
        for rate in RATES:
            stem = base/name/f'{seed}-{rate}'
            mask_file = stem.with_suffix('.mask.npy')
            mask = np.load(mask_file, allow_pickle=False)
            if mask.dtype != np.bool_ or mask.shape != (frames,):
                raise ValueError('Expected one Boolean loss flag per authored frame')
            if (last & ~mask).any() or not np.array_equal(mask, uniform < rate / 100):
                raise ValueError(f'{name}/{seed}/{rate} has wrong mask or non-nesting')
            last = mask
            encoded = stem.with_suffix('.192').read_bytes()
            pcm = stem.with_suffix('.pcm').read_bytes()
            if len(pcm) != len(stock):
                raise ValueError('Stock playout frame count changed')
            inspect_stream(encoded, original, mask)
            row = dict(seed=seed, rate_percent=rate, dropped_frames=int(mask.sum()),
                       retained_frames=int((~mask).sum()), mask_sha256=sha256(mask_file.read_bytes()).hexdigest(),
                       g192=checksum(encoded), pcm=checksum(pcm))
            if rate == 0:
                if encoded != original or pcm != stock:
                    raise ValueError('Zero erasure must reproduce the full original records and PCM byte for byte')
                row['bytewise_stock_identity'] = True
            rows.append(row)
    return dict(frames=frames, samples=frames*640, original_g192=checksum(original),
                original_pcm=checksum(stock), verified_rates=list(RATES), conditions=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--calibration', type=Path, default=WORK/'headroom-erasure')
    p.add_argument('--out', type=Path, default=HERE/'validation.json')
    args = p.parse_args()
    if sha256((ROOT/'work/evs_gcc_independent/EVS_dec').read_bytes()).hexdigest() != DECODER_SHA:
        raise ValueError('Stock decoder changed')
    report = dict(stock_decoder_sha256=DECODER_SHA, verifier_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  good_header=[0x6B21,264], erased_header=[0x6B20,0], all_masks_nested_and_match_seed=True,
                  all_retained_records_bytewise_original=True, all_zero_erasure_pcm_and_g192_bytewise_original=True,
                  datasets={name: check_dataset(args.calibration, name, tag)
                            for tag, name in enumerate(('kss','fleurs'))})
    with args.out.open('x') as f:
        f.write(json.dumps(report, indent=2, sort_keys=True)+'\n')


if __name__ == '__main__':
    main()
