"""Choose envelope strength on eight additional Korean interview speakers before held tests."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from envelope import AC,FIELD,HERE,OUT,PIN,ROOT,apply,bands_from_pcm,checked,phone_archive,phone_kind,predict,read,save,sha,source_fields
from kcbs_harmonic_speech import synthesize
from voiced import frequencies_from_words
from voiced_score import estoi

STRENGTHS=(.25,.5,.75)


def errors(pcm,stock,idx,label):
    table=np.abs(bands_from_pcm(pcm,idx)-bands_from_pcm(stock,idx))
    out={}
    for name,mask in [('all',np.ones(len(idx),bool)),('fricative',label==1),('affricate',label==2)]:
        out[name]=dict(words=int(mask.sum()),median_db=float(np.median(table[mask])) if mask.any() else None,
                       mae_db=np.mean(table[mask],axis=0).tolist() if mask.any() else [])
    return out


def main():
    checked(HERE/'protocol.md',PIN)
    training=read(HERE/'training.json')
    sources=read(AC/'contextual-speech/waveform-objective/headroom/forecasts.json')['sources']
    held=read(AC/'waveform-speech-objective/level-calibration/fresh-eight.json')
    decoder=checked(ROOT/'work/evs_gcc_independent/EVS_dec',held['decoder_sha256'])
    dev={}
    with TemporaryDirectory(dir=OUT) as scratch, phone_archive() as labels, np.load(checked(OUT/'model.npz',training['model'])) as model:
        scratch=Path(scratch)
        for item in held['sources']:
            name=item['source']
            prev=sources[name]['candidate']
            orig=checked(ROOT/prev['path'],prev['sha256'])
            folder=FIELD/'speaker-diversity/holdouts'/name
            meta=read(folder/'manifest.json')
            projection=checked(folder/'projected.npz',meta['files']['projected.npz'])
            first,hz=frequencies_from_words(projection)
            path=scratch/(name+'-base.wav')
            synthesize(orig,path,hz,first,scratch/(name+'.raw'))
            fs,baseline=wavfile.read(path)
            assert fs==32000
            stream=checked(folder/'speech.192',item['reference_stream_sha256'])
            truth=scratch/(name+'.pcm')
            subprocess.run([decoder,'-q','32',stream,truth],capture_output=True,check=True)
            stock=np.fromfile(checked(truth,item['reference_pcm_s16le_sha256']),'<i2')
            with np.load(projection) as z:
                rows,x=source_fields(z['words'],z['observed'],z['coords'])
            audible=baseline.reshape(-1,640)[rows].any(axis=1)
            rows,x=rows[audible],x[audible]
            ref=predict(x,model)
            tags=phone_kind(labels,meta['recording'],rows)
            v=dict(baseline=dict(estoi=estoi(stock,baseline),error=errors(baseline,stock,rows,tags),sha256=sha(path)))
            for strength in STRENGTHS:
                pcm,levels=apply(baseline,rows,ref,strength)
                v[str(strength)]=dict(estoi=estoi(stock,pcm),error=errors(pcm,stock,rows,tags),**levels)
            dev[name]=v
            print(name,len(rows),flush=True)
    configs=[]
    for strength in STRENGTHS:
        delta=[v[str(strength)]['estoi']-v['baseline']['estoi'] for v in dev.values()]
        spectral=[v[str(strength)]['error']['all']['median_db']-v['baseline']['error']['all']['median_db'] for v in dev.values()]
        configs.append(dict(strength=strength,median_estoi_gain=float(np.median(delta)),
            estoi_improved=int((np.array(delta)>0).sum()),median_error_gain_db=float(-np.median(spectral)),
            spectral_improved=int((np.array(spectral)<0).sum())))
    good=[r for r in configs if r['median_estoi_gain']>=0 and r['spectral_improved']>=5]
    selected=max(good,key=lambda r:r['median_estoi_gain'])['strength'] if good else .25
    save(HERE/'selection.json',dict(protocol=PIN,training=sha(HERE/'training.json'),development=dev,
          summary=configs,selection_passed=bool(good),strength=selected,code=sha(Path(__file__))))
    print(selected,configs,flush=True)


if __name__=='__main__':
    main()
