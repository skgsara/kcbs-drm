"""Repeat the open Korean ASR check on fixed candidate and matched receiver PCM."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

import soundfile as sf
from vosk import Model, SetLogLevel

HERE = Path(__file__).resolve().parent
KOREAN = HERE.parents[1] / 'open-korean-recognition'
sys.path.insert(0, str(KOREAN))
from recognize import digest, model_check, recognize
spec = importlib.util.spec_from_file_location('open_lexical_metrics', KOREAN / 'score.py')
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)


def run(folder, acoustic_model, timings):
    model_check(acoustic_model)
    SetLogLevel(-1)
    model = Model(str(acoustic_model))
    frozen = json.loads((folder / 'frozen.json').read_bytes())
    am_data = json.loads(timings.read_bytes())['broadcast']
    verified = json.loads((KOREAN / 'result.json').read_bytes())
    references = {}
    for k, rows in am_data['am'].items():
        ref = ''.join(metrics.hangul(word) for _,_,word in rows)
        if sha256(ref.encode()).hexdigest() != verified['broadcast'][k]['am_hypothesis_sha256']:
            raise ValueError('unexpected frozen AM recognition')
        references[k] = ref
    arms = {}
    for name, item in frozen['arms'].items():
        path = folder / item['file']
        if digest(path) != item['sha256']:
            raise ValueError('different receiver waveform')
        row = {}
        for start, other in [('57', '95'), ('95', '57')]:
            audio, rate = sf.read(path, start=int(start)*32000, frames=19*32000)
            if rate != 32000 or len(audio) != 608000:
                raise ValueError('wrong sample grid')
            hyp = ''.join(metrics.hangul(word) for _,_,word in recognize(model, audio, rate))
            row[start] = dict(recognized_characters=len(hyp), am_characters=len(references[start]),
                              edits_vs_am=metrics.distance(hyp, references[start]), edits_vs_other_am=metrics.distance(hyp, references[other]),
                              recognized_sha256=sha256(hyp.encode()).hexdigest())
        arms[name] = row
    check = all(all(arms['deployed'][k][key] == verified['broadcast'][k][key] for key in ('edits_vs_am', 'edits_vs_other_am')) for k in references)
    return dict(protocol_sha256=digest(HERE / 'recognition-protocol.md'), reader_sha256=digest(Path(__file__)),
                frozen_waveforms_sha256=digest(folder / 'frozen.json'), reference_result_sha256=digest(KOREAN / 'result.json'),
                reproduces_deployed_distances=check, arms=arms)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ['waveforms','model','am_recognition','output']:
        p.add_argument(k, type=Path)
    a = p.parse_args()
    result = run(a.waveforms, a.model, a.am_recognition)
    with a.output.open('x') as f:
        f.write(json.dumps(result, indent=2, allow_nan=False)+'\n')
