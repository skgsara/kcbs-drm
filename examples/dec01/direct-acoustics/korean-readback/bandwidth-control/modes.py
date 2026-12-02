"""Read 13.2 kb/s format labels from the original and intervention IQs."""
import argparse
from collections import Counter
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT/'scripts'))
from estimate_kcbs_speech import observed

WORK = ROOT/'work/dec02-spectrum/korean-readback/bandwidth-control'
NOV28 = ROOT/'work/dec02-spectrum/simulcast-validation/receiver-waveform/transport/direct-slots.npz'
NOV28_SHA = 'a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e'
ARCHIVE_SHA = 'f3e0928f917fe67a620a37578757b0db00e0ca216481a96a99ea8ff5e3b8271b'
ORIGINAL_SEAL = '5ec487bea2c0cbea52978615e5a422ab416ceab6b94d15da78098d5585444248'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f'different input: {path}')
    return path


def format_table(archive):
    with ZipFile(checked(archive, ARCHIVE_SHA)) as outer:
        packed = outer.read('26443-i00-ANSI-C_source_code.zip')
    with ZipFile(BytesIO(packed)) as inner:
        rom = inner.read('c-code/lib_com/rom_com.c').decode('ascii', errors='replace')
    table = rom.split('acelp_sig_tbl[MAX_ACELP_SIG] =', 1)[1]
    entries = table.split('ACELP_13k20, 5,', 1)[1].split('ACELP_32k,', 1)[0]
    tags = re.findall(r'SIG2IND\((\w+),\s*(\w+),\s*(\d),\s*(\d)\)', entries)
    if len(tags) != 32:
        raise ValueError('unexpected EVS signalling table length')
    return tags


def census(octets, tags):
    label = [tags[int(i)>>3] for i in octets]
    return dict(words=len(octets),
                bandwidth=dict(sorted(Counter(e[1] for e in label).items())),
                coder=dict(sorted(Counter(e[0] for e in label).items())),
                masked_octet_6_bits=dict(sorted(Counter(f'0x{int(o)&0xfc:02x}' for o in octets).items())),
                exact_octet=dict(sorted(Counter(f'0x{int(o):02x}' for o in octets).items())))


def total_variation(left, right):
    a, b = np.bincount(left >> 2, minlength=64), np.bincount(right >> 2, minlength=64)
    return float(.5*np.abs(a/a.sum()-b/b.sum()).sum())


def main(work):
    old = json.loads(checked(work.parent/'frozen.json', ORIGINAL_SEAL).read_bytes())
    old_file = checked(work.parent/'programme-slots.npz', old['projection_sha256'])
    new_file = work/'a/programme-slots.npz'
    alt = work/'b/programme-slots.npz'
    sc, sw = observed(old_file)
    fc, fw = observed(new_file)
    cc, cw = observed(alt)
    rc, rw = observed(checked(NOV28, NOV28_SHA))
    np.testing.assert_array_equal(sc, fc)
    np.testing.assert_array_equal(fc, cc)
    np.testing.assert_array_equal(fw, cw)
    np.testing.assert_array_equal(sc, sc[0]+np.arange(15660))
    np.testing.assert_array_equal(rc, 2634849060+np.arange(14840))
    centers = (sc-sc[0])*640+320
    active = np.zeros(len(sc), dtype=bool)
    for item in old['utterances']:
        active |= (centers>=item['start_sample']) & (centers<item['end_sample'])
    table = format_table(work/'ts_126443v190000p0.zip')
    orig, forced, radio = sw[:,0], fw[:,0], rw[:,0]
    counts = {}
    for name, values in [('adaptive_full',orig),('adaptive_source',orig[active]),
                         ('forced_full',forced),('forced_source',forced[active]),('nov28_full',radio)]:
        counts[name] = census(values, table)
        counts[name]['six_bit_distribution_distance_to_nov28'] = total_variation(values, radio)
    return dict(source_word_rule='20 ms word midpoint falls inside an unpadded utterance',
                source_words=int(active.sum()),pause_and_pad_words=int((~active).sum()),
                official_archive_sha256=ARCHIVE_SHA,
                syntax_table=[dict(index=i,coder=c,bandwidth=b,sharpen=int(s),redundant=int(r))
                           for i,(c,b,s,r) in enumerate(table)],counts=counts,
                same_first_octet_words=int((orig==forced).sum()),
                matching_direct_words=int((sw==fw).all(axis=1).sum()),
                inputs={name:digest(p) for name,p in [('stock',old_file),('forced_a',new_file),
                                                    ('forced_b',alt),('nov28',NOV28)]})


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--output',type=Path,default=HERE/'modes.json')
    args = p.parse_args()
    report = main(args.work)
    with args.output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')
