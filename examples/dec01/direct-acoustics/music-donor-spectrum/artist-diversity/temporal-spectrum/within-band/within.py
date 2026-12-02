"""Transfer learned within-band detail to the earlier signed waveform and render a fixed-clock duet."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from data import HERE as TEMPORAL, OUT, WORK, checked, digest, refine, write
spec = spec_from_file_location('temporal_renderer',TEMPORAL/'forecast.py')
renderer = module_from_spec(spec)
spec.loader.exec_module(renderer)
from estimate_kcbs_speech import observed

B = refine.baseline


def render(waves, projector):
    base = waves['baseline'].ravel()
    original = B._analysis(base)
    candidate = B._analysis(waves['temporal'].ravel())
    level = np.log1p(abs(original[:,1:160]))
    raw = np.log1p(abs(candidate[:,1:160]))-level
    detail = np.clip(raw-raw @ projector,-np.log(2),np.log(2))
    weight = np.clip((50*np.arange(1,160)-350)/200,0,1)
    w2 = B.SCORE_WINDOW**2
    norm = np.zeros((len(original)+1)*B.STEP)
    norm[:-B.STEP] = np.tile(w2[:B.STEP],len(original))
    norm[B.STEP:] += np.tile(w2[B.STEP:],len(original))
    unit = B._phase(original[:,1:160])
    for label,terms in [('baseline',None),('detail',detail),('shifted',np.roll(detail,200,axis=0))]:
        transformed = original.copy()
        if terms is not None:
            transformed[:,1:160] = np.maximum(0.,np.expm1(level+terms*weight))*unit
        audio = np.clip(np.rint(B._inverse(transformed,norm)),-32768,32767).astype('<i2').reshape(-1,640)
        if terms is None:
            np.testing.assert_array_equal(audio,waves['baseline'])
        yield label,audio


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    models = renderer.load()
    projector=models[0]['projector']
    pinbook=OUT/'forecasts/forecasts.json'
    sources=json.loads(pinbook.read_bytes())['forecasts']
    duet=WORK.parent/'nov19-received-period/fixed-clock/170940/observed.npz'
    prior=TEMPORAL.parents[2]/'nov19-duet/received-period/fixed-clock/queries.json'
    record=json.loads(prior.read_bytes())['sources']['170940']
    coords,words=observed(checked(duet,record['projection_sha256']))
    np.testing.assert_array_equal(coords,np.arange(2597253360,2597253660))
    clips=dict(renderer.waves(words,coords,models))
    results={}
    for name in list(sources)+['duet']:
        if name=='duet':
            waves=clips
            pin=record['projection_sha256']
        else:
            pin=sources[name]['sha256']
            with np.load(checked(OUT/'forecasts'/(name+'.npz'),pin),allow_pickle=False) as z:
                waves={k:z[k] for k in ('baseline','temporal')}
        y=dict(render(waves,projector))
        dest=out/(name+'.npz')
        np.savez_compressed(dest,**y,full_temporal=waves['temporal'])
        results[name]=dict(source_sha256=pin,sha256=digest(dest),words=len(y['baseline']))
        print(name,flush=True)
    write(out/'forecasts.json',dict(protocol_sha256=digest(HERE/'protocol.md'),renderer_sha256=digest(Path(__file__)),
                                    input_forecast_sha256=digest(pinbook),duet_registration_sha256=digest(prior),forecasts=results))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    with threadpool_limits(limits=1):
        run(p.parse_args().directory)
