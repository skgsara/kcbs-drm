"""Apply the frozen acoustic renderer directly to two authored Seoul IQ receptions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

import evaluate as experiment


def native_words(path, frame_count):
    with np.load(path, allow_pickle=False) as archive:
        native = archive['ticks']
        wanted = np.arange(3*1_500_000, 3*1_500_000+frame_count//20)
        index = np.searchsorted(native, wanted)
        np.testing.assert_array_equal(native[index], wanted)
        words = archive['direct_octets'][index].reshape(-1,33)
        np.testing.assert_array_equal(archive['direct_octet_mask'][index].reshape(-1,33), experiment.mask(words))
    return words


def predict(name, words, frames, base, correction):
    clip = experiment.collect('seoul',name,name,words,None,base)
    assert len(clip.rows) == len(words) == len(frames)
    clip.rows = frames
    runs = np.split(np.arange(len(frames)), np.flatnonzero(np.diff(frames) != 1)+1)
    # The first/last output of each continuous run uses the nearest available
    # frame for off-edge context. Interior feature rows are already identical.
    model,keep,lo,hi = base
    for run in runs:
        x = words[run]
        ids = np.unique([0, len(run)-1])
        matrix = experiment.prior.acoustic_features(x,experiment.mask(x))[ids][:,keep]
        clip.base[run[ids]] = np.clip(model.predict(matrix),lo,hi)
    perm,_ = experiment.shuffle(clip)
    ids = np.arange(len(frames))
    ordered = experiment.band_prediction(clip,ids,correction,(lo,hi))
    shuffled = experiment.band_prediction(clip,perm,correction,(lo,hi))
    predictions = []
    for run in runs:
        if len(run)<10:
            continue
        start = frames[run[0]]
        seed=int.from_bytes(sha256(f'{name}:{start}'.encode()).digest()[:4],'big')
        baseline = experiment.synthesize(clip.base[run],None,None,seed,experiment.prior)
        arms = {'baseline':baseline}
        for arm, bands, source in [('ordered',ordered,run),('shuffled',shuffled,perm[run])]:
            carrier = experiment.voiced_carrier(clip.lags[source],clip.gains[source],clip.corrections[source],
                                                clip.positions[source],clip.signs[source],seed)
            arms[arm] = experiment.synthesize(bands[run],carrier,clip.edges[source],seed,experiment.prior)
        predictions.append((int(start),len(run),arms))
    return predictions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--rf',type=Path,default=experiment.ROOT/'work/dec02-spectrum/gsc-waveform/rf/run')
    command=p.parse_args()
    base=experiment.baseline()
    ledger=command.rf/'source-slots.npz'
    with np.load(ledger,allow_pickle=False) as data:
        take=~data['is_padding']; speakers=data['speaker'][take]; frames=data['frame'][take]
    projections=[command.rf/f'variant-{i}/receiver/direct-slots.npz' for i in (1,2)]
    words=[native_words(path,len(take))[take] for path in projections]
    fingerprint={key:sha256() for key in ('baseline','ordered','shuffled')}
    measurements={key:[] for key in fingerprint}
    runs=0
    with tempfile.TemporaryDirectory() as tmpname:
        tmp=Path(tmpname)
        donors=[]
        for source in experiment.captures(tmp,{'ravdess','fleurs'}):
            record=experiment.collect(*source,base)
            if record is not None: donors.append(record)
        correction=experiment.train(donors,'seoul')
        cohort=json.loads((experiment.AC/'seoul-spectrum/receipt.json').read_text())['speakers']
        for i,entry in enumerate(cohort):
            name=entry['speaker']
            ids=np.flatnonzero(speakers==i)
            if not len(ids): continue
            original=frames[ids]
            a,b=[predict(name,stream[ids],original,base,correction) for stream in words]
            assert len(a)==len(b)
            if not a: continue
            # Stock and its source stream are first opened after both predictions.
            path=experiment.BASE/'seoul-speech/prepared'/name/'speech.192'
            assert experiment.digest(path)==entry['stream_sha256']
            pcm=tmp/'reference.pcm'
            subprocess.run([experiment.ROOT/'work/evs_gcc_independent/EVS_dec','-q','32',path,pcm],check=True,capture_output=True)
            assert experiment.digest(pcm)==entry['decoded_pcm_sha256']
            samples=np.fromfile(pcm,'<i2')
            for (start,n,first),(check_start,m,second) in zip(a,b,strict=True):
                assert (start,n)==(check_start,m)
                ref=samples[start*640:(start+n)*640]
                runs+=1
                for arm in first:
                    np.testing.assert_array_equal(first[arm],second[arm])
                    fingerprint[arm].update(first[arm].astype('<f8').tobytes())
                    measurements[arm].append(experiment.differences(ref,first[arm]))
    results={}
    for arm,values in measurements.items():
        lsd,ref,pred=[np.concatenate(v) for v in zip(*values)]
        results[arm]=dict(interior_frames=len(lsd),mean_lsd_db=float(lsd.mean()),
                          rms_dbfs_r=float(np.corrcoef(ref,pred)[0,1]),
                          bit_identical_both_rx_float64_sha256=fingerprint[arm].hexdigest())
    files=[Path(__file__).resolve(),experiment.HERE/'rf-waveform-protocol.md',experiment.HERE/'evaluate.py',
           experiment.HERE/'render.py',experiment.HERE/'protocol.md']
    report=dict(source_contiguous_runs=runs,distinct_source_frames=len(frames),
                receiver_projection_sha256=[experiment.digest(path) for path in projections],
                ledger_sha256=experiment.digest(ledger),arms=results,
                sha256={p.name:experiment.digest(p) for p in files})
    command.output.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
