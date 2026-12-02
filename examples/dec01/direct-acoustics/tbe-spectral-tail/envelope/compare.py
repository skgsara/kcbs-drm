"""Compare frozen physical intervals with a separate stock decoder's ten LSFs."""
import argparse
import csv
from pathlib import Path

import numpy as np

from measure import HERE, OUT, PATHS, WORK, centered_response, digest, projection, save
import json

SEALED = 'f5eb928382b9c4739796d3cb491eb5db40f02e0ec812fd0c09db171b664ad01d'


def errors(truth, prediction):
    values = []
    for i in range(0,len(truth),128):
        a=centered_response(truth[i:i+128])
        b=centered_response(prediction[i:i+128])
        values.extend(np.sqrt(np.mean((a-b)**2,axis=1)))
    return dict(filter_shape_mean_db=float(np.mean(values)),
                filter_shape_median_db=float(np.median(values)),
                median_lsf_abs_error_hz=np.median(np.abs(truth-prediction)*16000,axis=0).tolist())


def compare(name, out, trace, rows, actual_pcm, expected_pcm):
    source = json.loads((out/'bounds.json').read_bytes())['sources'][name]
    file=out/f'{name}.npz'
    if digest(file)!=source['file_sha256'] or digest(PATHS[name])!=source['input_sha256']:
        raise ValueError(f'Different frozen prediction or IQ projection: {name}')
    if actual_pcm!=expected_pcm:
        raise ValueError(f'Instrumented stock playback differs: {name}')
    with np.load(file,allow_pickle=False) as z:
        ordinal=z['ordinal']; mode=z['mode']; lo=z['lower']; hi=z['upper']
    with np.load(PATHS[name],allow_pickle=False) as z:
        _, coords, keys = projection(z['direct_octets'],z['direct_octet_mask'])
    np.testing.assert_array_equal(ordinal,coords)
    taken=np.array([int(i) in rows for i in ordinal])
    ordinal,mode,lo,hi,keys=(v[taken] for v in (ordinal,mode,lo,hi,keys))
    if not len(ordinal):
        raise ValueError(f'Empty stock overlap: {name}')
    observed=[rows[int(i)] for i in ordinal]
    q=np.array([r['lsf_indices'] for r in observed]); mirror=np.array([r['mirror'] for r in observed])
    grid=np.array([r['grid'] for r in observed]);shape=np.array([r['shape_start'] for r in observed])
    if np.any(shape!=233):
        raise ValueError(f'Stock bit positions differ: {name}')
    np.testing.assert_array_equal(keys,np.column_stack((q[:,0],q[:,1]>>3,q[:,3]&1,q[:,4],mirror,grid)))
    true=np.array([r['lsf'] for r in observed],dtype=np.float32)
    if true.shape!=lo.shape or not np.isfinite(true).all():
        raise ValueError('Missing stock LSFs')
    outside=(true<lo)|(true>hi)
    exact=(hi==lo)
    if outside.any() or not np.array_equal(true[exact].view(np.uint32),lo[exact].view(np.uint32)):
        raise ValueError(f'{name} stock endpoint outside interval or singleton differs')
    selected=keys[:,1].astype(bool)
    np.testing.assert_array_equal(exact[:,-1],selected)
    mid=(lo.astype(float)+hi)/2
    wrong=np.arange(len(mid))
    for m in np.unique(mode):
        ix=np.flatnonzero(mode==m)
        wrong[ix]=np.roll(ix,1)
    return dict(trace_sha256=digest(trace),instrumented_and_original_pcm_sha256=actual_pcm,
                eligible_with_received_inputs=source['complete'],stock_vectors_compared=len(ordinal),
                absent_stock_quantizer_rows=int((~taken).sum()),ten_component_observations=10*len(true),
                outside_per_lsf=outside.sum(axis=0).tolist(),exact_per_lsf=exact.sum(axis=0).tolist(),
                bitwise_equal_singletons=int(exact.sum()),all_visible_controls_match_stock=True,
                median_width_internal_hz=np.median(16000*(hi-lo),axis=0).tolist(),
                midpoint=errors(true,mid),within_mode_rotate_one=errors(true,mid[wrong]),
                within_mode_singletons_unmoved=int((wrong==np.arange(len(wrong))).sum()))


def read_trace(path):
    records={}
    with path.open() as f:
        for row in csv.DictReader(f,delimiter='\t'):
            if int(row['tc'])!=-1:
                continue
            ordinal=int(row['row'])
            if ordinal in records or int(row['end'])-int(row['begin'])!=31:
                raise ValueError('Duplicate or malformed non-transition TBE trace')
            records[ordinal]=dict(shape_start=int(row['begin']),
                                  lsf_indices=[int(row[f'q{i}']) for i in range(5)],
                                  grid=int(row['grid']),mirror=int(row['mirror']),
                                  lsf=[float.fromhex(row[f'Q_lsf{i}']) for i in range(10)])
    return records


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--frozen',type=Path,default=OUT)
    p.add_argument('--traces',type=Path,default=WORK/'transition-tbe')
    p.add_argument('--result',type=Path,default=HERE/'result.json')
    a=p.parse_args()
    if digest(a.frozen/'bounds.json')!=SEALED:
        raise ValueError('Direct predictions differ from precomparison seal')
    result={}
    logger=HERE.parents[1]/'transition-tbe'
    pcms={'kss':WORK/'kss-readback-labelled/stock.pcm',
          'fleurs':WORK/'korean-readback/bandwidth-control/stock.pcm'}
    original=['85ecc3f512997a0b0ea1703482fc5ea4f7866eb419c5933f5b3050e567bb3038',
              'c336631b9dca8e5ff88fd595598fa4c9dac05af8a565081b748581cf4c66972a']
    inputs={'kss':pcms['kss'].parent/'speech.192','fleurs':pcms['fleurs'].parent/'forced/speech.192'}
    source_pins={'kss':'cae7937b2fc07b1fd5169afd054365e6c7820bf8f64b1a828877fd72a475cedf',
                 'fleurs':'19bcb386dbdec7903524bfb3062927fb6f13ac5f0f9cf8b5ef922c49e2c7c207'}
    for (name,reference),pin in zip(pcms.items(),original,strict=True):
        if digest(reference)!=pin:
            raise ValueError('Independent original stock PCM checksum changed')
        trace=a.traces/f'{name}.tsv'
        if digest(inputs[name])!=source_pins[name] or (a.traces/f'{name}.pcm').read_bytes()!=reference.read_bytes():
            raise ValueError('Original source or signed output bytes differ')
        result[name]=compare(name,a.frozen,trace,read_trace(trace),digest(a.traces/f'{name}.pcm'),pin)
        result[name]['authored_stream_sha256']=source_pins[name]
    public=json.loads((a.frozen/'exhaustive.json').read_bytes())
    if public['acoustic_shapes']!=2097152 or not public['tenth_lsf_exact_iff_q1_high_bit']:
        raise ValueError('Missing full exhaustive stock-equivalence receipt')
    save(a.result,dict(forecast_sha256=SEALED,codebook=public,
                       observer={f:digest(logger/f) for f in ('observe.c','observe.py')},
                       reference_decoder_sha256=digest(a.traces/'build/observer'),
                       projections=json.loads((a.frozen/'bounds.json').read_bytes())['sources'],
                       reference_comparisons=result,diagnostic='RMS normalized log-magnitude filter distance in dB, midpoints versus same-mode circular preceding-word reassignment',
                       forecast_program_sha256=digest(HERE/'measure.py'),scorer_sha256=digest(Path(__file__))))


if __name__=='__main__':
    main()
