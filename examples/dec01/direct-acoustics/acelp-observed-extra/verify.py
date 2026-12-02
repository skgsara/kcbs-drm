"""Stock trace on authored input plus a census of direct observations on two IQs."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from evs_direct_adaptive_filter import adaptive_excitation_filter

FAMILIES = {0x50: 'generic', 0x98: 'generic_unsharpened', 0x58: 'voiced'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def counts(words, mask, selectors):
    table = {}
    for mode, name in FAMILIES.items():
        selected = mask[..., 0] & ((words[..., 0] & 0xfc) == mode)
        values = selectors[selected]
        table[name] = dict(words=int(selected.sum()),
                           low_pass_by_subframe=(values == 0).sum(axis=0).tolist(),
                           full_band_by_subframe=(values == 1).sum(axis=0).tolist(),
                           unavailable_by_subframe=(values == -1).sum(axis=0).tolist())
    return table


def validate_trace(words, trace):
    full = np.ones(words.shape, bool)
    direct = full.copy()
    direct[..., 1::3] = False
    received = np.where(direct, words, 0)
    all_values = adaptive_excitation_filter(words, full)
    direct_values = adaptive_excitation_filter(received, direct)
    observed = np.zeros(all_values.shape, bool)
    totals = Counter()
    for line in trace.splitlines():
        if not line.startswith('ACF '):
            continue
        slot, sf, start, width, selector, mismatch, changed = map(int, line.split()[1:])
        if int(words[slot, 0] & 0xfc) not in FAMILIES:
            continue
        generic = (words[slot, 0] & 0xfc) != 0x58
        expected_offsets = (64,105,149,190) if generic else (62,102,150,190)
        assert not observed[slot,sf] and (start,width) == (expected_offsets[sf],1)
        assert selector == all_values[slot,sf] and mismatch == 0
        observed[slot,sf] = True
        if direct_values[slot,sf] >= 0:
            assert selector == direct_values[slot,sf]
            totals['direct_selectors_matching_stock'] += 1
        assert selector == 0 or changed == 0
        if selector == 0 and changed:
            totals['low_pass_subframes_changing_at_least_one_sample'] += 1
        totals['samples_matching_expected_kernel'] += 64
    np.testing.assert_array_equal(observed, all_values >= 0)
    assert all((all_values == state).any() for state in (0,1))
    assert totals['low_pass_subframes_changing_at_least_one_sample'] > 0
    assert totals['direct_selectors_matching_stock'] == (direct_values >= 0).sum()
    return dict(totals), counts(words,full,all_values), counts(received,direct,direct_values)


def stock_control():
    src = ROOT/'work/ref/evs/src/c-code'
    evs = ROOT/'work/evs_gcc_independent'
    source = HERE.parent/'unsharpened-generic/verify.py'
    spec = importlib.util.spec_from_file_location('generic_authored',source)
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    with TemporaryDirectory() as tmp:
        t = Path(tmp)
        sources = [p for directory in ('lib_com','lib_dec') for p in sorted((src/directory).glob('*.c'))]
        subprocess.run(['gcc','-std=gnu99','-fno-strict-aliasing','-O0',
                        *['-I'+str(src/p) for p in ('lib_com','lib_dec','lib_enc')],
                        *sources,HERE/'observe.c','-Wl,--wrap=read_indices,--wrap=lp_filt_exc_dec',
                        '-lm','-o',t/'observe'],check=True)
        generator.authored_audio().tofile(t/'in.pcm')
        subprocess.run([evs/'EVS_cod','-q','-no_delay_cmp','-max_band','SWB','13200','32',
                        t/'in.pcm',t/'source.192'],check=True,capture_output=True)
        frames = np.fromfile(t/'source.192','<u2').reshape(-1,266)
        assert (frames[:,0] == 0x6b21).all() and (frames[:,1] == 264).all()
        words = np.packbits(frames[:,2:] == 0x81,axis=1)
        args = ['-q','-no_delay_cmp','32',t/'source.192']
        trace = subprocess.run([t/'observe',*args,t/'observer.pcm'],check=True,capture_output=True,text=True)
        subprocess.run([evs/'EVS_dec',*args,t/'stock.pcm'],check=True,capture_output=True)
        assert (t/'observer.pcm').read_bytes() == (t/'stock.pcm').read_bytes()
        evidence, full, direct = validate_trace(words,trace.stderr)
        return dict(total_authored_frames=len(words),verification=evidence,full=full,direct=direct,
                    sha256={str(p.relative_to(ROOT)): digest(p) for p in (
                        source,HERE/'observe.c',ROOT/'scripts/evs_direct_adaptive_filter.py',
                        evs/'EVS_cod',evs/'EVS_dec',src/'lib_dec/lp_exc_d.c',src/'lib_dec/dec_gen_voic.c'
                    )} | {p:digest(t/p) for p in ('in.pcm','source.192','stock.pcm','observer.pcm')})


def capture_census():
    runs = {}
    for band in ('3205','6140'):
        source = ROOT/f'work/dec01-iq/spectrum-{band}/diversity/transport/direct-slots.npz'
        with np.load(source) as data:
            words, mask = data['direct_octets'], data['direct_octet_mask']
            values = adaptive_excitation_filter(words,mask)
            rows = counts(words,mask,values)
            runs[band] = dict(source=str(source.relative_to(ROOT)),sha256=digest(source),by_layout=rows,
                              available_subframes=int((values >= 0).sum()),
                              low_pass=int((values == 0).sum()),full_band=int((values == 1).sum()))
    return runs


if __name__ == '__main__':
    report = dict(stock=stock_control(),capture_census=capture_census())
    Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+'\n')
