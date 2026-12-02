"""Generate registered EnCodec audio from observed words or one KCBS IQ file."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import latent as l
from codec_fast import FastCodec as Codec

OBS_DIR = l.HERE.parent/'acoustic-posterior'
sys.path.insert(0,str(OBS_DIR))
# The shared receive-only adapter imports its historical ONNX waveform frontend.
sys.path.append(str(l.FIELD/'vocoder-tools'))
import network as obs
spec = spec_from_file_location('codec_pilot_radio',l.HERE.parent/'acoustic-unit-sequence/receiver.py')
radio = module_from_spec(spec)
spec.loader.exec_module(radio)


def settings():
    fit=l.read(l.WORK/'fit.json')
    if (fit['protocol_sha256']!=l.PROTOCOL or fit['codec_sha256']!=l.digest(l.HERE/'codec.py')
            or fit['decoder_dispatch_sha256']!=l.digest(l.HERE/'codec_fast.py')
            or fit['model_sha256']!=l.digest(l.HERE/'latent.py') or not fit['score_external']):
        raise ValueError('Missing verified donor copy or changed code')
    models={}
    for name,pin in fit['model_weights'].items():
        with np.load(l.check(l.WORK/(name+'.npz'),pin),allow_pickle=False) as z:
            models[name]={k:z[k] for k in z.files}
    return models,fit['selected_dose']


def render(path,out,codec,models,dose):
    coords,words=radio.release.load_words(path)
    source,preclip,profile=radio.release.shipped_pcm(words)
    x,_=obs.inputs(words,source)
    z=codec.encode(source)
    x=l.features(z,x)
    roundtrip=codec.decode_float(z,len(source))
    delta=l.residual(x,models['direct'])
    spec_delta=l.residual(x,models['spectral'],True)
    pure=codec.decode_float(z+dose*delta,len(source))
    out.mkdir(parents=True,exist_ok=False)
    files={}
    def write(name, pcm, clipped):
        dest=out/(name+'.wav')
        wavfile.write(dest,32000,pcm)
        files[name]=dict(path=str(dest.relative_to(l.ROOT)) if dest.is_relative_to(l.ROOT) else str(dest),
                         sha256=l.digest(dest),samples=len(pcm),clipped=clipped,
                         rail_samples=int(np.count_nonzero((pcm == -32768) | (pcm == 32767))))
    write('source',source,None)
    write('roundtrip',*l.pcm(roundtrip,source))
    write('pure',*l.pcm(pure,source))
    direct=source.astype('f4')
    write('candidate',*l.pcm(direct+(pure-roundtrip),source))
    del pure
    for name,d in [('spectral',spec_delta),('shuffled',l.permute(delta,words[:,0]))]:
        synthesis=codec.decode_float(z+dose*d,len(source))
        write(name,*l.pcm(direct+(synthesis-roundtrip),source))
    return files,dict(words=len(words),hops=len(z),first=int(coords[0]),last=int(coords[-1]),
                      projection_sha256=l.digest(path),source_profile=profile,released_preclip=preclip)


def project(name):
    if name=='nov28':
        return radio.broadcast_projection(l.FIELD/'simulcast-validation/6140-iq.wav',l.WORK/'receive',l.ROOT/'work/dream-clear-control/dream')
    if name=='kss':
        return l.FIELD/'kss-readback-labelled/programme-slots.npz',None
    if name=='fleurs':
        return l.FIELD/'korean-readback/bandwidth-control/a/programme-slots.npz',None
    return l.FIELD/'speaker-diversity/holdouts'/name/'projected.npz',None


def forecast(index,groups):
    codec=Codec()
    models,dose=settings()
    old=l.read(l.check(l.FIELD/'spectrum-trajectory/sealed.json',l.SOURCE))['sources']
    for name in list(old)[index::groups]:
        entry=old[name]
        path,reception=project(name)
        dest=l.WORK/'out'/name
        files,native=render(l.check(path,entry['projection_sha256']),dest,codec,models,dose)
        if files['source']['sha256']!=entry['shipped_wav_sha256'] or native['words']!=entry['words']:
            raise ValueError('Unmatched receiver origin for '+name)
        l.save(dest/'receipt.json',dict(name=name,files=files,native=native,reception=reception,
                                       fit_sha256=l.digest(l.WORK/'fit.json'),renderer_sha256=l.digest(Path(__file__))))
        print('Sealed',name,flush=True)


def seal():
    old=l.read(l.check(l.FIELD/'spectrum-trajectory/sealed.json',l.SOURCE))['sources']
    sources,native={},{}
    reception=None
    for name,prior in old.items():
        row=l.read(l.WORK/'out'/name/'receipt.json')
        if (row['name']!=name or row['native']['projection_sha256']!=prior['projection_sha256']
                or row['files']['source']['sha256']!=prior['shipped_wav_sha256'] or set(row['files'])!=set(l.ARMS)
                or row['fit_sha256']!=l.digest(l.WORK/'fit.json') or row['renderer_sha256']!=l.digest(Path(__file__))):
            raise ValueError('Unmatched forecast receipt at '+name)
        for arm in row['files'].values():
            l.check(l.ROOT/arm['path'],arm['sha256'])
        sources[name]=row['files']
        native[name]=row['native']
        if name=='nov28':
            reception=row['reception']
    l.save(l.WORK/'forecasts.json',dict(protocol_sha256=l.PROTOCOL,fit_sha256=l.digest(l.WORK/'fit.json'),
        previous_released_sources_sha256=l.SOURCE,renderer_sha256=l.digest(Path(__file__)),sources=sources,
        native=native,radio=reception))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_subparsers(dest='action',required=True)
    f=a.add_parser('forecast')
    f.add_argument('--group',type=int,default=0)
    f.add_argument('--groups',type=int,default=1)
    a.add_parser('seal')
    q=a.add_parser('iq')
    q.add_argument('iq',type=Path)
    q.add_argument('out',type=Path)
    q.add_argument('--dream',type=Path,default=l.ROOT/'work/dream-clear-control/dream')
    args=p.parse_args()
    l.check(l.HERE/'protocol.md',l.PROTOCOL)
    with threadpool_limits(limits=1):
        if args.action=='forecast':
            forecast(args.group,args.groups)
        elif args.action=='seal':
            seal()
        else:
            out=args.out.resolve()
            models,dose=settings()
            path,reception=radio.broadcast_projection(args.iq.resolve(),out,args.dream)
            files,native=render(path,out/'rendered',Codec(),models,dose)
            l.save(out/'report.json',dict(protocol_sha256=l.PROTOCOL,fit_sha256=l.digest(l.WORK/'fit.json'),
                   files=files,native=native,reception=reception))
