"""Transmit and receive the frozen KSS selection. Extract transcripts only for offline scoring."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys

import pyarrow.parquet as parquet
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'korean-readback'))
from receive import receive, seal_controls
from transmission import ROOT, assemble, check, digest, save, transmit

WORK = ROOT/'work/dec02-spectrum/kss-readback'
PROTOCOL = '856dcdbee55397dedc8b4f75290fc4e235e480638e9f71d1248c33a18a55a792'
SHARD = '31ad648360f30ac4a21e89a22ee88ca18198a5a57e184afd63c2cc285190a214'
INDICES = range(0, 1536, 48)


def select(path, columns):
    chosen = set(INDICES)
    table = parquet.ParquetFile(check(path,SHARD))
    rows = {}
    offset = 0
    for batch in table.iter_batches(batch_size=8,columns=columns):
        for i in sorted(chosen.intersection(range(offset,offset+len(batch)))):
            rows[i] = batch.slice(i-offset,1).to_pylist()[0]
        offset += len(batch)
        if offset>max(chosen):
            break
    if set(rows)!=chosen:
        raise ValueError('the published shard is missing selected rows')
    return rows


def author(work):
    source = select(work/'original.parquet',['audio'])
    items = []
    for i,row in source.items():
        audio = row['audio']
        info = sf.info(BytesIO(audio['bytes']))
        if info.samplerate!=44100 or info.channels not in (1,2) or info.format!='WAV':
            raise ValueError(f'different original audio format in row {i}: {info}')
        items.append(dict(filename=f'kss-shard0-row-{i:04d}.wav',row_index=i,original_samples=info.frames,original_rate=info.samplerate,source_channels=info.channels))
    def load(row):
        content = source[row['row_index']]['audio']['bytes']
        signal,rate = sf.read(BytesIO(content),dtype='float64',always_2d=True)
        if rate!=44100 or signal.shape!=(row['original_samples'],row['source_channels']):
            raise ValueError('incorrect native source clock')
        return resample_poly(signal.mean(axis=1),320,441),sha256(content).hexdigest()
    programme = assemble(items,load)
    transmit(work,items,programme,PROTOCOL,2026120213,dict(shard_sha256=SHARD))


def export_references(work):
    # Read text only after the receiver has sealed both estimates.
    import json
    receipt = json.loads((work/'frozen.json').read_bytes())
    if receipt['protocol_sha256']!=PROTOCOL:
        raise ValueError('the receiver seal uses a different protocol')
    rows = select(work/'original.parquet',['expanded_script'])
    refs = {item['filename']:rows[item['row_index']]['expanded_script'] for item in receipt['utterances']}
    if len(refs)!=len(INDICES) or not all(refs.values()):
        raise ValueError('incomplete reference texts')
    save(work/'references.json',refs)
    print('Reference map SHA-256',digest(work/'references.json'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('transmit','receive','references'))
    parser.add_argument('--work',type=Path,default=WORK)
    args = parser.parse_args()
    check(HERE/'protocol.md',PROTOCOL)
    folder = args.work.resolve()
    if args.action=='transmit':
        author(folder)
    elif args.action=='receive':
        receive(folder/'challenge.wav',folder)
        seal_controls(folder,PROTOCOL)
    else:
        export_references(folder)
