"""Measure unambiguous lattice coordinate signs and amplitudes in Hz."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import subprocess

import numpy as np
from check import digest, public_words
from estimate import HERE, ROOT, SRC, layout_ids, lattice_statistics, quotient_bounds, tables
sys.path.insert(0,str(ROOT/'scripts'))
from evs_direct_lsf_residual import lsf_residual


def probe(tmp, dimensions=8):
    sources = [p for d in ('lib_com','lib_dec') for p in sorted((SRC/d).glob('*.c'))]
    includes = ['-I'+str(SRC/d) for d in ('lib_com','lib_dec','lib_enc')]
    wrap = tmp/'observe.c'
    observer = '''
#include <stdio.h>
extern long frame;
short __real_deindex_lvq(short*,float*,short,short,short,unsigned*,unsigned*,short*);
short __wrap_deindex_lvq(short *i,float *v,short m,short s,short n,unsigned *a,unsigned *b,short *c)
{
    short result=__real_deindex_lvq(i,v,m,s,n,a,b,c);
    fprintf(stderr,"LATTICE %ld",frame);
    for (int j=0;j<8;++j) fprintf(stderr," %.9g",v[j]);
    fprintf(stderr,"\\n");
    return result;
}
'''
    wrap.write_text(observer.replace("j<8", f"j<{dimensions}"))
    executable = tmp/'observe'
    subprocess.run(['cc','-O0','-std=gnu99','-fno-strict-aliasing',*includes,*sources,wrap,
                    '-Wl,--wrap=deindex_lvq','-lm','-o',executable],check=True)
    return executable


def limits(words, mask, books):
    bounds = np.full((len(words),2,8),np.nan)
    layout = layout_ids(words,mask)
    for i,t in enumerate(books):
        at = layout == i
        low,high = quotient_bounds(words[at],mask[at],43-t.width,t.width,len(t.second))
        bounds[at] = lattice_statistics(t.first,low,high)[:,[0,2]]
    return bounds


def describe(words,mask,bounds):
    lo,hi = bounds[:,0],bounds[:,1]
    exact = lo == hi
    plus,minus = lo > 0, hi < 0
    strict = plus | minus
    old = lsf_residual(words,mask)['coordinate_sign']
    if not np.all((old==0) | ((old>0) & plus) | ((old<0) & minus)):
        raise ValueError('lost an existing sign')
    add = strict & (old == 0)
    return dict(frames_with_exact_coordinate=int(exact.any(axis=1).sum()),exact_zero=int((exact & (lo==0)).sum()),
                exact_positive=int((exact & plus).sum()),exact_negative=int((exact & minus).sum()),
                strictly_signed_total=int(strict.sum()),strictly_positive=int(plus.sum()),
                strictly_negative=int(minus.sum()),existing_strict_signs=int((old!=0).sum()),
                additional_strict_signs=int(add.sum()),frames_with_additional_signs=int(add.any(axis=1).sum()),
                up_to_zero=int(((lo<0) & (hi==0)).sum()),up_from_zero=int(((lo==0) & (hi>0)).sum()))


def run(output):
    folds = json.loads((HERE.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        books = tables(tmp)
        observe = probe(tmp)
        rows = []
        for f in folds:
            stream = ROOT/'work/dec01-iq/issue4-acelp/run1'/f['target']/'speech.192'
            if digest(stream)!=f['stream_sha256']:
                raise ValueError('stream hash mismatch')
            words, mask = public_words(stream)
            bounds = limits(words,mask,books)
            truth = np.full(bounds[:,0].shape,np.nan)
            process = subprocess.run([observe,'-q','32',stream,tmp/'traced.pcm'],check=True,capture_output=True,text=True)
            if digest(tmp/'traced.pcm')!=f['pcm_sha256']:
                raise ValueError('observer changed stock PCM')
            for line in process.stderr.splitlines():
                if line.startswith('LATTICE '):
                    _,slot,*values = line.split()
                    i = int(slot)
                    if np.isfinite(bounds[i,0,0]):
                        if np.isfinite(truth[i,0]):
                            raise ValueError('duplicate trace row')
                        truth[i] = np.array(values,float)
            known = np.isfinite(bounds[:,0])
            lo,hi = bounds[:,0][known],bounds[:,1][known]
            if not np.all((lo-.0001<=truth[known]) & (truth[known]<=hi+.0001)):
                raise ValueError('stock coordinate outside a reported interval')
            rows.append(dict(source=f['target'],**describe(words,mask,bounds),validated_intervals=int(known.sum()),
                             matching_stock_pcm=f['pcm_sha256'],stream_sha256=f['stream_sha256']))
        radio = {}
        for k in ('3205','6140'):
            path = ROOT/'work/dec02-pitch'/(k+'-diversity')/'diversity/transport/direct-slots.npz'
            with np.load(path,allow_pickle=False) as dat:
                words,mask = [dat[key].reshape(-1,33) for key in ('direct_octets','direct_octet_mask')]
            radio[k] = dict(projection_sha256=digest(path),**describe(words,mask,limits(words,mask,books)))
        dep = [HERE/'estimate.py',HERE/'check.py',HERE/'lattice.py',HERE/'lattice-protocol.md',HERE/'tables.c',
               ROOT/'scripts/evs_direct_lsf_residual.py',SRC/'lib_com/mslvq_com.c',SRC/'lib_com/rom_com.c']
        result = dict(development=rows,radio=radio,hashes={str(p.relative_to(ROOT)):digest(p) for p in dep})
        with output.open('x') as receipt:
            json.dump(result,receipt,indent=2,allow_nan=False)
            receipt.write('\n')


if __name__ == '__main__':
    run(Path(sys.argv[1]))
