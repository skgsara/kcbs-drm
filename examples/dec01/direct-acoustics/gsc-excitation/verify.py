"""Check noisy AUDIO excitation fields against stock on open encoded recordings."""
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
sys.path.insert(0, str(ROOT/'scripts'))
from evs_gsc_excitation import gsc_excitation


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def observer(src, tmp):
    active = 'st->GSC_noisy_speech && core_brate == ACELP_7k20 && coder_type == LOCAL_CT'
    injection = {
        'dec_pit_exc.c': ('        pred_lt4( &exc[i_subfr]',
                          'if (st->GSC_noisy_speech) fprintf(stderr,"GSC_P %d %d %d %a\\n",'
                          'gsc_frame, i_subfr/64, st->next_bit_pos, (double)*pt_pitch);'),
        'gain_dec.c': ('        *gain_pit = qua_table[index * 2];',
                       f'if ({active}) fprintf(stderr,"GSC_G %d %d %d %d %d %a %a\\n",'
                       'gsc_frame, i_subfr/64, st->next_bit_pos-nBits, nBits, index, '
                       '(double)qua_table[2*index],(double)qua_table[2*index+1]);'),
        'inov_dec.c': ('    cb_shape( 1, 1, 0, sharpFlag',
                       f'if ({active}) {{ fprintf(stderr,"GSC_C %d %d %d",gsc_frame, i_subfr/64, '
                       'st->next_bit_pos-nBits); for(int j=0;j<64;j++) fprintf(stderr," %d",(int)code[j]);'
                       ' fputc(\'\\n\',stderr); }'),
    }
    paths = []
    for directory in ('lib_com', 'lib_dec'):
        for path in sorted((src/directory).glob('*.c')):
            if path.name in injection:
                text = path.read_text()
                anchor, hook = injection[path.name]
                if text.count(anchor) != 1:
                    raise ValueError(f'stock observation point changed in {path.name}')
                path = tmp/path.name
                path.write_text('extern int gsc_frame;\n'+text.replace(anchor, hook+'\n'+anchor))
            paths.append(path)
    binary = tmp/'observe'
    subprocess.run(['gcc','-std=gnu99','-O0','-fno-strict-aliasing',
                    *['-I'+str(src/d) for d in ('lib_com','lib_dec','lib_enc')], *paths,
                    HERE/'frame.c','-Wl,--wrap=read_indices','-lm','-o',binary],check=True)
    return binary


def stock_test(name, stream, pcm, stock_args, binary, tmp):
    encoded = np.fromfile(stream, '<u2').reshape(-1, 266)
    assert (encoded[:,0] == 0x6b21).all() and (encoded[:,1] == 264).all()
    assert np.isin(encoded[:,2:], (0x7f, 0x81)).all()
    words = np.packbits(encoded[:,2:] == 0x81, axis=1)
    mask = np.ones_like(words, bool)
    mask[:,1::3] = False
    expected_full = gsc_excitation(words, np.ones_like(words, bool))
    fields = gsc_excitation(np.where(mask, words, np.uint8(0)), mask)
    for key in ('source_row','gain_indices','pitch_gains','innovation_factors','pulse_positions','pulse_signs'):
        np.testing.assert_array_equal(fields[key], expected_full[key])
    index = {int(frame): i for i, frame in enumerate(fields['source_row'])}
    output = tmp/'observed.pcm'
    run = subprocess.run([binary, '-q', *stock_args, stream, output], check=True, capture_output=True)
    if digest(output) != digest(pcm):
        raise ValueError(f'{name}: observer changed clean PCM')
    seen = set()
    fingerprint = sha256()
    for line in run.stderr.splitlines():
        if not line.startswith(b'GSC_'):
            continue
        label, frame, sf, *items = line.split()
        frame, sf = int(frame), int(sf)
        # Use stock invocation as the independent applicability verdict. Other
        # bit rates/layouts can also call this routine in stock lib_dec.
        if (words[frame, 0] & 0xfc) != 0x68:
            continue
        i = index[frame]
        key = frame, sf, label
        assert key not in seen
        seen.add(key)
        fingerprint.update(line+b'\n')
        if label == b'GSC_P':
            end, true_lag = int(items[0]), float.fromhex(items[1].decode())
            assert end == (57,81,107,130)[sf]
            low, high = fields['lag_bounds'][i,sf]
            assert low <= true_lag <= high
            np.testing.assert_array_equal(expected_full['lag_bounds'][i,sf], [true_lag,true_lag])
        elif label == b'GSC_G' and sf < 3:
            pos, width, raw = map(int, items[:3])
            vals = [float.fromhex(x.decode()) for x in items[3:]]
            assert (pos, width) == ((69,7),(93,6),(119,6))[sf]
            assert fields['gain_indices'][i,sf] == raw
            np.testing.assert_array_equal([fields['pitch_gains'][i,sf],fields['innovation_factors'][i,sf]], vals)
        elif label == b'GSC_C' and sf >= 2:
            assert int(items[0]) == (107 if sf == 2 else 130)
            code = np.asarray(items[1:], dtype=np.int8)
            for col, stride, track in ([(0,2,1)] if sf == 2 else [(1,4,2),(2,4,3)]):
                locations = np.flatnonzero(code[track::stride]) * stride + track
                np.testing.assert_array_equal(locations,[fields['pulse_positions'][i,col]])
                assert code[locations[0]] == fields['pulse_signs'][i,col]
    assert len(seen) == 12*len(index)
    return dict(name=name, words=len(words), noisy_audio_words=len(index), stock_lags_within_bounds=4*len(index),
                exact_full_input_lags=4*len(index), exact_joint_gain_pairs=3*len(index),
                exact_signed_pulses=3*len(index), matched_trace_sha256=fingerprint.hexdigest(),
                g192_sha256=digest(stream), stock_and_observer_pcm_sha256=digest(pcm))


def reception(base):
    table = {}
    for freq in ('3205','6140'):
        for label in ('default','diversity'):
            run = base/f'{freq}-{label}'
            report = json.loads((run/'report.json').read_text())
            section = report['diversity'] if label == 'diversity' else report
            path = run/section['direct_slots']['file']
            with np.load(path, allow_pickle=False) as data:
                words, mask = data['direct_octets'].reshape(-1,33), data['direct_octet_mask'].reshape(-1,33)
            fields = gsc_excitation(words, mask)
            bounds = fields['lag_bounds']
            width = bounds[:,:,1] - bounds[:,:,0]
            semitones = 12*np.log2(bounds[:,:,1].astype(float)/bounds[:,:,0])
            table[run.name] = dict(projection_sha256=digest(path),words=len(bounds),
                                   lag_intervals_by_sf=np.isfinite(width).sum(axis=0).tolist(),
                                   exact_gains_by_sf=(fields['gain_indices']>=0).sum(axis=0).tolist(),
                                   signed_pulses_by_column=(fields['pulse_signs']!=0).sum(axis=0).tolist(),
                                   median_width_samples=np.nanmedian(width,axis=0).tolist() if len(bounds) else [],
                                   median_width_semitones=np.nanmedian(semitones,axis=0).tolist() if len(bounds) else [],
                                   width_at_most_one_semitone=(semitones<=1).sum(axis=0).tolist())
    return table


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--stock',type=Path,default=ROOT/'work/ref/evs/src/c-code')
    p.add_argument('--a1',type=Path,default=ROOT/'work/dec01-iq/issue4-acelp/run1')
    p.add_argument('--noisy',type=Path,default=ROOT/'work/dec01-iq/observed-acoustics/gsc')
    p.add_argument('--reception',type=Path,default=ROOT/'work/dec02-pitch')
    args=p.parse_args()
    sources = HERE.parent/'issue4-acelp/result.json'
    recordings = []
    for source in json.loads(sources.read_text())['sources']:
        base = args.a1/source['name']
        stream, pcm = base/'speech.192', base/'clean.pcm'
        assert (digest(stream),digest(pcm)) == (source['stream_sha256'],source['clean_sha256'])
        recordings.append((source['name'],stream,pcm,['32']))
    stream, pcm = args.noisy/'authored-noisy.192', args.noisy/'authored-noisy.pcm'
    assert digest(stream) == '9faca68369a79d4e462ed2713b265733c36302241630fcedcd29f9b3c43c0176'
    assert digest(pcm) == '1b4ae6b93ccc69c2f8850e7933b9d73554268d0061fe91321fed922bbf7434ec'
    recordings.append(('authored-noisy-korean',stream,pcm,['-no_delay_cmp','16']))
    with TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        binary = observer(args.stock,tmp)
        rows = [stock_test(*record, binary, tmp) for record in recordings]
    srcs = ('lib_dec/dec_pit_exc.c','lib_dec/pit_dec.c','lib_dec/inov_dec.c','lib_dec/gain_dec.c',
            'lib_dec/dec2t32.c','lib_dec/dec4t64.c','lib_dec/dec_acelp.c','lib_com/limit_t0.c','lib_com/rom_com.c')
    files = [HERE/'verify.py',HERE/'frame.c',sources,ROOT/'scripts/evs_gsc_excitation.py',
             ROOT/'scripts/evs_direct_subframe_pitch.py',ROOT/'scripts/evs_direct_gains.py']
    hashes = {str(path.relative_to(ROOT)):digest(path) for path in files}
    hashes.update({key:digest(args.stock/key) for key in srcs})
    args.output.write_text(json.dumps(dict(stock=rows, reception=reception(args.reception), sha256=hashes),indent=2)+'\n')


if __name__ == '__main__':
    main()
