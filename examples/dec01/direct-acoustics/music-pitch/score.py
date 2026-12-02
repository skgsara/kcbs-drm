"""Score pre-frozen pitch-class forecasts against synthetic labels and offline stock comparators."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io.wavfile import write as write_wav

from corpus import BASE, HERE, NAMES, WORK, digest, raw, write_json
from forecast import DONORS, PROTOCOL, note_targets, verified

spec=importlib.util.spec_from_file_location('music_chroma',HERE.parent/'music-chroma/score.py')
chroma=importlib.util.module_from_spec(spec)
spec.loader.exec_module(chroma)
CHROMA='6fbb9cf8d006171adc3b9cb33164482ae7fb8dfdef1e919bebf0b21a812db873'
ARMS=('learned','physical')


def top_members(prob,k):
    cutoff=np.sort(prob,axis=1)[:,-k,None]
    above=prob>cutoff
    ties=prob==cutoff
    return above+ties*(k-above.sum(axis=1,keepdims=True))/ties.sum(axis=1,keepdims=True)


def synthetic(events,arms):
    targets=note_targets(events)
    result={}
    for label,frames in arms.items():
        pc=frames.reshape(-1,30,12)[:,6:24].mean(axis=1)
        singles=events[:,1]==0
        top=top_members(pc[singles],1)
        hits=(top*targets[singles]).sum(axis=1)
        overlap=(top_members(pc[~singles],3)*targets[~singles]).sum(axis=1)
        result[label]=dict(single_events=len(hits),chord_events=len(overlap),single_top1=float(hits.mean()),
                           chord_top3_recall=float(overlap.mean()),chance_single=1/12,chance_chord=1/4)
    return result


def time_grid(frames,count):
    centers=np.arange(len(frames))*640+320
    scores=np.empty((count,12))
    for i in range(count):
        start=i*chroma.HOP
        lo,hi=np.searchsorted(centers,[start,start+len(chroma.WINDOW)])
        weights=chroma.WINDOW[centers[lo:hi]-start]
        scores[i]=np.average(frames[lo:hi],axis=0,weights=weights)
    return scores


def acoustic(target, frames):
    p=target['pitch']
    t=time_grid(frames,len(p))
    active=target['present']&(target['rms']>=target['rms'].max()*10**(-50/20))
    lag=chroma.LAG
    mask=active[lag:]&active[:-lag]
    change=p[lag:]-p[:-lag]
    estimate=t[lag:]-t[:-lag]
    predicted=top_members(t,1)
    target_notes=chroma.onehot(target)
    timing=chroma.null(chroma.correlations(change,estimate,mask))
    dominant=chroma.null(chroma.agreement(target_notes,predicted,active))
    x=change[mask]-change[mask].mean(axis=0)
    y=estimate[mask]-estimate[mask].mean(axis=0)
    norm=np.linalg.norm(x)*np.linalg.norm(y)
    timed_transposed=[];dominant_transposed=[]
    for offset in range(1,12):
        timed_transposed.append(float((x*np.roll(y,offset,axis=1)).sum()/norm) if norm else 0.)
        dominant_transposed.append(float((target_notes[active]*np.roll(predicted[active],offset,axis=1)).sum()/active.sum()))
    timing.update(wrong_transposed=timed_transposed,best_transposed=max(timed_transposed))
    dominant.update(wrong_transposed=dominant_transposed,best_transposed=max(dominant_transposed))
    passes=timing['aligned']>=.15 and timing['aligned']>max(timing['shift_q95'],timing['best_transposed'])
    passes=passes and dominant['aligned']>max(1/12,dominant['shift_q95'])
    return dict(active=int(active.sum()),active_changes=int(mask.sum()),chroma_change=timing,dominant_class_agreement=dominant,
                passes=bool(passes))


def open_forecasts(folder):
    seal=json.loads((folder/'seal.json').read_bytes())
    if (seal['protocol_sha256']!=PROTOCOL or seal['forecast_code_sha256']!=digest(HERE/'forecast.py') or
        seal['corpus_sha256']!=digest(WORK/'corpus/manifest.json') or seal['train_timbres']!=list(NAMES[:6]) or
        seal['public_source_manifest_sha256']!=DONORS or seal['train_rows']!=6*288*9):
        raise ValueError('Invalid forecast seal')
    donor_dir=BASE/'music-donor-spectrum/donors'
    donors=json.loads(verified(donor_dir/'manifest.json',DONORS).read_bytes())['sources']
    if set(seal['sources'])!=set(donors)|set(NAMES[6:])|{'3205','6140'}:
        raise ValueError('Missing comparison forecasts')
    forecasts={}
    for name,row in seal['sources'].items():
        with np.load(verified(folder/row['file'],row['sha256']),allow_pickle=False) as z:
            forecasts[name]={a:z[a] for a in ARMS}
            if not np.all(np.diff(z['coords'])==1) or z['support'].shape!=(row['frames'],3):
                raise ValueError('Incorrect forecast clock or physical support')
        for pred in forecasts[name].values():
            if pred.shape!=(row['frames'],12) or np.any(pred<0) or not np.isfinite(pred).all() or not np.allclose(pred.sum(axis=1),1):
                raise ValueError('Invalid probability forecasts')
    for a in ARMS:
        np.testing.assert_array_equal(forecasts['3205'][a],forecasts['6140'][a])
    return seal,forecasts,donors,donor_dir


def run(folder):
    verified(HERE/'protocol.md',PROTOCOL)
    verified(Path(chroma.__file__),CHROMA)
    seal,forecasts,donors,donor_dir=open_forecasts(folder)
    synth={}
    for name in NAMES[6:]:
        row=seal['sources'][name]
        with np.load(verified(WORK/'corpus'/(name+'.npz'),row['source_sha256'])) as z:
            synth[name]=synthetic(z['events'],forecasts[name])
    accuracy=np.array([r['learned']['single_top1'] for r in synth.values()])
    chord=np.array([r['learned']['chord_top3_recall'] for r in synth.values()])
    synth_pass=bool(np.median(accuracy)>=.65 and (accuracy>=.50).sum()>=2 and np.median(chord)>=.62)
    natural={}
    for name,r in donors.items():
        if r['sha256']!=seal['sources'][name]['source_sha256']:
            raise ValueError('Known-source input mismatch')
        with np.load(verified(donor_dir/r['file'],r['sha256'])) as z:
            pcm=z['stock']
        if raw(pcm)!=r['stock_pcm_sha256'] or pcm.shape!=(r['frames'],640) or pcm.dtype!=np.int16:
            raise ValueError('Stock target changed')
        ref=chroma.chroma(pcm.ravel())
        natural[name]={a:acoustic(ref,frames) for a,frames in forecasts[name].items()}
    passed=[n for n,r in natural.items() if r['learned']['passes']]
    radio=dict(authorized_for_comparison=bool(synth_pass and len(passed)>=4), independent_forecasts_equal=True,
               coordinates_half_open=[2631293400,2631294000],reference_opened=False)
    if radio['authorized_for_comparison']:
        sys.path.insert(0,str(HERE.parent/'on-air-music-quality'))
        import evaluate as history
        ids,_,stock,_,_,meta=history.reference()
        ix=np.flatnonzero((ids>=2631293400)&(ids<2631294000))
        np.testing.assert_array_equal(ids[ix],np.arange(2631293400,2631294000))
        ref=chroma.chroma(stock.reshape(-1,640)[ix].ravel())
        radio.update(reference_opened=True,reference=meta,arms={a:acoustic(ref,frames) for a,frames in forecasts['3205'].items()})
        if radio['arms']['learned']['passes']:
            # Illustrate only the predicted classes at a conventional common octave.
            pc=forecasts['3205']['learned']; freqs=440*2**((np.arange(60,72)-69)/12)
            t=np.arange(len(pc)*640)[:,None]/32000
            w=np.stack([np.interp(np.arange(len(t)),np.arange(len(pc))*640+320,pc[:,k]) for k in range(12)],axis=1)
            illustration=np.rint(6000*(w*np.sin(2*np.pi*t*freqs)).sum(axis=1)).astype('<i2')
            path=WORK/'nov27-synthesized-pitch-classes.wav';write_wav(path,32000,illustration)
            radio['synthesized_class_illustration_sha256']=digest(path)
    return dict(protocol_sha256=PROTOCOL,forecast_seal_sha256=digest(folder/'seal.json'),scoring_code_sha256=digest(Path(__file__)),
                measurement_sha256=CHROMA,synthetic=synth,synthetic_gate=synth_pass,synthetic_median_single=float(np.median(accuracy)),
                synthetic_median_chord=float(np.median(chord)),natural=natural,natural_passing_sources=passed,
                natural_gate=len(passed)>=4,radio=radio)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forecasts',type=Path,default=WORK/'forecasts')
    parser.add_argument('--out',type=Path,default=HERE/'results.json')
    args=parser.parse_args()
    write_json(args.out,run(args.forecasts))
