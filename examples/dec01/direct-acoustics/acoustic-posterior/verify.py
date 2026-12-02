"""Verify fitting-side isolation, matched updates, independent fits and raw-IQ replay."""
import argparse
from pathlib import Path

import numpy as np

import network as net
from network import h

BOUNDARY='3179d4cdb98bacae5e8a9509b585098468558c17e9b9a9c5c1ff728088fc7370'


def run():
    h.check(net.HERE/'protocol.md',net.PROTOCOL)
    model_pins={}
    fit_info={}
    for size in ('small','large'):
        base=net.WORK/('fit-'+size)
        repeat=net.WORK/('repeat-'+size)
        info=h.read(base/'fit.json')
        if info['boundary_protocol_sha256']!=BOUNDARY or info['center_word_exposure']!=307200 or set(info['donor_names'])!=set(net.NAMES):
            raise ValueError('Training isolation or matched exposure differs')
        h.check(repeat/'fit.json', h.digest(base/'fit.json'))
        h.check(repeat/'probe.npz',info['probe_sha256'])
        for k,pin in info['weights_sha256'].items():
            h.check(base/(k+'.npz'),pin);h.check(repeat/(k+'.npz'),pin)
            model_pins[k]=pin
        for name in net.NAMES:
            part='part-0' if size=='small' else 'part-1'
            leaf=net.WORK/'boundary'/name/size/'features.json'
            h.check(leaf,info['source_pins'][name+'/'+part]['features'])
            row=h.read(leaf)
            if row['boundary_protocol_sha256']!=BOUNDARY or row['fit_words']!=(3000 if size=='small' else 10500):
                raise ValueError('Incorrect physical fitting crop')
        fit_info[size]=dict(fit_sha256=h.digest(base/'fit.json'),probe_sha256=info['probe_sha256'],
                            usable_words=info['distinct_fitting_words'],updates=info['steps_per_model'],
                            drawn_receiver_centers=info['center_word_exposure'],actual_unique=info['unique_receiver_sampled_centers'])
    audit_path=net.WORK/'boundary-audit/receipt.json'
    boundary_audit=h.read(audit_path)
    samples=sum(row['source_samples'] for row in boundary_audit['results'].values())
    if (set(boundary_audit['results'])!={'s01/small','s03/small','s01/large','s03/large'}
            or samples!=17280000 or any(not r['same_signed_pcm'] or r['exact_feature_arrays']!=3 for r in boundary_audit['results'].values())):
        raise ValueError('Independent fit-side feature checks are incomplete')
    forecasts=h.read(net.WORK/'forecasts.json')
    locked=h.read(net.WORK/'isolated-replay/report.json')
    access=h.read(net.WORK/'isolated-replay/access.json')
    if (forecasts['weights_sha256']!=model_pins or locked['weights_sha256']!=model_pins
            or forecasts['native']['nov28']!=locked['native'] or forecasts['radio']!=locked['reception']
            or any(access[k] for k in ('reference_reads','other_recordings_opened_by_python','training_source_reads','teacher_reads'))):
        raise ValueError('Independent RF source or allowed inputs differ')
    expected=forecasts['sources']['nov28']
    for arm,rec in locked['files'].items():
        prior=expected[arm]
        h.check(h.ROOT/rec['path'],prior['sha256']);h.check(h.ROOT/prior['path'],rec['sha256'])
        for k in ['samples','clipped','rail_samples']:
            if rec[k]!=prior[k]:raise ValueError(f'Different samples for {arm}')
    a=net.WORK/'boundary/s01/small'
    raw=np.load(a/'x.npy',mmap_mode='r')[200:240].astype(float)
    with np.load(net.WORK/'fit-small/small.npz') as m:
        outputs=net.fit_correction(raw, m, m)
        x=np.clip((raw-m['xmean'])/m['xsd'],-5,5)
        direct=np.empty((len(raw),23))
        for t,v in enumerate(x):
            hidden=np.tanh(np.sum(v[:,None]*m['w1'],axis=0)+m['b1'])
            direct[t]=3*m['tsd'][1:]*np.tanh(np.sum(hidden[:,None]*m['w2'],axis=0)+m['b2'])
    difference=float(np.max(np.abs(direct-outputs[:,1:])))
    if difference>1.e-4 or np.any(outputs[:,0]):
        raise ValueError('Receiver matrix inference disagrees with explicit scalar sums')
    return dict(protocol_sha256=net.PROTOCOL,boundary_protocol_sha256=BOUNDARY,scorer_sha256=h.digest(Path(__file__)),
                fit_repeats=fit_info, boundary_audit_sha256=h.digest(audit_path), independent_isolated_samples=samples, weights=model_pins,fixture_receiver_max_error=difference,
                acoustic_gradient_directional_errors=net.gradient_check(),forecast_sha256=h.digest(net.WORK/'forecasts.json'),
                radio_report_sha256=h.digest(net.WORK/'isolated-replay/report.json'),
                access_check_sha256=h.digest(net.WORK/'isolated-replay/access.json'),
                radio_input_sha256=locked['reception']['iq_sha256'],radio_words=locked['native']['words'],
                all_signed_radio_wav_sha256={a:r['sha256'] for a,r in expected.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=net.HERE/'verification.json')
    args=p.parse_args()
    h.write(args.output,run())
