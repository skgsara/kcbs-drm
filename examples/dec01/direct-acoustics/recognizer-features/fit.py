"""Continue a frozen spectral estimator with a cepstral trajectory loss on its emitted PCM."""
import argparse
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from features import CepstralLoss

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'waveform-multispeaker'))
import fit_adapter as previous

original, data = previous.original, previous.data
PROTOCOL = '691933cfd41cada0a381d4bd144261ea0f22d47b232a9d0ecbf1edd4a4ab8803'
CORES = '833040536e39db178b05dae05875963edb8f845c73b7d05c11ed750aec94bcd6'
MATCHED = '6b8f8532d234ae4e1364311aa2619bdd4c8acb0bcaa743c8bc2520bff56fc93c'
WORK = data.SPECTRUM/'recognizer-features'


def load_blocks():
    folder = previous.WORK/'fold-0/cores'
    registry = data.read(data.check(folder/'manifest.json', CORES))
    blocks = []
    for i, name in enumerate(previous.DONORS):
        path = data.check(folder/(name+'.npz'), registry['speakers'][name]['file_sha256'])
        with np.load(path, allow_pickle=False) as z:
            arrays = {name: z[name] for name in z.files}
        for j, start in enumerate(previous.STARTS):
            reference = arrays['pcm'][j]
            pulse = original.PulseBlock(arrays['carrier'][j], arrays['eligible'][j], 0, int(start-1))
            metric = original.Estoi(reference, previous.SEED+100*i+j)
            block = original.Block(arrays['x'][j], arrays['baseline'][j].astype(float),
                                   arrays['truth'][j].astype(float), pulse, metric)
            blocks.append((block, CepstralLoss(reference)))
    return blocks


def additional_gradient(block, cepstral, model, gain):
    bands, delta, active = original.corrected(block.x, block.baseline, model)
    raw, magnitudes = block.wave.forward(bands)
    scaled = raw * gain
    value, gradient = cepstral.loss_gradient(np.clip(scaled, -32767, 32767))
    gradient *= gain * (np.abs(scaled) < 32767)
    low_grad = block.wave.backward(gradient, magnitudes)[:, :19]
    return block.x.T @ (low_grad * active * (1-delta**2)), value


def fit(folder):
    data.check(HERE/'protocol.md', PROTOCOL)
    frozen, calibration = previous.frozen(0)
    gain = calibration['gain']
    blocks = load_blocks()
    candidate, matched = original.Adam(), original.Adam()
    for opt in (candidate, matched):
        opt.weights[:] = frozen['waveform']
    epochs = []
    for epoch, rate in enumerate((.0006, .00025)):
        permutation = np.random.default_rng([previous.SEED, 0, epoch]).permutation(len(blocks))
        metrics = []
        for batch in permutation.reshape(-1, 6):
            candidate_grad = np.zeros_like(candidate.weights)
            matched_grad = np.zeros_like(matched.weights)
            for i in batch:
                block, cepstral = blocks[i]
                g, estoi, _ = original.loss_gradient(block, candidate.weights, gain, True)
                extra, loss = additional_gradient(block, cepstral, candidate.weights, gain)
                candidate_grad += g + .20 * extra
                m, prior_estoi, _ = original.loss_gradient(block, matched.weights, gain, True)
                matched_grad += m
                metrics.append((estoi, prior_estoi, loss))
            candidate.update(candidate_grad / len(batch), rate)
            matched.update(matched_grad / len(batch), rate)
        averages = np.mean(metrics, axis=0)
        epochs.append(dict(epoch=epoch+1, updates=candidate.step, candidate_estoi=float(averages[0]),
                           matched_estoi=float(averages[1]), candidate_cepstral_loss=float(averages[2])))
        print(epochs[-1], flush=True)
    with np.load(data.check(previous.WORK/'fold-0/weights.npz', MATCHED), allow_pickle=False) as prior:
        np.testing.assert_array_equal(matched.weights.astype('f4'), prior['candidate'])
    folder.mkdir(exist_ok=True, parents=True)
    path = folder/'weights.npz'
    data.store(path, prior=frozen['waveform'], matched=matched.weights.astype('f4'),
               candidate=candidate.weights.astype('f4'), mean=frozen['mean'], scale=frozen['scale'])
    data.write(folder/'fit.json', dict(protocol_sha256=PROTOCOL, coefficients_sha256=data.digest(path),
               starting_sha256=calibration['weights_sha256'], matched_archive_sha256=MATCHED,
               donor_cores_sha256=CORES, blocks=len(blocks), gain=gain, donors=list(previous.DONORS),
               epochs=epochs, code_sha256={n: data.digest(HERE/n) for n in ('features.py','fit.py')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=WORK)
    with threadpool_limits(limits=1):
        fit(parser.parse_args().work)
