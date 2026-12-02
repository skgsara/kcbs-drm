"""Export eight registered recording-2 stock and shipping-estimator donor strips."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import wave
from zipfile import ZipFile

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
SOURCE = FIELD/'speaker-diversity/donors'
DEFAULT = FIELD/'vocoder-spectrum/donors/seoul'
PROTOCOL = 'a434e31235bda9c31c73f5113997c44be3d82a6e437b261069327c788fa33b97'
REGISTRY = '288e742a8673a174ce1e2db246faeff359104555c1f8b4d05c7f3aa6f96b75b2'
NAMES = ('s01','s06','s12','s16','s21','s26','s31','s37')
VISIBLE = np.arange(33) % 3 != 1
sys.path[:0] = [str(ROOT/'scripts'), str(HERE.parent/'intelligibility-training')]
import estimate_kcbs_speech as speech
from receiver import estimate


def digest(file):
    with file.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def checked(file, pin):
    if digest(file) != pin:
        raise ValueError(f'Unregistered source file {file}')
    return file


def bandwidth_table():
    archive = FIELD/'korean-readback/bandwidth-control/ts_126443v190000p0.zip'
    with ZipFile(checked(archive, 'f3e0928f917fe67a620a37578757b0db00e0ca216481a96a99ea8ff5e3b8271b')) as outer:
        data = outer.read('26443-i00-ANSI-C_source_code.zip')
    with ZipFile(BytesIO(data)) as inner:
        source = inner.read('c-code/lib_com/rom_com.c').decode('ascii', errors='replace')
    table = source.split('acelp_sig_tbl[MAX_ACELP_SIG] =',1)[1].split('ACELP_13k20, 5,',1)[1].split('ACELP_32k,',1)[0]
    bands = re.findall(r'SIG2IND\(\w+,\s*(\w+),\s*\d,\s*\d\)', table)
    if len(bands) != 32:
        raise ValueError('Unexpected joint-signalling table')
    return bands


def prepare(args):
    source, out, receipt_sha, labels = args
    key = 'seoul-' + source
    origin = SOURCE/source
    target = out/key
    target.mkdir()
    meta = json.loads(checked(origin/'manifest.json', receipt_sha).read_bytes())
    if (meta['speaker'] != source or meta['recording_number'] != 2 or meta['source_seconds'] != [240,480]
            or meta['gain_source_seconds'] != [0,240] or meta['frames'] != 12000):
        raise ValueError('Wrong source or recording range')
    for file in (meta['recording']+'.flac','input.pcm','speech.192','stock.pcm','features.npz'):
        checked(origin/file, meta['files'][file])
    rows = np.fromfile(origin/'speech.192', '<u2').reshape(12000,266)
    if not np.all(rows[:,:2] == [0x6b21,264]):
        raise ValueError('Incorrect G.192 stream format')
    bits = rows[:,2:][:, np.repeat(VISIBLE, 8)]
    if not np.isin(bits, [0x7f,0x81]).all():
        raise ValueError('Invalid direct symbol')
    words = np.zeros((12000,33), np.uint8)
    words[:,VISIBLE] = np.packbits(bits == 0x81, axis=1)
    if sha256(words[:,VISIBLE].tobytes()).hexdigest() != meta['direct_octets_sha256']:
        raise ValueError('Incorrect direct projection')
    with np.load(origin/'features.npz', allow_pickle=False) as z:
        np.testing.assert_array_equal(words, z['words'])
        np.testing.assert_array_equal(z['local_coords'], np.arange(12000))
    n = 2000
    stock = np.memmap(origin/'stock.pcm', dtype='<i2', mode='r', shape=(12000,640))
    waveform = target/'shipping.wav'
    with threadpool_limits(limits=1), TemporaryDirectory(dir=target) as temp:
        full = Path(temp)/'full.wav'
        profile, profile_sha = speech.load_waveform_profile()
        checked(speech.MODEL, speech.MODEL_SHA)
        with wave.open(str(full), 'wb') as writer:
            writer.setparams((1,2,32000,0,'NONE','not compressed'))
            saturation = speech.write_run(writer, words, partial(estimate, spectrum_profile=profile))
        full_hash = digest(full)
        with wave.open(str(full),'rb') as original, wave.open(str(waveform),'wb') as writer:
            if original.getnframes()!=12000*640:
                raise ValueError('Incomplete full receiver context')
            writer.setparams((1,2,32000,0,'NONE','not compressed'))
            writer.writeframes(original.readframes(n*640))
    stock_file, word_file = target/'stock.pcm', target/'words.npy'
    stock[:n].tofile(stock_file)
    np.save(word_file, words[:n], allow_pickle=False)
    counts = dict(sorted(Counter(labels[int(i)>>3] for i in words[:n,0]).items()))
    def sealed(path):
        return dict(path=str(path.relative_to(ROOT)), sha256=digest(path))
    return key, dict(name=key, cohort='seoul', recording=meta['recording'], frames=n, samples=n*640,
                     sample_rate=32000, words=sealed(word_file), stock=sealed(stock_file), waveform=sealed(waveform),
                     swb_fraction=counts.get('SWB',0)/n, bandwidth=counts, native_seconds=[240,280],
                     stream_word_interval=[0,n], full_input_words=len(words), full_calibrated_wav_sha256=full_hash,
                     full_clipped_samples=saturation, profile_sha256=profile_sha, base_model_sha256=speech.MODEL_SHA,
                     full_g192_sha256=meta['files']['speech.192'], full_stock_sha256=meta['files']['stock.pcm'],
                     recording_flac_sha256=meta['source_sha256'], source_manifest_sha256=receipt_sha)


def run(out, workers):
    checked(HERE/'donor-protocol.md', PROTOCOL)
    registry = json.loads(checked(SOURCE/'manifest.json', REGISTRY).read_bytes())
    if tuple(registry['familiar']) != NAMES:
        raise ValueError('Unregistered donors')
    out.mkdir(parents=True, exist_ok=True)
    labels = bandwidth_table()
    jobs = [(name, out, registry['source_manifests'][name], labels) for name in NAMES]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        sources = {}
        for key, source in pool.map(prepare,jobs):
            sources[key] = source
            print('Prepared',key, source['bandwidth'], flush=True)
    result = dict(protocol_sha256=PROTOCOL, prepare_sha256=digest(Path(__file__)), selected_source_sha256=REGISTRY,
                  sources=sources)
    with (out/'manifest.json').open('x') as handle:
        json.dump(result,handle,indent=2,allow_nan=False)
        handle.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DEFAULT)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    run(args.out.resolve(),args.workers)
