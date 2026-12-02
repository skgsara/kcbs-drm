"""Check interval-derived lattice observations against stock intermediate values."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from physical import observed_shell, partitions

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SRC = ROOT/'work/ref/evs/src/c-code'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(tmp):
    lvq = SRC/'lib_com/mslvq_com.c'
    includes = ['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]
    subprocess.run(['gcc','-std=gnu99','-ffunction-sections','-fdata-sections',*includes,
                    lvq,SRC/'lib_com/rom_com.c',HERE/'boundaries.c','-Wl,--gc-sections','-lm',
                    '-o',tmp/'boundaries'],check=True)
    text = subprocess.check_output([tmp/'boundaries'],text=True)
    original = lvq.read_text()
    modified = original
    additions = {
        '    float scale;':'    float scale; int observed_leader=-1; float observed_scale=0;',
        '        decode_comb(index1-table_no_cv[i-1], x_lvq, i-1 );':
            '        observed_leader=i-1;\n        decode_comb(index1-table_no_cv[i-1], x_lvq, i-1 );',
        '        scale = p_scales[mode_glb*len_scales+idx_scale];':
            '        scale = p_scales[mode_glb*len_scales+idx_scale]; observed_scale=scale;',
        '    /* second subvector */':'''    fprintf(stderr,"LATTICE %ld %d %.9g",frame,observed_leader,observed_scale);
    for (int j=0; j<LATTICE_DIM; ++j) fprintf(stderr," %.9g",x_lvq[j]);
    fprintf(stderr,"\\n");
    /* second subvector */'''
    }
    for marker,replacement in additions.items():
        assert modified.count(marker) == 1
        modified = modified.replace(marker,replacement)
    probe = tmp/'mslvq_probe.c'
    probe.write_text('#include <stdio.h>\nextern long frame;\n'+modified)
    sources = [p for directory in ('lib_com','lib_dec') for p in sorted((SRC/directory).glob('*.c')) if p != lvq]
    subprocess.run(['gcc','-std=gnu99','-fno-strict-aliasing','-O0',*includes,
                    *sources,probe,'-lm','-o',tmp/'observe'],check=True)
    return text


def coverage(values):
    fields = {name:int(np.isfinite(a).sum()) for name,a in values.items()}
    known = np.isfinite(values['coordinate_sign'])
    fields['coordinate_sign_by_dimension'] = known.sum(axis=0).tolist()
    fields['frames_with_coordinate_sign'] = int(known.any(axis=1).sum())
    return fields


def run(dest):
    paths = [Path(__file__),HERE/'physical.py',HERE/'boundaries.c',SRC/'lib_com/mslvq_com.c',SRC/'lib_com/rom_com.c']
    result = dict(hashes={str(p.relative_to(ROOT)):digest(p) for p in paths},development={},received={})
    with TemporaryDirectory() as tmp:
        t = Path(tmp)
        text = build(t)
        result['public_boundaries_sha256'] = sha256(text.encode()).hexdigest()
        tables = partitions(text)
        folds = json.loads((HERE.parent/'predicted-lpc/result.json').read_bytes())['folds']
        for fold in folds:
            stream = ROOT/'work/dec01-iq/issue4-acelp/run1'/fold['target']/'speech.192'
            assert digest(stream) == fold['stream_sha256']
            raw = np.fromfile(stream,'<u2').reshape(-1,266)
            words = np.packbits(raw[:,2:]==0x81,axis=1)
            mask = np.broadcast_to(np.arange(33)%3!=1,words.shape)
            partial = observed_shell(np.where(mask,words,0),mask,tables)
            full = observed_shell(words,np.ones_like(words,bool),tables)
            trace = subprocess.run([t/'observe','-q','32',stream,t/'out.pcm'],
                                   check=True,capture_output=True,text=True)
            assert digest(t/'out.pcm') == fold['pcm_sha256']
            observed = np.zeros(len(words),bool)
            for line in trace.stderr.splitlines():
                if not line.startswith('LATTICE '):
                    continue
                _,slot,leader,scale,*vector = line.split()
                i = int(slot)
                if not np.isfinite(full['leader'][i]):
                    continue
                assert not observed[i]
                observed[i] = True
                x = np.array(vector,dtype=np.float64)
                for fields in (full,partial):
                    for name,actual in (('scale',float(scale)),('norm2', x@x),('leader',int(leader))):
                        expect = fields[name][i]
                        if np.isfinite(expect):
                            assert np.isclose(expect,actual,rtol=3e-7,atol=1e-12),(i,name,expect,actual)
                    if np.isfinite(fields['uniform_magnitude'][i]):
                        assert np.allclose(np.abs(x),fields['uniform_magnitude'][i],rtol=3e-7,atol=1e-12)
                    signs = fields['coordinate_sign'][i]
                    found = np.isfinite(signs)
                    np.testing.assert_array_equal(signs[found],np.sign(x[found]))
            np.testing.assert_array_equal(observed,np.isfinite(full['leader']))
            result['development'][fold['target']] = dict(stream_sha256=fold['stream_sha256'],
                matching_stock_pcm_sha256=fold['pcm_sha256'],all_fields=coverage(full),direct_fields=coverage(partial))
    for band in (3205,6140):
        path = ROOT/f'work/dec01-iq/spectrum-{band}/diversity/transport/direct-slots.npz'
        with np.load(path,allow_pickle=False) as d:
            w,m = d['direct_octets'].reshape(-1,33),d['direct_octet_mask'].reshape(-1,33)
        v = observed_shell(w,m,tables)
        result['received'][str(band)] = dict(projection_sha256=digest(path),direct_fields=coverage(v))
    with dest.open('x') as f:
        json.dump(result,f,indent=2)
        f.write('\n')


if __name__ == '__main__':
    run(Path(sys.argv[1]))
