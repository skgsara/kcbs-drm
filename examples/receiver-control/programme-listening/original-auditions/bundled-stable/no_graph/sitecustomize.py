"""Reject ONNX dependencies and models during the bundled-only listening audit."""
import os
import sys


def exclude_graph(event, args):
    if event=='import' and str(args[0]).split('.')[0] in ('onnx','onnxruntime'):
        raise RuntimeError(f'Bundled audit denied graph import {args[0]}')
    if event=='open' and isinstance(args[0], (str,bytes)):
        if os.fsdecode(args[0]).lower().endswith('.onnx'):
            raise RuntimeError('Bundled audit denied opening an ONNX model')


sys.addaudithook(exclude_graph)
