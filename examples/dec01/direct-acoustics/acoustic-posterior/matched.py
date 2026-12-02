"""Equal-dose controlled comparison of the four fully trained acoustic objectives."""
import argparse
import json
from pathlib import Path
import subprocess
import time
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf
from threadpoolctl import threadpool_limits

from importlib.util import module_from_spec, spec_from_file_location
import network as net
from network import h

ARMS=('small','acoustic','candidate','shifted')


PROTOCOL='b334608b2af8da857054b850254abbf26d3372a42914b96405986a0bc740f2cb'
OUT=net.WORK/'matched'


def forecast():
    entry = spec_from_file_location('acoustic_posterior_receiver', Path(__file__).with_name('receiver.py'))
    runtime = module_from_spec(entry)
    entry.loader.exec_module(runtime)
    radio = runtime.radio
    models,pins=runtime.weights()
    if float(models['candidate']['dose'])!=.5:
        raise ValueError('Candidate donor-selected strength differs')
    enrollment=h.read(h.check(h.FIELD/'spectrum-trajectory/sealed.json',h.BASE))['sources']
    sets={}
    for name in [n for n in enrollment if n!='nov28']+['nov28']:
        prior=enrollment[name]
        if name=='kss':path=h.FIELD/'kss-readback-labelled/programme-slots.npz'
        elif name=='fleurs':path=h.FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz'
        elif name=='nov28':
            path=net.WORK/'receive/native/transport/direct-slots.npz'
            while not path.exists():time.sleep(3)
        else:path=h.FIELD/'speaker-diversity/holdouts'/name/'projected.npz'
        _,w=radio.release.load_words(h.check(path,prior['projection_sha256']))
        rate,pcm=wavfile.read(h.check(h.ROOT/prior['shipped_file'],prior['shipped_wav_sha256']))
        if rate!=32000 or len(w)*640!=len(pcm):
            raise ValueError('Different signed source')
        x,_=net.inputs(w,pcm)
        output=OUT/name;output.mkdir(parents=True,exist_ok=False)
        sets[name]={}
        for arm in ARMS:
            y,clipped=h.synthesize(pcm,net.fit_correction(x,models[arm],models[arm]),.5)
            wav=output/(arm+'.wav');wavfile.write(wav,32000,y)
            sets[name][arm]=dict(path=str(wav.relative_to(h.ROOT)),sha256=h.digest(wav),samples=len(y),clipped=clipped)
    while not (net.WORK/'forecasts.json').exists():time.sleep(3)
    primary=h.read(net.WORK/'forecasts.json')
    for name,arms in sets.items():
        if arms['candidate']['sha256']!=primary['sources'][name]['candidate']['sha256']:
            raise ValueError('Equal dose candidate is not the same original forecast')
    h.write(OUT/'forecasts.json',dict(protocol_sha256=PROTOCOL,
            primary_forecasts_sha256=h.digest(net.WORK/'forecasts.json'),weights_sha256=pins,source_sha256=h.digest(Path(__file__)),sources=sets))


def score():
    from importlib.util import module_from_spec,spec_from_file_location
    spec=spec_from_file_location('published_contextual_scorer',net.AC/'contextual-speech/waveform-objective/score.py')
    old=module_from_spec(spec);spec.loader.exec_module(old)
    engine=old.shared_metric();metric=engine.prior_scorer()
    data=h.read(OUT/'forecasts.json');primary=h.read(net.HERE/'results.json')
    if data['protocol_sha256']!=PROTOCOL or data['primary_forecasts_sha256']!=h.digest(net.WORK/'forecasts.json'):
        raise ValueError('Incorrect forecasts')
    sets=data['sources']
    for files in sets.values():
        if set(files)!=set(ARMS):raise ValueError('Incomplete treatment set')
        for r in files.values():h.check(h.ROOT/r['path'],r['sha256'])
    def waves(name):
        return {a:engine.load_wave(h.ROOT/r['path']) for a,r in sets[name].items()}
    groups={}
    def check_candidate(row,key):
        if abs(row['candidate']-key)>1e-10:raise ValueError('Candidate score changed at identical dose')
    for name,(folder,pin,num) in old.READINGS.items():
        directory=h.FIELD/folder
        m=h.read(h.check(directory/'frozen.json',pin));r=m['files']['stock']
        ref=engine.load_wave(h.check(directory/r['path'],r['sha256']))
        clips=waves(name);group={}
        for i,reading in enumerate(m['utterances']):
            sl=slice(reading['start_sample'],reading['end_sample']);tag=reading['filename']
            row={a:metric.quality(ref[sl],x[sl],20261202+i)['estoi'] for a,x in clips.items()}
            check_candidate(row,primary['groups'][name][tag]['candidate']['estoi'])
            group[tag]=row
        if len(group)!=num:raise ValueError('Missing reading')
        groups[name]=group
    known=h.read(h.check(net.AC/'waveform-speech-objective/level-calibration/fresh-eight.json',old.SEOUL_STOCK))
    dec=h.check(h.ROOT/'work/evs_gcc_independent/EVS_dec',known['decoder_sha256']);seoul={}
    with TemporaryDirectory() as tmp:
        for r in known['sources']:
            name=r['source'];directory=h.FIELD/'speaker-diversity/holdouts'/name
            file=h.check(directory/'speech.192',r['reference_stream_sha256']);out=Path(tmp)/(name+'.pcm')
            subprocess.run([dec,'-q','32',file,out],capture_output=True,check=True)
            ref=np.fromfile(h.check(out,r['reference_pcm_s16le_sha256']),'<i2')
            seoul[name]={a:metric.quality(ref,x,r['estoi_seed'])['estoi'] for a,x in waves(name).items()}
            check_candidate(seoul[name],primary['groups']['seoul'][name]['candidate']['estoi'])
    groups['seoul']=seoul
    m=h.read(h.check(h.ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json',old.RADIO))
    am,rate=sf.read(h.check(h.FIELD/'simulcast-validation/comparison/6100.wav',m['am_sha256']))
    if rate!=12000:raise ValueError('Wrong AM grid')
    clips=waves('nov28');broadcast={}
    for a,b in [(57,76),(95,114)]:
        tag=f'{a}-{b}'
        broadcast[tag]={k:metric.waveform_quality(x[a*32000:b*32000],am,a*50,0,-326)['fixed'] for k,x in clips.items()}
        check_candidate(broadcast[tag],primary['radio'][tag]['candidate']['fixed'])
    diffs={}
    for name,items in groups.items():
        diffs[name]={other:float(np.median([r['candidate']-r[other] for r in items.values()])) for other in ('small','acoustic','shifted')}
    h.write(net.HERE/'matched-dose.json',dict(protocol_sha256=PROTOCOL,forecast_sha256=h.digest(OUT/'forecasts.json'),
            primary_scores_sha256=h.digest(net.HERE/'results.json'),all_candidate_scores_reproduced=True,common_strength=.5,
            candidate_minus=diffs,groups=groups,broadcast=broadcast))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('forecast','score'))
    args=parser.parse_args()
    h.check(net.HERE/'matched-dose.md',PROTOCOL)
    with threadpool_limits(limits=1):
        forecast() if args.action=='forecast' else score()
