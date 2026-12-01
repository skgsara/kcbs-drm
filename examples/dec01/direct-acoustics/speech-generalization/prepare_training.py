"""Prepare the preselected RAVDESS speech cohort from its verified public archive."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_mask_benchmark import EVS_COD, EVS_DEC, encode, normalise, pcm_32k
from check_evs_origin import PROJECTED_OCTETS

URL = 'https://zenodo.org/records/1188976/files/Audio_Speech_Actors_01-24.zip'
ARCHIVE_SHA256 = '5d208e01632cc3e5242106fa2af3273e6dc5239fb8143131979ac74c4aa40657'


def digest(path):
    with path.open('rb') as data:
        return sha256_stream(data)


def sha256_stream(data):
    h = sha256()
    for chunk in iter(lambda: data.read(1024*1024), b''):
        h.update(chunk)
    return h.hexdigest()


def selections():
    for actor in range(1, 25):
        for emotion in range(1, 9):
            repeated = 1 if (actor + emotion) % 2 else 2
            for statement, repetition in ((1, 1), (2, 1), (repeated, 2)):
                basename = f'03-01-{emotion:02}-01-{statement:02}-{repetition:02}-{actor:02}'
                yield actor, f'Actor_{actor:02}/{basename}.wav'


def process(archive, output, item):
    actor, member = item
    name = 'ravdess-' + Path(member).stem
    with TemporaryDirectory(dir=output) as temp:
        temp = Path(temp)
        wav = temp / 'source.wav'
        with ZipFile(archive) as data:
            wav.write_bytes(data.read(member))
        pcm = pcm_32k(wav)
        normalized, db = normalise(pcm)
        words, stream = encode(normalized, temp, 'source')
        raw = temp / 'decoded.s16le'
        subprocess.run([str(EVS_DEC), '-q', '32', str(stream), str(raw)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
        decoded = np.fromfile(raw, '<i2')
        if len(decoded) != len(words)*640:
            raise ValueError(f'{member}: slot and PCM timelines differ')
        direct = np.zeros_like(words)
        direct[:, PROJECTED_OCTETS] = words[:, PROJECTED_OCTETS]
        output_file = output / 'sources' / (name + '.npz')
        np.savez_compressed(output_file, direct_octets=direct, pcm=decoded)
        return dict(id=name, speaker=f'ravdess-actor-{actor:02}', language='English',
                    npz=str(output_file.relative_to(output)), sha256=digest(output_file), frames=len(words),
                    member=member, source_wav_sha256=digest(wav), g192_sha256=digest(stream),
                    source_samples_32k=len(pcm), normalization_db=round(float(db), 6))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path, help='official Audio_Speech_Actors_01-24.zip')
    ap.add_argument('output', type=Path)
    ap.add_argument('--workers', type=int, default=3)
    args = ap.parse_args()
    if digest(args.archive) != ARCHIVE_SHA256:
        ap.error('archive SHA-256 differs from the registered recording source')
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    (output / 'sources').mkdir(exist_ok=False)
    fixed = list(selections())
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda item: process(args.archive, output, item), fixed))
    manifest = dict(dataset='RAVDESS audio-only speech v1.0.0', url=URL, license='CC BY-NC-SA 4.0',
                    archive_sha256=ARCHIVE_SHA256, published_archive_md5='bc696df654c87fed845eb13823edef8a',
                    sample_rate=32000, samples_per_frame=640, known_columns=list(PROJECTED_OCTETS),
                    encoder_sha256=digest(EVS_COD), decoder_sha256=digest(EVS_DEC),
                    sources=results)
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f"{len(results)} utterances, {sum(r['frames'] for r in results)} frames")


if __name__ == '__main__':
    main()
