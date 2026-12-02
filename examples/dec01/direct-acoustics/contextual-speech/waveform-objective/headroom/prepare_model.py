"""Fetch or open the fixed public acoustic model and build its checked layer-8 ONNX graph."""
import argparse
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import onnx
from onnx import TensorProto, helper

ROOT = Path(__file__).resolve().parents[6]
DESTINATION = ROOT/'work/dec02-spectrum/contextual-speech/xlsr9.onnx'
REVISION = 'a6162331bac7e12c609ffe34c0a641b3efa6df62'
SOURCE = ('https://huggingface.co/XDcobra/wav2vec2-large-xlsr-53-korean-ONNX/'
          'resolve/' + REVISION + '/onnx/model_int8.onnx')
SOURCE_SHA = '28c6af1c7c51e304d8fbc1bab4dce7adf9d979150741a4fc12f812ae2445fea0'
GRAPH_SHA = 'b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63'
NODE = '/wav2vec2/encoder/layers.8/Add_1_output_0'


def check(path, expected):
    with path.open('rb') as model:
        digest = file_digest(model, 'sha256').hexdigest()
    if digest != expected:
        raise ValueError(f'{path} has SHA-256 {digest}; expected {expected}')


def crop_graph(source, output):
    check(source, SOURCE_SHA)
    parent = onnx.load(source)
    nodes = list(parent.graph.node)
    if not any(NODE in n.input and '/layers.9/layer_norm/' in n.name for n in nodes):
        raise ValueError('The registered output does not supply the next encoder layer')
    needed = {NODE}
    selected = []
    for n in reversed(nodes):
        if needed.intersection(n.output):
            selected.append(n)
            needed.update(n.input)
    if any('/layers.9/' in n.name for n in selected):
        raise ValueError('Unexpected downstream layer')
    parameters = [x for x in parent.graph.initializer if x.name in needed]
    result = helper.make_tensor_value_info(NODE, TensorProto.FLOAT, [1, 'steps', 1024])
    graph = helper.make_graph(list(reversed(selected)), 'korean-xlsr-first-nine-blocks',
                              list(parent.graph.input), [result], parameters)
    parent.graph.CopyFrom(graph)
    onnx.checker.check_model(parent)
    onnx.save(parent, output)
    check(output, GRAPH_SHA)


def prepare(source, destination):
    if destination.exists():
        check(destination, GRAPH_SHA)
        return
    destination.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=destination.parent) as scratch:
        folder = Path(scratch)
        if source is None:
            source = folder/'public-model.onnx'
            request = Request(SOURCE, headers={'User-Agent': 'kcbs-drm-model-preparation/1'})
            with urlopen(request, timeout=120) as response, source.open('xb') as local:
                copyfileobj(response, local)
        graph = folder/'xlsr9.onnx'
        crop_graph(source, graph)
        # Publish only a fully verified replacement. Concurrent callers derive identical bytes.
        graph.replace(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='use a local copy of the original pinned model')
    parser.add_argument('--output', type=Path, default=DESTINATION, help='output for the fixed acoustic extractor')
    args = parser.parse_args()
    prepare(args.source, args.output)
    print(f'{GRAPH_SHA}  {args.output}')
