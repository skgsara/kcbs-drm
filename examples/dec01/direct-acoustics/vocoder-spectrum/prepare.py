"""Prepare physically projected training words and sample-synchronous stock and packaged speech."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import unicodedata

import numpy as np
import pyarrow.parquet as parquet
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work/dec02-spectrum/vocoder-spectrum/donors'
PROTOCOL = 'a434e31235bda9c31c73f5113997c44be3d82a6e437b261069327c788fa33b97'
SHARD = '31ad648360f30ac4a21e89a22ee88ca18198a5a57e184afd63c2cc285190a214'
ROSTER = 'f78320cbc8831c870c11a278095910fcf24db66279b60599a7e1ac5c1d98debb'
FINGERPRINTS = 'a35cbe5878ee77ab1a47ad4db7465a59e38033bc82d9c638b37f05a1496ab6b8'
SEOUL = ('s01','s06','s12','s16','s21','s26','s31','s37')
KSS = ('kss-01','kss-02','kss-03','kss-04')
KSS_SHARD = ROOT / 'work/dec02-spectrum/kss-readback/original.parquet'
sys.path.insert(0, str(HERE.parent / 'korean-readback'))
from receive import receive, seal_controls
from transmission import DIRECT_COLUMNS, HOP, assemble, check, digest, save, transmit
sys.path.insert(0, str(HERE.parent / 'korean-readback/mode-survey'))
from survey import classify, stock_signalling_table


def compact_digest(value):
    return sha256(json.dumps(value, separators=(',', ':')).encode()).hexdigest()


def canonical_text_digest(value):
    cleaned = ''.join(c for c in unicodedata.normalize('NFC', value) if 0xac00 <= ord(c) <= 0xd7a3)
    if not cleaned:
        raise ValueError('empty canonical source text')
    return sha256(cleaned.encode()).hexdigest()


def select(shard):
    source = parquet.ParquetFile(check(shard, SHARD))
    seen_text, seen_audio = set(), set()
    excluded = set(range(0, 1536, 48))
    # Read only digests for the evaluation cohort. Never decode their audio or retain text.
    for batch_index, batch in enumerate(source.iter_batches(columns=['expanded_script', 'audio'], batch_size=8)):
        for index in sorted(excluded.intersection(range(8*batch_index, 8*batch_index + len(batch)))):
            row = batch.slice(index - 8*batch_index, 1).to_pylist()[0]
            seen_text.add(canonical_text_digest(row['expanded_script']))
            seen_audio.add(sha256(row['audio']['bytes']).hexdigest())
    if len(seen_text) != 32 or len(seen_audio) != 32:
        raise ValueError('different held-out cohort')
    rows, fingerprints = [], []
    offset = 0
    for batch in source.iter_batches(columns=['expanded_script', 'audio'], batch_size=8):
        for index, row in enumerate(batch.to_pylist(), offset):
            if index in excluded:
                continue
            audio = row['audio']['bytes']
            text_sha = canonical_text_digest(row['expanded_script'])
            audio_sha = sha256(audio).hexdigest()
            if text_sha in seen_text or audio_sha in seen_audio:
                continue
            seen_text.add(text_sha)
            seen_audio.add(audio_sha)
            fingerprints.append([index, text_sha, audio_sha])
            rows.append((index, audio))
            if len(rows) == 128:
                break
        if len(rows) == 128:
            break
        offset += len(batch)
    if compact_digest([r[0] for r in rows]) != ROSTER or compact_digest(fingerprints) != FINGERPRINTS:
        raise ValueError('source roster disagrees with independent metadata audit')
    return rows


def file_record(path):
    return dict(path=str(path.relative_to(ROOT)), sha256=digest(path))


def source(group, items, work):
    name = KSS[group]
    folder = work / name
    folder.mkdir(parents=True, exist_ok=True)
    source_bytes = dict(items)
    if not (folder/'sender.json').exists():
        metadata = []
        for row, content in items:
            info = sf.info(BytesIO(content))
            if info.samplerate != 44100 or info.channels != 1 or info.format != 'WAV':
                raise ValueError('different KSS source format')
            metadata.append(dict(filename=f'kss-shard0-row-{row:04d}.wav', row_index=row, original_samples=info.frames))
        def load(item):
            content = source_bytes[item['row_index']]
            wave, rate = sf.read(BytesIO(content))
            if rate != 44100 or wave.shape != (item['original_samples'],):
                raise ValueError('changed KSS source clock')
            return resample_poly(wave, 320, 441), sha256(content).hexdigest()
        programme = assemble(metadata, load)
        transmit(folder, metadata, programme, PROTOCOL, 2026120271+group,
                 dict(shard_sha256=SHARD, selected_128_roster_sha256=ROSTER))
    sender = json.loads((folder/'sender.json').read_bytes())
    if (sender['protocol_sha256'] != PROTOCOL or sender['shard_sha256'] != SHARD or
            [r['row_index'] for r in sender['utterances']] != [row for row, _ in items]):
        raise ValueError('unexpected donor authorship')
    if not (folder/'frozen.json').exists():
        if not (folder/'waveform/report.json').exists():
            receive(check(folder/'challenge.wav', sender['iq_sha256']), folder)
        seal_controls(folder, PROTOCOL)
    seal = json.loads((folder/'frozen.json').read_bytes())
    if seal['sender_sha256'] != digest(folder/'sender.json') or seal['protocol_sha256'] != PROTOCOL:
        raise ValueError('wrong sealed donor stream')
    with np.load(check(folder/'programme-slots.npz', seal['projection_sha256']), allow_pickle=False) as z:
        words = z['direct_octets'].reshape(-1, 33)
        np.testing.assert_array_equal(z['direct_octet_mask'].reshape(-1,33), np.broadcast_to(DIRECT_COLUMNS, words.shape))
    if np.any(words[:,~DIRECT_COLUMNS]) or len(words) != seal['source_words']:
        raise ValueError('unavailable columns set or frames missing')
    direct = folder / 'words.npy'
    if not direct.exists():
        with direct.open('xb') as f:
            np.save(f, words, allow_pickle=False)
    np.testing.assert_array_equal(np.load(direct, allow_pickle=False), words)
    bands = classify(words[:,0], stock_signalling_table())['bandwidth']
    stock = folder / 'stock.pcm'
    wave = folder / seal['files']['waveform']['path']
    check(wave, seal['files']['waveform']['sha256'])
    stock_pcm, rate = sf.read(check(folder/'stock.wav', seal['files']['stock']['sha256']), dtype='int16')
    if rate != 32000 or sha256(stock_pcm.astype('<i2').tobytes()).hexdigest() != digest(stock):
        raise ValueError('stock raw and WAV disagree')
    return name, dict(name=name, cohort='kss', speaker='KSS', frames=len(words), samples=seal['samples'],
                      words=file_record(direct), stock=file_record(stock), waveform=file_record(wave),
                      swb_fraction=bands.get('SWB',0)/len(words), bandwidth_counts=bands,
                      input_pcm=file_record(folder/'input.pcm'), iq_sha256=seal['iq_sha256'],
                      direct_projection=file_record(folder/'programme-slots.npz'), source_origin=0,
                      utterances=seal['utterances'], native_packets=seal['received_packets'], received_octets=seal['received_octets'])


def prepare_kss(work):
    rows = select(KSS_SHARD)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(source, i, rows[i*32:(i+1)*32], work) for i in range(4)]
        sources = dict(job.result() for job in jobs)
    save(work/'kss.json', dict(protocol_sha256=PROTOCOL, source_shard_sha256=SHARD,
         enrolled_row_list_sha256=ROSTER, enrolled_source_fingerprints_sha256=FINGERPRINTS, sources=sources))


def combine(work):
    def load_manifest(path):
        doc = json.loads(path.read_bytes())
        if doc['protocol_sha256'] != PROTOCOL:
            raise ValueError('unregistered donor set')
        return doc['sources']
    sources = {**load_manifest(work/'kss.json'), **load_manifest(work/'seoul/manifest.json')}
    if set(sources) != {*KSS, *('seoul-'+s for s in SEOUL)}:
        raise ValueError('unexpected sources in donor manifest')
    for item in sources.values():
        words, stock, wave = [check(ROOT/item[k]['path'], item[k]['sha256']) for k in ('words','stock','waveform')]
        direct = np.load(words, allow_pickle=False)
        info = sf.info(wave)
        n = item['frames']
        if (direct.dtype != np.uint8 or direct.shape != (n,33) or np.any(direct[:,~DIRECT_COLUMNS])
                or info.frames != n*HOP or info.frames != item['samples'] or info.samplerate != 32000
                or info.channels != 1 or info.subtype != 'PCM_16' or stock.stat().st_size != 2*info.frames):
            raise ValueError('inconsistent words and PCM for '+item['name'])
        counts = classify(direct[:,0], stock_signalling_table())['bandwidth']
        if item['swb_fraction'] != counts.get('SWB',0)/n:
            raise ValueError('different SWB census for '+item['name'])
    save(work/'manifest.json', dict(protocol_sha256=PROTOCOL, sample_rate=32000, word_samples=HOP,
         direct_column_indices=np.flatnonzero(DIRECT_COLUMNS).tolist(), kss_roster_sha256=ROSTER,
         subset_receipts={str(p.relative_to(work)):digest(p) for p in [work/'kss.json',work/'seoul/manifest.json']},
         sources=sources))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['kss','combine'])
    p.add_argument('--work',type=Path,default=WORK)
    args = p.parse_args()
    check(HERE/'donor-protocol.md', PROTOCOL)
    dest = args.work.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    {'kss':prepare_kss,'combine':combine}[args.stage](dest)
