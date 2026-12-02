"""Extract selected pretrained acoustic states from calibrated IQ-only receiver PCM."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, TensorProto
import onnxruntime as ort
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
OUT = FIELD/'contextual-speech'
DONORS = FIELD/'spectrum-trajectory/donors/manifest.json'
REGISTRY = 'bc21ed4caa58eaab68f0f378ea6a8865c8eb27e7ab1994441f05a8776a802ee8'
NODE = '/wav2vec2/encoder/layers.8/Add_1_output_0'
GRAPH = OUT/'xlsr9.onnx'


def load_module(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ctc = load_module('frozen_ctc', HERE.parent/'korean-ctc/recognize.py')
v = load_module('frozen_mel', HERE.parent/'neural-vocoder/render.py')


def make_graph():
    parent = onnx.load(ctc.checked(ctc.WORK/'model.onnx', ctc.MODEL))
    nodes = list(parent.graph.node)
    if not any(NODE in n.input and '/layers.9/layer_norm/' in n.name for n in nodes):
        raise ValueError('layer output did not feed the next transformer block')
    need = {NODE}
    chosen = []
    for n in reversed(nodes):
        if need.intersection(n.output):
            chosen.append(n)
            need.update(n.input)
    initial = [x for x in parent.graph.initializer if x.name in need]
    if any('/layers.9/' in n.name for n in chosen):
        raise ValueError('unexpected downstream state')
    graph = helper.make_graph(list(reversed(chosen)), 'korean-xlsr-first-nine-blocks',
                              list(parent.graph.input), [helper.make_tensor_value_info(NODE, TensorProto.FLOAT, [1,'steps',1024])], initial)
    parent.graph.CopyFrom(graph)
    onnx.checker.check_model(parent)
    onnx.save(parent, GRAPH)
    return ctc.digest(GRAPH)


def session():
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(str(GRAPH), opts, providers=['CPUExecutionProvider'])


def projected_features(model, pcm, projection):
    sound = ctc.prepared(pcm.astype(float)/32768, 32000)
    count = 1+(len(sound)-ctc.RECEPTIVE)//ctc.HOP
    blocks = []
    for start in range(0,count,600):
        stop = min(count,start+600)
        left,right = max(0,start-100),min(count,stop+100)
        end = (right-1)*ctc.HOP+ctc.RECEPTIVE if right<count else len(sound)
        clip = sound[left*ctc.HOP:end]
        x = (clip-clip.mean())/np.sqrt(clip.var()+1e-7)
        state, = model.run([NODE], {'input_values':x[None]})
        if state.shape != (1,right-left,1024) or not np.isfinite(state).all():
            raise ValueError('incorrect acoustic state shape')
        blocks.append(state[0,start-left:stop-left]@projection)
    return np.concatenate(blocks)


def inputs():
    registry = ctc.read(ctc.checked(DONORS, REGISTRY))['sources']
    rows = {}
    for name,r in registry.items():
        item = r['waveform']
        rows['donor-'+name] = (ROOT/item['path'],item['sha256'],52)
    for name,folder in ctc.FOLDERS.items():
        item = ctc.read(folder/'frozen.json')['files']['waveform']
        rows[name] = (folder/item['path'],item['sha256'],None)
    radio = ctc.read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    rows['nov28'] = (FIELD/'simulcast-validation/receiver-waveform/estimated-speech/estimate-001.wav', radio['wav_sha256'], None)
    fresh = ctc.read(HERE.parent/'waveform-speech-objective/level-calibration/fresh-eight.json')
    for r in fresh['sources']:
        name = r['source']
        rows[name] = (FIELD/'waveform-speech-objective/level-calibration/fresh-eight'/name/'waveform.wav',r['arms']['waveform']['wav_sha256'],None)
    return rows


def extract(model):
    projection = np.random.default_rng(2026120279).normal(0,1/16,(1024,256)).astype('f4')
    out = OUT/'features'
    out.mkdir(exist_ok=True)
    records = {}
    for name,(path,pin,seconds) in inputs().items():
        rate,pcm = wavfile.read(ctc.checked(path,pin),mmap=True)
        if rate != 32000 or pcm.ndim != 1 or pcm.dtype != np.int16:
            raise ValueError('wrong original IQ waveform')
        if seconds:
            pcm = pcm[:rate*seconds]
        feature_path = out/(name+'.npy')
        if feature_path.exists():
            raise FileExistsError(feature_path)
        hidden = projected_features(model,pcm,projection)
        np.save(feature_path,hidden,allow_pickle=False)
        records[name] = dict(wav_sha256=pin, features_sha256=ctc.digest(feature_path), samples=len(pcm), states=len(hidden))
        print(name,hidden.shape,flush=True)
        if name.startswith('donor-') and len(records)==16:
            ctc.save(OUT/'donor-features.json',dict(model=ctc.MODEL, cropped_graph_sha256=ctc.digest(GRAPH), sources=dict(records)))
    ctc.save(OUT/'features.json',dict(model=ctc.MODEL, cropped_graph_sha256=ctc.digest(GRAPH), sources=records))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['graph','extract'])
    args = parser.parse_args()
    if args.action=='graph':
        print(make_graph())
    else:
        extract(session())
