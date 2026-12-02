"""Single-IQ inference of the donor-trained phonetic-distillation spectral correction."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import network as net
from network import h

prior_path=h.check(net.AC/'acoustic-unit-sequence/receiver.py',
                   '9d503713e3ab13f1c9dc6c4032baca1d33871ecd2bea7410c4e60cfa7724073a')
spec=spec_from_file_location('unit_radio_reception',prior_path)
radio=module_from_spec(spec)
spec.loader.exec_module(radio)
ARMS=('small','acoustic','candidate','shifted')


def weights():
    result={}
    pins={}
    for size,arms in [('small',('small',)),('large',ARMS[1:])]:
        base=net.WORK/('fit-'+size)
        info=h.read(base/'fit.json')
        if (info['protocol_sha256']!=net.PROTOCOL or info['network_sha256']!=h.digest(Path(net.__file__))
                or info.get('boundary_protocol_sha256')!='3179d4cdb98bacae5e8a9509b585098468558c17e9b9a9c5c1ff728088fc7370'):
            raise ValueError('Changed training protocol or model implementation')
        for arm in arms:
            pin=info['weights_sha256'][arm]
            with np.load(h.check(base/(arm+'.npz'),pin),allow_pickle=False) as z:
                result[arm]={k:z[k] for k in z.files}
            pins[arm]=pin
    return result,pins


def run(projection, directory, models):
    coords, words=radio.release.load_words(projection)
    source, earlier_preclip, profile=radio.release.shipped_pcm(words)
    x,_=net.inputs(words,source)
    directory.mkdir(parents=True,exist_ok=False)
    arms={}
    def save(arm,pcm,n):
        path=directory/(arm+'.wav')
        wavfile.write(path,32000,pcm)
        arms[arm]=dict(path=str(path.relative_to(h.ROOT)) if path.is_relative_to(h.ROOT) else str(path),
                      sha256=h.digest(path),samples=len(pcm),clipped=n,
                      rail_samples=int(np.sum((pcm==-32768)|(pcm==32767))))
    save('source',source,None)
    for arm in ARMS:
        m=models[arm]
        delta=net.fit_correction(x,m,m)
        if not np.isfinite(delta).all():
            raise ValueError('Invalid predicted acoustic correction')
        candidate,n=h.synthesize(source,delta,float(m['dose']))
        save(arm,candidate,n)
        if arm=='candidate':
            if float(m['dose'])!=1:
                candidate,n=h.synthesize(source,delta,1.)
            save('fixed',candidate,n)
    return arms,dict(words=len(words),first=int(coords[0]),last=int(coords[-1]),projection_sha256=h.digest(projection),
                      source_profile_sha256=profile,released_preclip=earlier_preclip)


def forecast():
    models,pins=weights()
    previous=h.read(h.check(h.FIELD/'spectrum-trajectory/sealed.json',h.BASE))['sources']
    sources,meta={},{}
    for name,old in previous.items():
        if name=='nov28':
            path,info=radio.broadcast_projection(h.FIELD/'simulcast-validation/6140-iq.wav',net.WORK/'receive',
                                                h.ROOT/'work/dream-clear-control/dream')
        elif name=='kss':
            path=h.FIELD/'kss-readback-labelled/programme-slots.npz'
        elif name=='fleurs':
            path=h.FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz'
        else:
            path=h.FIELD/'speaker-diversity/holdouts'/name/'projected.npz'
        records,native=run(h.check(path,old['projection_sha256']),net.WORK/'out'/name,models)
        if records['source']['sha256']!=old['shipped_wav_sha256'] or native['words']!=old['words']:
            raise ValueError(f'Different released PCM for {name}')
        sources[name]=records
        meta[name]=native
        print('Sealed',name,flush=True)
    h.write(net.WORK/'forecasts.json',dict(protocol_sha256=net.PROTOCOL,source_sha256=h.digest(Path(__file__)),
            weights_sha256=pins,previous_released_sources_sha256=h.BASE,sources=sources,radio=info,native=meta))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest='action',required=True)
    subs.add_parser('forecast')
    a=subs.add_parser('iq');a.add_argument('iq',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--dream',type=Path,default=h.ROOT/'work/dream-clear-control/dream')
    args=p.parse_args()
    h.check(net.HERE/'protocol.md',net.PROTOCOL)
    with threadpool_limits(limits=1):
        if args.action=='forecast':
            forecast()
        else:
            models,pins=weights()
            out=args.output.resolve()
            path,info=radio.broadcast_projection(args.iq.resolve(),out,args.dream)
            files,native=run(path,out/'output',models)
            h.write(out/'report.json',dict(protocol_sha256=net.PROTOCOL,weights_sha256=pins,
                    reception=info,native=native,files=files))
