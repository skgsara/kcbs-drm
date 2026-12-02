"""Compare conservative spectrum intervals and centroids with independent stock decoder traces."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from estimate import HERE, ROOT, SRC, observations, tables


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stock(tmp):
    """Observe residuals and endpoints inside the normal decoder without changing its calculations."""
    observe = tmp / 'decoder'
    includes = ['-I' + str(SRC / a) for a in ('lib_com', 'lib_dec', 'lib_enc')]
    parse = SRC / 'lib_dec/lsf_dec.c'
    quantize = SRC / 'lib_com/lsf_tools.c'
    data = {'lsf_dec.c': (parse, '    /* Update predictor memory */', 'ENDP', 'qlsf'),
            'lsf_tools.c': (quantize, '    return ber_flag;', 'RSID', 'x')}
    hooks = []
    for name, (source, marker, label, variable) in data.items():
        code = source.read_text()
        if code.count(marker) != 1:
            raise ValueError('ambiguous stock observer location')
        output = (f'    fprintf(stderr,"{label} %ld", frame);\n'
                  f'    for (int j=0; j<16; ++j) fprintf(stderr," %.9g",{variable}[j]);\n'
                  '    fprintf(stderr,"\\n");\n')
        replacement = tmp / name
        replacement.write_text('#include <stdio.h>\nextern long frame;\n' + code.replace(marker, output+marker))
        hooks.append(replacement)
    sources = [p for d in ('lib_com','lib_dec') for p in sorted((SRC/d).glob('*.c')) if p not in (parse, quantize)]
    subprocess.run(['cc', '-O0','-std=gnu99','-fno-strict-aliasing', *includes,*sources,*hooks,'-lm','-o',observe],
                   check=True)
    return observe


def public_words(stream):
    raw = np.fromfile(stream,'<u2').reshape(-1,266)
    np.testing.assert_array_equal(raw[:,0], np.full(len(raw), 0x6b21))
    np.testing.assert_array_equal(raw[:,1], np.full(len(raw), 264))
    mask = np.broadcast_to(np.arange(33) % 3 != 1, (len(raw), 33))
    out = np.zeros(mask.shape,np.uint8)
    out[:, mask[0]] = np.packbits(raw[:,2:][:,np.repeat(mask[0],8)] == 0x81, axis=1)
    return out, mask


def rmse(x):
    return float(np.sqrt(np.mean(x*x)))


def describe(layout, residual, endpoint):
    safe = layout == 1
    width = endpoint[safe,2]-endpoint[safe,0]
    spread = residual[layout >= 0, 2]-residual[layout >= 0, 0]
    def frequencies(x):
        return dict(median_low_eight_hz=float(np.median(x[:,:8])),median_high_eight_hz=float(np.median(x[:,8:])),
                    widths_by_coordinate_median_hz=np.median(x,axis=0).tolist())
    return dict(eligible_frames=int((layout >= 0).sum()), safety_net_frames=int(safe.sum()),
                residual_widths=frequencies(spread), safety_net_endpoint_widths=frequencies(width))


def check_fold(fold, ordinal, books, decoder, tmp):
    folder = ROOT/'work/dec01-iq/issue4-acelp/run1'/fold['target']
    stream = folder/'speech.192'
    if digest(stream) != fold['stream_sha256']:
        raise ValueError('stream hash differs from A1')
    words, mask = public_words(stream)
    lay, res, endpoint = observations(words, mask, books)
    active = lay >= 0
    mode = words[:,0]
    report = subprocess.run([decoder,'-q','32',stream,tmp/'traced.pcm'],check=True,capture_output=True,text=True)
    if digest(tmp/'traced.pcm') != fold['pcm_sha256']:
        raise ValueError('instrumented decoder changed stock PCM')
    truth = {tag: np.full((len(mode),16),np.nan) for tag in ('RSID','ENDP')}
    for line in report.stderr.splitlines():
        if line[:5] in ('RSID ', 'ENDP '):
            tag, slot, *values = line.split()
            pos = int(slot)
            if active[pos]:
                if np.isfinite(truth[tag][pos,0]):
                    raise ValueError('duplicate stock observation')
                truth[tag][pos] = np.array(values, float)
    for tag, bounds, rows in [('RSID',res,active),('ENDP',endpoint,lay==1)]:
        measured = truth[tag][rows]
        if not np.all((measured >= bounds[rows,0]-.005) & (measured <= bounds[rows,2]+.005)):
            raise ValueError(f'{tag} escaped interval on {fold["target"]}')
    shuffled = res[:,1].copy()
    for m in np.unique(mode[active]):
        idx = np.flatnonzero(mode == m)
        shuffled[idx] = shuffled[np.random.default_rng([20261202,818,ordinal,int(m)]).permutation(idx)]
    # Unweighted public average over each regular stage and each lattice half of that layout.
    baseline = np.zeros_like(shuffled)
    for i, table in enumerate(books):
        base = sum(b.mean(axis=0,dtype=float) for b in table.regular)
        base += np.r_[table.first.mean(axis=0, dtype=float), table.second.mean(axis=0,dtype=float)]
        baseline[lay==i] = base
    scores = {k: rmse(v[active]-truth['RSID'][active])
              for k,v in [('layout_average',baseline),('centroid',res[:,1]),('within_mode_shuffle',shuffled)]}
    return dict(source=fold['target'],stream_sha256=fold['stream_sha256'],matching_stock_pcm=fold['pcm_sha256'],
                **describe(lay,res,endpoint),checked_residual_coordinates=16*int(active.sum()),
                checked_absolute_coordinates=16*int((lay==1).sum()),residual_rmse_hz=scores,
                safety_net_centroid_rmse_hz=rmse(endpoint[lay==1,1]-truth['ENDP'][lay==1]))


def run(output, receiver):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        books = tables(tmp)
        decoder = stock(tmp)
        folds = json.loads((HERE.parent/'speech-endpoint-control/receipt.json').read_bytes())['folds']
        results = [check_fold(f,i,books,decoder,tmp) for i,f in enumerate(folds)]
        radio = {}
        for freq in ('3205','6140'):
            src = receiver/(freq+'-diversity')/'diversity/transport/direct-slots.npz'
            with np.load(src,allow_pickle=False) as data:
                words = data['direct_octets'].reshape(-1,33)
                mask = data['direct_octet_mask'].reshape(-1,33)
            radio[freq] = dict(projection_sha256=digest(src),**describe(*observations(words,mask,books)))
        files = [HERE/f for f in ('protocol.md','estimate.py','tables.c','check.py')]
        files += [HERE.parent/'endpoint-acoustics/physical.py', SRC/'lib_dec/lsf_dec.c']
        files += [SRC/'lib_com'/f for f in ('mslvq_com.c','rom_com.c','lsf_tools.c')]
        total = sum(r['checked_residual_coordinates'] for r in results)
        pooled = {k:float(np.sqrt(sum(r['checked_residual_coordinates']*r['residual_rmse_hz'][k]**2
                                     for r in results)/total)) for k in results[0]['residual_rmse_hz']}
        record = dict(development=results,radio=radio,pooled_residual_rmse_hz=pooled,
                      public_codebook_sizes=[dict(first=len(t.first),second=len(t.second)) for t in books],
                      hashes={str(p.relative_to(ROOT)):digest(p) for p in files})
        with output.open('x') as f:
            json.dump(record,f,indent=2,allow_nan=False)
            f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--receiver', type=Path, default=ROOT/'work/dec02-pitch')
    a = p.parse_args()
    run(a.output,a.receiver)
