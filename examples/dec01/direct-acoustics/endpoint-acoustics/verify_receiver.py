"""Compare production reader and exported archives with the stock-validated study."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from physical import partitions, observed_shell

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_lsf_residual import export_lsf_residual, lsf_residual


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare(words,mask,tables):
    result = lsf_residual(words,mask)
    study = observed_shell(words.reshape(-1,33),mask.reshape(-1,33),tables)
    for key,name in (('scale','scale'),('squared_norm','norm2'),('leader','leader'),('coordinate_sign','coordinate_sign')):
        expected = study[name].reshape(result[key].shape)
        observed = np.isfinite(expected)
        np.testing.assert_array_equal(result[key+'_mask'],observed)
        np.testing.assert_allclose(result[key][observed],expected[observed],rtol=2e-8,atol=0)
    return result


def verify(output):
    stock = json.loads((HERE/'physical.json').read_bytes())
    public = HERE/'public-lvq-partitions.txt'
    assert digest(public) == stock['public_boundaries_sha256']
    tables = partitions(public.read_text())
    result = dict(reader_sha256=digest(ROOT/'scripts/evs_direct_lsf_residual.py'),
                  stock_receipt_sha256=digest(HERE/'physical.json'),development={},received={})
    for source,case in stock['development'].items():
        stream = ROOT/'work/dec01-iq/issue4-acelp/run1'/source/'speech.192'
        assert digest(stream) == case['stream_sha256']
        raw = np.fromfile(stream,'<u2').reshape(-1,266)
        words = np.packbits(raw[:,2:]==0x81,axis=1)
        for direct in (True,False):
            mask = np.ones(words.shape,bool)
            if direct:
                mask[:,1::3] = False
            compare(np.where(mask,words,0),mask,tables)
        result['development'][source] = dict(full_and_direct_match=True,frames=len(words))
    with TemporaryDirectory() as tmp:
        for band,case in stock['received'].items():
            src = ROOT/f'work/dec01-iq/spectrum-{band}/diversity/transport/direct-slots.npz'
            assert digest(src) == case['projection_sha256']
            with np.load(src,allow_pickle=False) as data:
                words, mask, ticks = data['direct_octets'],data['direct_octet_mask'],data['ticks']
            fields = compare(words,mask,tables)
            dst = Path(tmp)/f'{band}.npz'
            report = export_lsf_residual(src,dst)
            with np.load(dst,allow_pickle=False) as archived:
                selected = fields['scale_mask'] | fields['squared_norm_mask'] | fields['leader_mask']
                selected |= fields['coordinate_sign_mask'].any(axis=-1)
                rows,slots = np.nonzero(selected)
                np.testing.assert_array_equal(archived['ticks'],ticks[rows])
                np.testing.assert_array_equal(archived['slots'],slots)
                np.testing.assert_array_equal(archived['mode_octets'],words[rows,slots,0])
                for key,values in fields.items():
                    np.testing.assert_array_equal(archived[key], values[rows,slots])
            result['received'][band] = dict(sparse_archive_matches=True,**report)
    with output.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
