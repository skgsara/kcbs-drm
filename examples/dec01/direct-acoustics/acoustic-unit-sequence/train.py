"""Learn a finite-state acoustic model on the named Seoul training speakers."""
import argparse
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from sklearn.cluster import MiniBatchKMeans
from threadpoolctl import threadpool_limits

import model as h


def donor(row):
    def path(name):
        info = row[name]
        return h.check(h.ROOT / info['path'], info['sha256'])
    words = np.load(path('words'), allow_pickle=False)
    rate, released = wavfile.read(path('waveform'))
    stock = np.fromfile(path('stock'), '<i2')
    if rate != 32000 or len(stock) != len(released) or len(words)*h.WORD != len(stock) or len(words) != 6000:
        raise ValueError('Inconsistent enrolled donor clock')
    return words, released, stock


def fit(training):
    take = slice(10, 4990)
    # Every fitted word has a real adjacent word on both sides inside its donor.
    words, receiver, obs, stock = (np.concatenate([v[i][take] for v in training]) for i in range(4))
    m = dict(target_mean=stock.mean(axis=0), target_sd=np.maximum(stock.std(axis=0), .3),
             obs_mean=obs.mean(axis=0), obs_sd=np.maximum(obs.std(axis=0), .3))
    target = np.clip((stock - m['target_mean'])/m['target_sd'], -4, 4)
    target[:, 0] *= .5
    km = MiniBatchKMeans(h.K, batch_size=2048, max_iter=100, max_no_improvement=20, n_init=1, random_state=h.SEED)
    km.fit(target)
    m['centers'] = km.cluster_centers_
    state = h.gold_unit(stock, m)
    np.testing.assert_array_equal(km.predict(target), state)
    count = np.bincount(state, minlength=h.K)
    if count.min() == 0:
        raise ValueError('Empty acoustic state')
    occ = count / count.sum()
    m['occupancy'] = occ
    trans = np.tile(8*occ, (h.K, 1))
    for a in np.split(state, len(training)):
        trans += np.bincount(a[:-1]*h.K + a[1:], minlength=h.K*h.K).reshape(h.K, h.K)
    m['transition'] = h.normalize(trans)
    receiver = receiver.astype(float)
    residual = stock.astype(float) - receiver
    x = np.clip((obs - m['obs_mean'])/m['obs_sd'], -5, 5).astype(float)
    def moment(values):
        result = np.tile(24*values.mean(axis=0), (h.K, 1))
        np.add.at(result, state, values)
        return result / (count+24)[:, None]
    m['gauss_mean'] = moment(x)
    m['gauss_var'] = np.maximum(moment(x*x) - m['gauss_mean']**2, .20)
    m['unit_residual'] = moment(residual)
    mode = words[:, 0].astype(int)
    histogram = np.bincount(mode*h.K+state, minlength=256*h.K).reshape(256, h.K)
    mode_prior = (1+histogram.sum(axis=1)) / (len(state)+256)
    m['mode_log'] = np.log((histogram + 32*mode_prior[:, None]) / (count+32))
    family = mode >> 2
    codes = h.labels(words)
    for i, size in enumerate(h.CARDINALITIES):
        v = codes[:, i]
        valid = v >= 0
        key = (family[valid]*h.K + state[valid])*size + v[valid]
        table = np.bincount(key, minlength=64*h.K*size).reshape(64, h.K, size)
        family_prior = h.normalize(table.sum(axis=1)+1.)
        conditional = h.normalize(table + 32*family_prior[:, None])
        m['lookup_'+str(i)] = np.log(conditional / family_prior[:, None]).transpose(0,2,1).astype('f4')
    return m, dict(fitting_words=len(state), states=h.K, min_state_count=int(count.min()), max_state_count=int(count.max()),
                   kmeans_steps=int(km.n_steps_), within_speaker_transitions=len(state)-len(training), emission_fields=codes.shape[1])


def train(out):
    h.check(h.HERE/'protocol.md', h.PROTOCOL)
    manifest = h.read(h.check(h.FIELD/'spectrum-trajectory/donors/manifest.json', h.DONORS))
    sources = manifest['sources']
    training = []
    for row in sources.values():
        words, pcm, stock = donor(row)
        received = h.analyze(pcm)
        training.append((words, received, h.observations(received), h.analyze(stock)))
    m, receipt = fit(training)
    calibration = {}
    for i, ((name, row), (words, coeff, _, _)) in enumerate(zip(sources.items(), training, strict=True)):
        _, pcm, stock = donor(row)
        _, posterior = next(h.infer(words, coeff, m, ['candidate']))
        # Five real words on both edges cover the complete 40 ms synthesis window.
        guard = slice(5095, 5905)
        cut = slice(5*h.WORD, -5*h.WORD)
        signal = pcm[guard.start*h.WORD:guard.stop*h.WORD]
        target = stock[5100*h.WORD:5900*h.WORD]
        correction = (posterior @ m['unit_residual'])[guard]
        values = []
        for dose in h.DOSES:
            samples, _ = h.synthesize(signal, correction, dose)
            np.random.seed(h.SEED+i)
            values.append(float(stoi(target.astype(float), samples[cut].astype(float), 32000, extended=True)))
        calibration[name] = values
    pooled = np.mean(list(calibration.values()), axis=0)
    setting = h.DOSES[int(np.argmax(pooled))]
    m['dose'] = np.array(setting)
    out.mkdir(parents=True, exist_ok=True)
    weights = out/'units.npz'
    with weights.open('xb') as file:
        np.savez_compressed(file, **m)
    h.write(out/'fit.json', dict(protocol_sha256=h.PROTOCOL, donors_sha256=h.DONORS, code_sha256=h.digest(Path(__file__)),
            model_code_sha256=h.digest(Path(h.__file__)), received_field_code_sha256=h.digest(h.fields_path),
            weights_sha256=h.digest(weights), numerical_checks=h.selfcheck(), donor_names=list(sources),
            calibration_doses=h.DOSES, calibration_by_donor=calibration, mean_calibration_estoi=pooled.tolist(),
            selected_dose=setting, **receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=h.WORK)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        train(args.out)
