"""Compare contextual and local envelope estimates directly to known authored spectra."""
import numpy as np
from scipy.io import wavfile

from features import OUT, ctc
from predict import MODEL, cepstra, delta, design, infer, load_features, mel


def evaluate():
    render=ctc.read(OUT/'forecasts.json')
    state=ctc.read(OUT/'features.json')['sources']
    with np.load(ctc.checked(MODEL,render['model_sha256']),allow_pickle=False) as z:
        model={k:z[k] for k in z.files}
    cohorts={}
    groups={'level':[0,1], 'coarse_shape':[1,12], 'finer_shape':[12,24]}
    for cohort,folder in ctc.FOLDERS.items():
        seal=ctc.read(folder/'frozen.json')
        waves={}
        for arm in ('waveform','stock'):
            entry=seal['files'][arm]
            rate,samples=wavfile.read(ctc.checked(folder/entry['path'],entry['sha256']))
            if rate!=32000 or samples.dtype!=np.int16:
                raise ValueError('unexpected sealed source clock')
            waves[arm]=mel(samples)
        local,h=design(waves['waveform'],load_features(cohort,state[cohort]))
        estimate={'untreated':waves['waveform']}
        for arm,x in [('local',local),('contextual',np.column_stack((local,h))),
                      ('shifted',np.column_stack((local,np.roll(h,round(2*24000/256),axis=0))))]:
            key='contextual' if arm=='shifted' else arm
            estimate[arm]=waves['waveform']+model[key+'_strength']*delta(infer(x,model,key))
        delta_true=cepstra(waves['stock'])-cepstra(waves['waveform'])
        times=np.arange(len(local))*256/24000
        rows={key:[] for key in groups}
        for r in seal['utterances']:
            chosen=(times>=r['start_sample']/32000+.10)&(times<r['end_sample']/32000-.10)
            for group,(a,b) in groups.items():
                target=delta_true[chosen,a:b]
                known=target-target.mean(axis=0)
                entry={}
                for arm,y in estimate.items():
                    change=cepstra(y[chosen])[:,a:b]-local[chosen,a:b]
                    centered=change-change.mean(axis=0)
                    denominator=np.sqrt(np.sum(centered**2)*np.sum(known**2))
                    entry[arm]=dict(rmse=float(np.sqrt(np.mean((change-target)**2))),
                                    temporal_correlation=float(np.sum(centered*known)/denominator) if denominator>1e-8 else None)
                rows[group].append(entry)
        summary={}
        for group,rs in rows.items():
            summary[group]={}
            for arm in estimate:
                correlations=[r[arm]['temporal_correlation'] for r in rs if r[arm]['temporal_correlation'] is not None]
                summary[group][arm]=dict(median_rmse=float(np.median([r[arm]['rmse'] for r in rs])),
                    median_temporal_correlation=float(np.median(correlations)) if correlations else None,
                    lower_rmse_than_untreated=sum(r[arm]['rmse']<r['untreated']['rmse'] for r in rs))
        cohorts[cohort]=summary
    return dict(forecast_sha256=ctc.digest(OUT/'forecasts.json'),criteria='all authored utterance interiors excluding 100 ms per boundary',cohorts=cohorts)


if __name__=='__main__':
    ctc.save(OUT/'cepstral.json',evaluate())
