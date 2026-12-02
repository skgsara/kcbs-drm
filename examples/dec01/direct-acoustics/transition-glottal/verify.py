"""Compare direct first-impulse extraction with stock output on four open A1 clips."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evs_transition_glottal import transition_glottal


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build_observer(src, tmp):
    unit = src / 'lib_dec/transition_dec.c'
    text = unit.read_text()
    anchor = '    pred_lt4_tc( exc, *T0, *T0_frac, inter4_2, imp_pos, i_subfr );'
    if text.count(anchor) != 1:
        raise ValueError('stock tc_dec observation point changed')
    observer = ('    observe_glottal(st->next_bit_pos - 13, tc_subfr, i_subfr, '
                'imp_shape, imp_pos, imp_sign, imp_gain, exc + i_subfr);\n')
    instrumented = tmp / unit.name
    declaration = 'void observe_glottal(int,int,int,int,int,int,int,const float*);\n'
    instrumented.write_text(declaration + text.replace(anchor, observer + anchor))
    stock = [instrumented if path == unit else path for directory in ('lib_com', 'lib_dec')
             for path in sorted((src / directory).glob('*.c'))]
    executable = tmp / 'observe'
    subprocess.run(['gcc', '-std=gnu99', '-O0', '-fno-strict-aliasing',
                    *['-I'+str(src / d) for d in ('lib_com', 'lib_dec', 'lib_enc')],
                    *stock, HERE / 'observe.c', '-Wl,--wrap=read_indices', '-lm',
                    '-o', executable], check=True)
    return executable


def check_clip(clip, reference, observer, tmp):
    stream, pcm = clip / 'speech.192', clip / 'clean.pcm'
    if (digest(stream), digest(pcm)) != (reference['stream_sha256'], reference['clean_sha256']):
        raise ValueError(f'public authored reference mismatch for {clip.name}')
    g192 = np.fromfile(stream, '<u2').reshape(-1, 266)
    assert np.all(g192[:, 0] == 0x6b21) and np.all(g192[:, 1] == 264)
    assert np.isin(g192[:, 2:], (0x7f, 0x81)).all()
    words = np.packbits(g192[:, 2:] == 0x81, axis=1)
    mask = np.ones_like(words, bool)
    mask[:, 1::3] = False
    inputs = np.where(mask, words, np.uint8(0))
    result = transition_glottal(inputs, mask)
    source_rows = result['source_row']
    offset_in_result = {int(frame): i for i, frame in enumerate(source_rows)}
    pcm_out = tmp / 'observed.pcm'
    trace = subprocess.run([observer, '-q', '32', stream, pcm_out], check=True, capture_output=True)
    if digest(pcm_out) != digest(pcm):
        raise ValueError('observer changed output PCM')
    found = set()
    matched_trace = sha256()
    for line in trace.stderr.splitlines():
        if not line.startswith(b'GLOTTAL '):
            continue
        tokens = line.split()
        frame, start, tc, sf, shape, pos, sign, gain = map(int, tokens[1:9])
        # The observer emits every stock TRANSITION impulse, across layout classes.
        # Independently match the branch on the stock and projection sides.
        if (words[frame, 0] & 0xfc) != 0x60 or tc != 1:
            continue
        if frame not in offset_in_result or frame in found or (start, sf) != (64, 0):
            raise ValueError('unexpected TC_0_0 trace coordinate')
        i = offset_in_result[frame]
        direct_fields = tuple(int(result[key][i]) for key in ('shape_index', 'position', 'sign_bit', 'gain_index'))
        assert direct_fields == (shape, pos, sign, gain)
        stock = np.asarray([float.fromhex(x.decode()) for x in tokens[9:]], dtype=np.float32)
        np.testing.assert_array_equal(stock.view(np.uint32), result['prototype'][i].view(np.uint32))
        found.add(frame)
        matched_trace.update(line + b'\n')
    assert found == set(offset_in_result)
    return dict(name=clip.name, frames=len(words), frames_matching_stock=len(found),
                excitation_samples_matching_bits=64*len(found),
                shapes=np.unique(result['shape_index']).tolist(), sign_bits=np.unique(result['sign_bit']).tolist(),
                gain_indices=np.unique(result['gain_index']).tolist(),
                clipped_at_subframe_edge=int(((result['position'] < 8) | (result['position'] > 55)).sum()),
                stream_sha256=digest(stream), stock_and_observer_pcm_sha256=digest(pcm),
                stock_matched_trace_sha256=matched_trace.hexdigest())


def coverage(base):
    census = {}
    for band in ('3205', '6140'):
        for label in ('default', 'diversity'):
            run = base / f'{band}-{label}'
            report = json.loads((run / 'report.json').read_text())
            section = report['diversity'] if label == 'diversity' else report
            proj = run / section['direct_slots']['file']
            with np.load(proj, allow_pickle=False) as data:
                words = data['direct_octets'].reshape(-1, 33)
                mask = data['direct_octet_mask'].reshape(-1, 33)
            fields = transition_glottal(words, mask)
            mode = words[:, 0]
            count = len(fields['source_row'])
            census[run.name] = dict(native_projection_sha256=digest(proj),
                                     transition_family=int((mask[:, 0] & ((mode & 0xfc) == 0x60)).sum()),
                                     tc_0_0=int((mask[:, 0] & ((mode & 0xfe) == 0x62)).sum()),
                                     complete_prototypes=count, excitation_samples=64*count)
    return census


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--a1', type=Path, default=ROOT / 'work/dec01-iq/issue4-acelp/run1')
    p.add_argument('--reception', type=Path, default=ROOT / 'work/dec02-pitch')
    p.add_argument('--stock', type=Path, default=ROOT / 'work/ref/evs/src/c-code')
    args = p.parse_args()
    references = HERE.parent / 'issue4-acelp/result.json'
    sources = json.loads(references.read_text())['sources']
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        executable = build_observer(args.stock, tmp)
        rows = [check_clip(args.a1 / source['name'], source, executable, tmp) for source in sources]
    paths = [HERE / 'verify.py', HERE / 'observe.c', references, ROOT / 'scripts/evs_transition_glottal.py',
             args.stock / 'lib_dec/transition_dec.c', args.stock / 'lib_com/rom_com.c']
    def path_key(path):
        return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name
    report = dict(stock_reference='3GPP TS 26.443 floating-point good-frame decoder',
                  sources=rows, total_matched_frames=sum(r['frames_matching_stock'] for r in rows),
                  total_matched_samples=sum(r['excitation_samples_matching_bits'] for r in rows),
                  reception=coverage(args.reception), sha256={path_key(p): digest(p) for p in paths})
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
