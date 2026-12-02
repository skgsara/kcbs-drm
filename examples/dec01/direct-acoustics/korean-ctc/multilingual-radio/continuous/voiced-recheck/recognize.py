"""Decode the two radio arms and cleanly received stock speech without opening references."""
import argparse
from pathlib import Path
import sys

import numpy as np
import onnxruntime as ort
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from read_continuous import OUT, WINDOWS, raw, strong
import score as prior

REG = 'e00022b7233b7fe9837b0a8654f24886533d598d6898ce74f8bbdd88e7f933ac'
SEALS = {'voiced': ('voiced-seal.json','1b3e1e291dfa7e5e30d8ffd5e8daae81cbcd590192033970958db89cf79c55d8'),
         'selected': ('mix-seal.json','a7b11fa96d37e66ae49b1f429d2367e805752226fe75841517ff05c40cd53a8c')}
CORPORA = {'kss': ('kss-readback-labelled','288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d'),
           'fleurs': ('korean-readback/bandwidth-control',strong.FLEURS_META)}
WORK = OUT/'voiced-recheck'
ACOUSTICS = HERE.parents[3]


def models():
    c = prior.module('recheck_korean_ctc', ACOUSTICS/'korean-ctc/recognize.py')
    v = prior.module('recheck_korean_vosk', ACOUSTICS/'open-korean-recognition/recognize.py')
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(raw.checked(c.WORK/'model.onnx',c.MODEL)),opts,providers=['CPUExecutionProvider'])
    vocab = {i:k for k,i in strong.read(raw.checked(c.WORK/'vocab.json',c.VOCAB)).items()}
    folder = raw.FIELD/'open-speech/vosk-model-small-ko-0.22'
    v.model_check(folder)
    v.SetLogLevel(-1)
    model = v.Model(str(folder))
    def recognize(x):
        down = resample_poly(x,1,2)
        gain = min(.1/np.sqrt(np.mean(down*down)),.95/np.max(abs(down)))
        pcm = np.rint(32768*gain*down).astype('<i2')
        wave = pcm.astype(float)/32768
        tokens = {'ctc':c.recognize(session,vocab,wave,16000)['words'], 'vosk':v.recognize(model,wave,16000)}
        from hashlib import sha256
        return dict(samples=len(pcm),pcm_sha256=sha256(pcm.tobytes()).hexdigest(),tokens=tokens)
    return recognize, {'ctc':c.MODEL,'vocabulary':c.VOCAB,'vosk':v.ZIP_SHA}


def controls(recognize):
    result = {}
    for corpus,(folder, pin) in CORPORA.items():
        directory = raw.FIELD/folder
        index = strong.read(raw.checked(directory/'frozen.json',pin))
        entry = index['files']['stock']
        x = strong.waveform(directory/entry['path'],entry['sha256'])
        segments = index['utterances']
        ids = [0,1,2]
        if corpus=='fleurs':
            i, = [i for i,s in enumerate(segments) if s['prompt_id']=='1566']
            if i not in ids:
                ids.append(i)
        rows = {}
        for i in ids:
            seg = segments[i]
            rows[i] = recognize(x[seg['start_sample']:seg['end_sample']])
        result[corpus] = dict(cohort=pin,stock_waveform=entry['sha256'],utterances=rows)
    return result


def run(treatment):
    WORK.mkdir(parents=True,exist_ok=True)
    raw.checked(HERE/'protocol.md',REG)
    earlier = raw.digest(WORK/'voiced-hypotheses.json') if treatment=='selected' else None
    manifest, expected = SEALS[treatment]
    source = raw.FIELD/'broadcast-prosody'
    entry = strong.read(raw.checked(source/manifest,expected))['files']['nov28']
    if entry['source'] != strong.SOURCE:
        raise ValueError('Different base receiver waveform')
    recognize, signatures = models()
    result = {}
    for arm, data in entry['arms'].items():
        pin = data['sha256']
        x = strong.waveform(source/f'nov28-{treatment}-{arm}.wav',pin)
        if len(x)!=9497600:
            raise ValueError('Incorrect native timeline')
        result[arm] = dict(waveform=pin,panels={a:recognize(x[a*32000:b*32000]) for a,b in WINDOWS})
        print('decoded',treatment,arm,flush=True)
    stock = controls(recognize) if treatment=='voiced' else None
    strong.save(WORK/f'{treatment}-hypotheses.json',dict(protocol=REG,code=raw.digest(Path(__file__)),models=signatures,
                source_manifest=expected,previous_treatment=earlier,arms=result,positive_controls=stock))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('treatment',choices=SEALS)
    run(p.parse_args().treatment)
