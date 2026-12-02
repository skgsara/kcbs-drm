"""Check transition TBE index domains against stock read positions and complete signed audio."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

from fields import CLASS_START, MODE_CLASSES, WIDTHS, consistent_bits, domains
from observe import HERE, ROOT, STOCK, WORK, build
sys.path.insert(0, str(ROOT/'scripts'))
from project_evs_group import DIRECT_COLUMNS as DIRECT
from estimate_kcbs_speech import observed

FIELD = ROOT/'work/dec02-spectrum'
PROTO = 'ede42d9efa6237f0bdad9e3feadf5ac3230af11aa32122ccdccc6b920176fb17'
SEOUL = 'e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249'
SOURCES = 'f7ca98d6b7a8851c829bf2da5c925ea28b4adff6f63e3bbf527aa2a97b5511a6'
KSS = '288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'
FLEURS = '4f22ca97c7f4c2ab8d85587b61bffd30acfe362aa8632feccdfe24b72afc3e59'
DECODER = 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'


def digest(p):
    with p.open('rb') as file:
        return file_digest(file,'sha256').hexdigest()


def checked(p, pin):
    if digest(p) != pin:
        raise ValueError('Changed artifact '+str(p))
    return p


def read(p, pin):
    return json.loads(checked(p, pin).read_bytes())


def sources():
    rows = {}
    projections = read(FIELD/'spectrum-trajectory/sealed.json', SOURCES)['sources']
    for name, folder, projection, stream_name, frozen_pin in [
        ('kss','kss-readback-labelled','programme-slots.npz','speech.192',KSS),
        ('fleurs','korean-readback/bandwidth-control','a/programme-slots.npz','forced/speech.192',FLEURS)]:
        base = FIELD/folder
        frozen = read(base/'frozen.json', frozen_pin)
        expected = 'cae7937b2fc07b1fd5169afd054365e6c7820bf8f64b1a828877fd72a475cedf' if name == 'kss' else frozen['stock_stream_sha256']
        stock = frozen['files']['stock']
        rate, pcm = wavfile.read(checked(base/stock['path'],stock['sha256']))
        assert rate == 32000 and pcm.dtype == np.int16
        rows[name] = (checked(base/stream_name,expected), checked(base/projection,projections[name]['projection_sha256']),
                      sha256(pcm.astype('<i2').tobytes()).hexdigest())
    for r in read(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json',SEOUL)['sources']:
        name = r['source']
        base = FIELD/'speaker-diversity/holdouts'/name
        rows[name] = (checked(base/'speech.192',r['reference_stream_sha256']),
                      checked(base/'projected.npz',projections[name]['projection_sha256']), r['reference_pcm_s16le_sha256'])
    return rows


def run(name, stream):
    stdout = WORK/(name+'.log')
    with stdout.open('x') as log:
        subprocess.run([WORK/'build/observer','-q','32',stream,WORK/(name+'.pcm')],check=True,stdout=log,stderr=log,
                       env={**os.environ,'KCBS_TBE_TSV':str(WORK/(name+'.tsv'))})


def load_projection(path):
    with np.load(path, allow_pickle=False) as archive:
        if 'words' in archive:
            coord = archive['coords']
            words = archive['words']
            mask = archive['observed']
            if not np.array_equal(mask,np.broadcast_to(DIRECT,words.shape)):
                raise ValueError('Incorrect direct mask')
        else:
            coord, words = observed(path)
    if np.any(np.diff(coord) != 1) or np.any(words[:,~DIRECT]):
        raise ValueError('Incomplete or modified projection')
    return words


def numeric_definite(bitset):
    return bitset > 0 and bitset & (bitset-1) == 0


def examine(name, stream, projection, stock_hash):
    pcm = checked(WORK/(name+'.pcm'), stock_hash)
    direct = load_projection(projection)
    raw = np.fromfile(stream, '<u2').reshape(-1,266)
    if np.any(raw[:,0] != 0x6b21) or np.any(raw[:,1] != 264) or not np.isin(raw[:,2:], [0x7f,0x81]).all():
        raise ValueError('Incomplete standard primary G.192 frames')
    bits = (raw[:,2:]==0x81).astype(np.uint8)
    if not np.array_equal(np.packbits(bits,axis=1)[:,DIRECT],direct[:,DIRECT]):
        raise ValueError('The native IQ arrays differ from the independently encoded clear-word projection')
    if pcm.stat().st_size != len(direct)*640*2:
        raise ValueError('Stock signed output duration changed')
    expected = set(np.flatnonzero(np.isin(direct[:,0], tuple(MODE_CLASSES))))
    tested = set()
    rng = np.random.default_rng(2026120308)
    layout_counts, controls, mode_counts = Counter(), Counter(), Counter()
    fields, known_bits = {}, {}
    trace = WORK/(name+'.tsv')
    with trace.open() as handle:
        for row in csv.DictReader(handle,delimiter='\t'):
            index, code, begin, end = (int(row[x]) for x in ('row','tc','begin','end'))
            mode = int(direct[index,0])
            if end-begin != sum(WIDTHS.values()):
                raise ValueError('Unexpected extension width')
            position = begin
            for label,width in WIDTHS.items():
                number=0
                for bit in bits[index, position:position+width]:
                    number = number*2+int(bit)
                if number != int(row[label]):
                    raise ValueError(f'Stock index at the wrong bits: {name}/{index}/{label}')
                position += width
            if index not in expected:
                if code != -1 or begin != 233:
                    raise ValueError('Unexpected nontransition TBE layout')
                controls[f'{mode:02x}'] += 1
                continue
            if code not in MODE_CLASSES[mode] or begin != CLASS_START[code] or index in tested:
                raise ValueError('Unexpected true transition layout or duplicate word')
            tested.add(index)
            possibilities = domains(direct[index],DIRECT)
            wrong = direct[index].copy()
            wrong[~DIRECT] = rng.integers(0,256,size=(~DIRECT).sum(),dtype=np.uint8)
            if possibilities != domains(wrong,DIRECT):
                raise ValueError('An unobserved octet affected decoding')
            layout_counts[(code,begin)] += 1
            mode_key = f'{mode:02x}'
            mode_counts[mode_key] += 1
            for key,domain in possibilities.items():
                truth = int(row[key])
                if not (domain & (1<<truth)):
                    raise ValueError('Public domain excluded the actual stock index')
                value, mask = consistent_bits(domain, WIDTHS[key])
                if truth & mask != value:
                    raise ValueError('Certified bits differ from the stock index')
                if mode_key not in fields:
                    fields[mode_key], known_bits[mode_key] = Counter(), Counter()
                fields[mode_key][key] += int(numeric_definite(domain))
                known_bits[mode_key][key] += mask.bit_count()
    if tested != expected:
        raise ValueError('Incomplete per-word transition trace')
    return dict(words=len(direct), transition_words=len(tested), mode_counts=dict(sorted(mode_counts.items())),
                true_layout_observations=[dict(tc=key[0],start=key[1],words=count) for key,count in sorted(layout_counts.items())],
                control_mode_counts=dict(sorted(controls.items())), exact_indices={m:dict(v) for m,v in fields.items()},
                exact_bits={m:dict(v) for m,v in known_bits.items()}, stock_pcm_s16le_sha256=stock_hash,
                full_stock_stream_sha256=digest(stream),native_projection_sha256=digest(projection),trace_sha256=digest(trace))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['run','check'])
    parser.add_argument('--out',type=Path,default=HERE/'stock.json')
    args=parser.parse_args()
    checked(HERE/'protocol.md',PROTO)
    checked(ROOT/'work/evs_gcc_independent/EVS_dec',DECODER)
    rows = sources()
    if args.action == 'run':
        build()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda item:run(item[0], item[1][0]), rows.items()))
    result={name:examine(name,*info) for name, info in rows.items()}
    all_layouts={row['tc'] for source in result.values() for row in source['true_layout_observations']}
    if all_layouts != set(CLASS_START):
        raise ValueError('At least one legal class is untested')
    source_files=['lib_dec/acelp_core_dec.c','lib_dec/swb_tbe_dec.c','lib_dec/transition_dec.c','lib_com/bitstream.c']
    receipt=dict(protocol_sha256=PROTO, stock_source_sha256={n:digest(STOCK/n) for n in source_files},original_decoder_sha256=DECODER,
                 hook_sha256=digest(HERE/'observe.c'), python_hooks_sha256=digest(HERE/'observe.py'), fields_sha256=digest(HERE/'fields.py'),
                 checker_sha256=digest(Path(__file__)), class_start=CLASS_START, widths=WIDTHS,
                 transition_words=sum(v['transition_words'] for v in result.values()), sources=result)
    with args.out.open('x') as out:
        json.dump(receipt,out,indent=2);out.write('\n')


if __name__ == '__main__':
    main()
