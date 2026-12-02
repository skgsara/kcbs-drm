"""Spectral and optional bass synthesis with a compact, frozen 119-source regression."""
from pathlib import Path
import sys
from tempfile import TemporaryFile

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
BASS_DIR=HERE.parents[1]/'music-pitch/period-trajectory/bass-synthesis'
sys.path[:0]=[str(ROOT/'scripts'),str(BASS_DIR)]
import bass_runtime as bass
import kcbs_music_refinement as refine
import kcbs_music_repeat_rate as period
from estimate_kcbs_speech import digest

ARTIST_SHA='a0d1f34db0ac2fce10a9e1e528c6aa8af4f84da6f4e8abc68c11f8e0a0f9e36b'
BASS_SHA='afe9c8e711f14c0a7d887b5a572b6c11f9ced48e8ff00dde29fd4e440a50065b'
PERIOD_SHA='92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053'


def checked(path,sha):
    if digest(path)!=sha:
        raise ValueError(f'Unexpected numerical resource {path.name}')
    return path


def model():
    path=checked(HERE/'artist-spectrum.npz',ARTIST_SHA)
    with np.load(path,allow_pickle=False) as weights:
        return {k:weights[k] for k in weights}


def bass_models():
    archive=BASS_DIR/'bass-model.npz'
    return (period.load_model(checked(ROOT/'models/kcbs-music-repeat-rate-v1.npz',PERIOD_SHA)),
            bass.load(checked(archive,BASS_SHA)))


def enhance(words,wave,frequency,bass_model):
    targets=bass.predict(words,bass_model)
    for _,chunk,_ in bass.chunks(wave.reshape(-1),frequency,targets):
        yield chunk.reshape(-1,bass.HOP)


def synthesize(words,coords,models):
    """One contiguous received run, reset by the standard timeline writer at gaps."""
    base, artist, extra=models
    with threadpool_limits(limits=1):
        if extra is None:
            yield from refine.iter_run(words,coords,(base,artist))
            return
        periods,bass_model=extra
        f=period.HZ[period.infer(words,periods)[0]]
        with TemporaryFile() as scratch:
            coarse=np.memmap(scratch,dtype='<i2',mode='w+',shape=(len(words),bass.HOP))
            offset=0
            for audio in refine.iter_run(words,coords,(base,artist)):
                coarse[offset:offset+len(audio)]=audio
                offset+=len(audio)
            if offset!=len(words):
                raise ValueError('Broadband and received clocks diverged')
            yield from enhance(words,coarse,f,bass_model)
            del coarse


def render_received(native, folder, include_bass=False):
    """Render a previous ordinary receiver result, reusing its own selected projection."""
    import json
    from direct_kcbs_text import kcbs_identity
    from estimate_kcbs_music import render

    report=json.loads((native/'report.json').read_bytes())
    evidence=report.get('diversity',{}).get('direct_slots') or report.get('direct_slots')
    if not evidence or not kcbs_identity(report.get('services',[])):
        return dict(status='no_kcbs_projection',received_slots=0,estimated_samples=0,silence_samples=0,files=[])
    extra=bass_models() if include_bass else None
    assets=(refine.baseline.load_model(),model(),extra)
    result=render(native/evidence['file'],folder,assets,synthesize,refine.baseline.MODEL_SHA256,refinement_sha256=ARTIST_SHA)
    if include_bass:
        result.update(bass_model_sha256=BASS_SHA,period_model_sha256=PERIOD_SHA)
    return result
