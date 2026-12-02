"""Experimental contextual speech equalizer from one DRM IQ input and fixed model files."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from protection import CEILING, HERE, eq, protect

SPEC = spec_from_file_location('frozen_korean_features', HERE.parent.parent/'features.py')
encoder = module_from_spec(SPEC)
SPEC.loader.exec_module(encoder)
GRAPH_SHA = 'b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63'
WEIGHT_SHA = 'c72dc086c4b7fb7aeff1632aa979d5a8b4d6f375636fb66d846bf34d5aa5aa45'


def equalize_range(pcm, session, projection, params):
    n = len(pcm)//eq.HOP
    if n < 2:
        # A single word is shorter than the acoustic encoder's receptive field.
        return eq.deliver(protect(pcm)[0])
    state = encoder.projected_features(session, pcm, projection)
    acoustic = eq.align(state, n)
    local = np.clip((eq.local_features(pcm)-params['mean'])/params['scale'], -4, 4)
    acoustic = np.clip(((acoustic-params['hmean'])/params['hscale'])@params['basis'], -4, 4)
    features = np.column_stack((local, np.ones(n), acoustic))
    weights = params['contextual_weights']
    strength = float(params['contextual_strength'])
    if strength != .75:
        raise ValueError('Unexpected fixed contextual strength')
    # Compute FIR bands in bounded overlapping slabs; only the complete-stream
    # endpoints use reflected samples. One real word exceeds the 128-sample FIR halo.
    result = np.empty_like(pcm)
    for first in range(0, n, 256):
        stop = min(n, first+256)
        left, right = max(0, first-1), min(n, stop+1)
        sinc_left, sinc_right = max(0, left-1), min(n, right+1)
        bands = eq.filtered(pcm[sinc_left*eq.HOP:sinc_right*eq.HOP])
        bands = bands[(left-sinc_left)*eq.HOP:(right-sinc_left)*eq.HOP]
        raw, _ = eq.render_block(pcm[left*eq.HOP:right*eq.HOP], bands,
                                 eq.extended_knots(features, left, right), weights, strength)
        limited, _ = protect(raw)
        core = limited[(first-left)*eq.HOP:(stop-left)*eq.HOP]
        if np.max(np.abs(core)) > CEILING+1e-7:
            raise ValueError('Peak limit exceeded')
        result[first*eq.HOP:stop*eq.HOP] = eq.deliver(core)
    if np.any(result.reshape(n, -1)[~pcm.reshape(n, -1).any(axis=1)]):
        raise ValueError('Altered a silent source word')
    return result


def prepare_playback(graph):
    """Validate the two static models and create the CPU acoustic session."""
    graph = eq.checked(graph.resolve(), GRAPH_SHA)
    weights = eq.checked(HERE/'equalizer.npz', WEIGHT_SHA)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(graph), options, providers=['CPUExecutionProvider'])
    projection = np.random.default_rng(2026120279).normal(0, 1/16, (1024, 256)).astype('f4')
    with np.load(weights, allow_pickle=False) as archive:
        params = {k: archive[k] for k in archive}
    return session, projection, params


def playback(receiver, out, prepared):
    """Equalize an already received waveform; retain independent clock ranges and gap silence."""
    session, projection, params = prepared
    radio = json.loads((receiver/'report.json').read_bytes())
    speech = receiver/'estimated-speech'
    released = json.loads((speech/'report.json').read_bytes()) if (speech/'report.json').is_file() else {'files': []}
    files = []
    for row in released['files']:
        path = eq.checked(speech/row['file'], row['sha256'])
        rate, pcm = wavfile.read(path, mmap=True)
        if rate != eq.RATE or len(pcm) != eq.HOP*row['timeline_slots'] or pcm.dtype != np.int16:
            raise ValueError('Invalid receiver playback clock')
        result = np.zeros_like(pcm)
        for start, length in row['received_ranges']:
            span = slice(start*eq.HOP, (start+length)*eq.HOP)
            result[span] = equalize_range(pcm[span], session, projection, params)
        name = 'experimental-' + path.name
        with (out/name).open('xb') as wav:
            wavfile.write(wav, rate, result)
        files.append(dict(file=name, sha256=eq.digest(out/name), released_sha256=row['sha256'], samples=len(result),
                          first_native_tick=row['first_native_tick'], first_slot=row['first_slot'],
                          received_ranges=row['received_ranges'], silence_samples=row['silence_samples'],
                          maximum_signed_magnitude=int(np.max(np.abs(result.astype(np.int32))))))
    return dict(status='experimental_estimate' if files else 'no_estimated_speech',
                graph_sha256=GRAPH_SHA, equalizer_sha256=WEIGHT_SHA,
                receiver_report_sha256=eq.digest(receiver/'report.json'), projection_sha256=released.get('projection_sha256'),
                consumed_sample_pairs=radio.get('consumed_sample_pairs'), crc_valid_packets=radio.get('crc_valid_packets'),
                received_slots=released.get('received_slots', 0), files=files)


def main(args):
    prepared = prepare_playback(args.graph)
    source, out = args.iq.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    receiver = out/'receiver'
    command = [sys.executable, '-B', str(eq.ROOT/'scripts/receive_drm_iq.py'),
               str(source), str(receiver), '--waveform-speech']
    if args.dream:
        command.extend(['--dream', str(args.dream.resolve())])
    if args.sample_rate is not None:
        command.extend(['--sample-rate', str(args.sample_rate)])
    if args.offset_hz:
        command.extend(['--offset-hz', str(args.offset_hz)])
    if args.reacquire:
        command.append('--reacquire')
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    receipt = playback(receiver, out, prepared)
    receipt = dict(status=receipt.pop('status'), iq_sha256=eq.digest(source), **receipt)
    eq.save(out/'report.json', receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq', type=Path, help='sole recording input')
    parser.add_argument('output', type=Path, help='new output directory')
    parser.add_argument('--graph', type=Path, default=encoder.GRAPH, help='fixed Korean acoustic ONNX graph')
    parser.add_argument('--dream', type=Path, help='local finite-input Dream receiver')
    parser.add_argument('--sample-rate', type=int, help='sample pairs per second for raw IQ')
    parser.add_argument('--offset-hz', type=float, default=0.)
    parser.add_argument('--reacquire', action='store_true', help='use the receiver’s additional acquisition starts')
    with threadpool_limits(limits=1):
        main(parser.parse_args())
