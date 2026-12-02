"""Audit saved oracle substitutions, energy accounting and rankings without waveform synthesis."""
import argparse
from hashlib import sha256
import json
from math import comb, isclose
from pathlib import Path
from statistics import median
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
DURATION, ACOUSTICS = HERE.parent, HERE.parents[1]
WORK = HERE.parents[4]/'work/dec02-spectrum/speech-donor-duration'
sys.path.append(str(ACOUSTICS/'speech-bound-features'))
from labels import load_mel

PROTOCOL = 'a1949453b5cb4bc7e85f0e8c1d910885587dd3473281e8dbae6a987715cb0947'
SOURCE_NAMES = ('librivox-ko-hyun-01','librivox-en-spc160-duringmusic','librivox-en-spc160-withaflower',
                'librivox-en-spc160-anticipation','s02','s11','s27','s36')
REGIONS = ('0_to_500_hz','500_to_1500_hz','1500_to_4000_hz','4000_to_16000_hz')
FRACTIONS = ('mask_00','mix_25','mix_50','mix_75','mask_15')
MASKS = tuple(f'mask_{i:02d}' for i in range(16))
CRITERIA = ('hyun','a1_median','hyun_and_a1_median','seoul_median','seoul_worst')


def read(path):
    return json.loads(path.read_bytes())


def require(condition, context):
    if not condition:
        raise ValueError(f'Frequency control verification failed: {context}')


def same(a, b, context):
    require(isclose(a,b,rel_tol=2e-12,abs_tol=1e-12),context)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def band_hash(a):
    return sha256(np.ascontiguousarray(a,dtype='<f4').tobytes()).hexdigest()


def mel_geometry():
    # Resolve the mel-center frequencies from the registered endpoints before
    # assigning regions. No rounded Hz labels or saved band ranges are used.
    mel_max = 2595*np.log10(1+16000/700)
    center = ((np.arange(32)+.5)*mel_max/32)/2595
    hz = 700*(10**center-1)
    return hz, np.searchsorted([500,1500,4000],hz,side='right')


def audit_source(info, previous, upper, target_hash, work, hz, region):
    name = info['source']
    path = work/'out'/(name+'.npz')
    require(file_hash(path)==previous['predictions_sha256']==info['prediction_file_sha256'],name+' prediction file')
    with np.load(path, allow_pickle=False) as z:
        predicted = z['candidate']
    truth = load_mel(name, previous['frames'], evaluation=True)
    require(band_hash(truth)==target_hash and predicted.shape==truth.shape,name+' target')
    np.testing.assert_allclose(info['band_centers_hz'],hz,atol=1e-10,rtol=0)
    lo = np.r_[0,np.flatnonzero(np.diff(region))+1,32]
    require(info['region_band_ranges']==np.column_stack((lo[:-1],lo[1:])).tolist(),name+' regions')
    expected = previous['arms']['candidate']
    arms = info['arms']
    require(set(arms) == set(MASKS) | set(FRACTIONS), name+' arm identifiers')
    first, last = arms[MASKS[0]], arms[MASKS[-1]]
    for a,b in (('pcm_s16le_sha256','pcm_s16le_sha256'),('calibrated_float_sha256','raw_float64_sha256'),
                ('unscaled_waveform_sha256','unscaled_waveform_sha256'),('bands_sha256','predicted_bands_sha256')):
        require(first[a]==expected[b],name+' candidate '+a)
    same(first['pcm16_estoi'],expected['pcm16_estoi'],name+' candidate eSTOI')
    require(info['gain']==previous['gain'] and info['carrier_sha256']==previous['carrier_sha256']
            and info['scored_stock_pcm_sha256']==previous['scored_stock_pcm_sha256'],name+' source conditions')
    true_wave, true_score = upper
    require(last['unscaled_waveform_sha256']==true_wave,name+' true waveform')
    same(last['unscaled_estoi'],true_score,name+' true eSTOI')
    residual = predicted.astype('float64')-truth
    full = np.sum(np.square(residual))
    group_errors = np.array([np.square(residual[:,region==r]).sum() for r in range(4)])
    for key,arm in arms.items():
        if key.startswith('mask_'):
            mask = int(key[5:]); flags = (mask & (1 << np.arange(4))) != 0
            bands = np.where(flags[region],truth,predicted)
            error = group_errors[~flags].sum()
        else:
            alpha = int(key[4:])/100
            bands = (truth + (1-alpha)*residual).astype(np.float32)
            error = np.square(bands.astype('float64')-truth).sum()
            require(abs(error/full - (1-alpha)**2)<1e-7,name+': uniform error theory '+key)
        require(band_hash(bands)==arm['bands_sha256'],name+' bands '+key)
        same(arm['log_squared_error_sum'],error,name+' squared error '+key)
        same(arm['log_mse'],error/truth.size,name+' MSE '+key)
        same(arm['corrected_error_fraction'],1-error/full,name+' fraction removed '+key)
        same(arm['remaining_error_fraction'],error/full,name+' fraction remaining '+key)
        require(arm['samples']==truth.shape[0]*640 and arm['duration_exact'],name+' length '+key)


def audit_summary(sources, summary, metric, region):
    scores = {arm: [sources[n]['arms'][arm][metric] for n in SOURCE_NAMES] for arm in (*MASKS,*FRACTIONS[1:-1])}
    pass_arms = {k:[] for k in CRITERIA}
    for arm,x in scores.items():
        a, s = x[:4], x[4:]
        values = dict(hyun=a[0],a1_median=median(a),hyun_and_a1_median=min(median(a),a[0]),
                      seoul_median=median(s),seoul_worst=min(s))
        same(summary['by_arm'][arm]['lowest_of_all'],min(x),metric+' lowest '+arm)
        require(summary['by_arm'][arm]['reaching_060']==sum(v>=.60 for v in x),metric+' count '+arm)
        for k,v in values.items():
            if k != 'hyun_and_a1_median':
                same(summary['by_arm'][arm][k],v,metric+' '+arm+' '+k)
            if v>=.60:
                pass_arms[k].append(arm)
    sizes = [int(np.count_nonzero((1 << region) & mask)) for mask in range(16)]
    for k,passed in pass_arms.items():
        masks = [m for m,arm in enumerate(MASKS) if arm in passed]
        least = min((sizes[m] for m in masks),default=None)
        first = next((i*.25 for i,arm in enumerate(FRACTIONS) if arm in passed),None)
        expected = dict(minimum_true_column_count=least,minimum_count_masks=[m for m in masks if sizes[m]==least],
                        all_qualifying_masks=masks,minimum_uniform_fraction=first)
        require(summary['thresholds'][k]==expected,metric+' threshold '+k)
    # Independent subset form of the four-player Shapley formula.
    effects = {r:[] for r in REGIONS}
    for n,name in enumerate(SOURCE_NAMES):
        for j,label in enumerate(REGIONS):
            bit=1 << j
            effect=sum((scores[MASKS[m|bit]][n]-scores[MASKS[m]][n])/(4*comb(3,m.bit_count()))
                       for m in range(16) if not m&bit)
            same(summary['shapley_by_source'][name][label],effect,metric+' Shapley '+name+' '+label)
            effects[label].append(effect)
    for label,x in effects.items():
        for cohort,part in (('a1',x[:4]),('seoul',x[4:])):
            same(summary['median_shapley_by_cohort'][cohort][label],median(part),metric+' Shapley median '+cohort)
    return summary['thresholds']


def run(path, work):
    result=read(path)
    require(file_hash(HERE/'protocol.md')==result['protocol_sha256']==PROTOCOL,'protocol')
    require(set(result['sources'])==set(SOURCE_NAMES),'source coverage')
    require(result['aggregate_code_sha256']==file_hash(HERE/'aggregate.py'),'aggregate code')
    duration = {r['source']:r for r in read(DURATION/'results.json')['sources']}
    hashes = read(DURATION/'envelopes.json')['sources']
    archive=ACOUSTICS/'intelligibility-training'
    upper={}
    for r in read(archive/'a1-waveform.json')['folds']:
        arm=r['arms']['reference_bands']['normalized']; upper[r['source']] = arm['waveform_sha256'],arm['estoi']
    for r in read(archive/'seoul-waveform.json')['folds']:
        arm=r['arms']['true_bands']; upper[r['speaker']] = arm['wave_sha256'],arm['estoi']
    hz,region=mel_geometry()
    for name in SOURCE_NAMES:
        row=result['sources'][name]
        require(row['source']==name and row['protocol_sha256']==PROTOCOL,name+' protocol')
        upper_file=archive/('a1-waveform.json' if name in SOURCE_NAMES[:4] else 'seoul-waveform.json')
        require(row['candidate_receipt_sha256']==file_hash(DURATION/'results.json')
                and row['reference_receipt_sha256']==file_hash(upper_file),name+' published endpoint receipts')
        serialized=(json.dumps(row,indent=2,allow_nan=False)+'\n').encode()
        require(result['source_receipts_sha256'][name]==sha256(serialized).hexdigest(),name+' embedded source receipt')
        audit_source(row,duration[name],upper[name],hashes[name]['target_sha256'],work,hz,region)
    checked={m:audit_summary(result['sources'],result['summary'][m],m,region) for m in ('pcm16_estoi','unscaled_estoi')}
    return dict(results_sha256=file_hash(path), checker_sha256=file_hash(Path(__file__)),
                source_count=8, band_matrices_verified=152, all_endpoints_matched=True,
                checked_thresholds=checked,shapley_formula='weighted coalitions of sizes zero to three')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result',type=Path)
    parser.add_argument('--work',type=Path,default=WORK)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    output=json.dumps(run(args.result,args.work),indent=2,allow_nan=False)+'\n'
    if args.output:
        with args.output.open('x') as f:
            f.write(output)
    else:
        print(output,end='')
