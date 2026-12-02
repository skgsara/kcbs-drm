"""Receive eight frozen EF0201 IQ files, seal every forecast, then score the sealed WAVs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[1]
ROOT = ACOUSTICS.parents[2]
SPECTRUM = ROOT / 'work/dec02-spectrum'
WORK = SPECTRUM / 'waveform-speech-objective/level-calibration'
FIXTURES = SPECTRUM / 'speaker-diversity/holdouts'
PROTOCOL = '23eaf19250727ffe9d62965a1e33cb89d80b4cf07eb40b53688f43720e7b720e'
HOLDOUT = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
ROSTER = ('s05','s10','s15','s20','s25','s30','s35','s40')
ARMS = ('baseline','mse','waveform','shuffled')
N = 3000
HOP = 640
RATE = 32000
PRIOR_GAIN = 2.374780461594655
MODELS = {
    'ridge': ('speech-donor-duration/ridge/models/fold-0.npz','7cdbef4c9dc2665fa1c220005bfe6f0d764e7ed147d2ae2b7e486968e0b9ffc1'),
    'duration': ('speech-donor-duration/out/weights-0.npz','7d24c0f31d472ef10fad8c52e81b39995f85aa5295bb64ccfe4c13e3221419aa'),
    'adapter': ('waveform-speech-objective/out/weights-0.npz','b008629668dedb41be96b9aa565f49101c4c87780e57f335e9682193c9327980'),
    'lpc': ('partial-speech-rf/model.npz','872ea667c3fc14732eb518b9d2bb819880ccebac212450931e18a97d9fd20c30'),
}
NATIVE = ACOUSTICS / 'vowel-rf/receive.py'


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Checksum failure: {path}')
    return path


def raw_hash(data):
    return sha256(np.ascontiguousarray(data).tobytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, values):
    content = json.dumps(values, indent=2, allow_nan=False) + '\n'
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f'Receipt already sealed with different content: {path}')
    else:
        path.write_text(content)


def roster():
    check(HERE / 'protocol.md', PROTOCOL)
    pin = read(check(FIXTURES / 'manifest.json', HOLDOUT))
    if (tuple(pin['speakers']) != ROSTER or pin['frames'] != 8*N
            or pin['received_source_packets'] != 8*600 or pin['direct_octets_verified'] != 8*N*22):
        raise ValueError('Fresh holdout roster, packet count or timeline changed')
    fit = read(check(SPECTRUM/'waveform-speech-objective/out/fold-0.json',
                     '8865768af5cb24b82f47248eff8392c2afcf6389cb2ff9a794751235529192b4'))
    if (fit['fold'] != 0 or fit['weights_sha256'] != MODELS['adapter'][1]
            or len(set(fit['donors'])) != 12 or set(ROSTER).intersection(fit['donors'])):
        raise ValueError('Unexpected estimator training or overlapping speakers')
    check(NATIVE, pin['receiver_sha256'])
    return pin


def receive(name, work, manifest, acoustic):
    folder = FIXTURES / name
    source = read(check(folder / 'manifest.json', manifest['receipts'][name]))
    iq = check(folder / 'challenge.wav', source['files']['challenge.wav'])
    rate, values = wavfile.read(iq, mmap=True)
    if rate != 48000 or values.shape != (3916800,2) or source['iq_pairs'] != len(values):
        raise ValueError('Unexpected IQ format or duration')
    dest = work / name / 'rx'
    if not dest.exists():
        with TemporaryDirectory(dir=dest.parent) as tmp:
            fresh = Path(tmp) / 'native'
            subprocess.run([sys.executable, '-B', NATIVE, iq, fresh], capture_output=True, check=True)
            fresh.rename(dest)
    files = ('direct-slots.npz', 'transport/packets.npz')
    for file in files:
        check(dest / file, source['files']['rx/native/' + file])
    ticks, words = acoustic.read_test_projection(dest)
    np.testing.assert_array_equal(ticks, np.arange(4500000,4500150))
    mask = np.arange(33)%3 != 1
    if (words.shape != (N,33) or words[:,~mask].any()
            or source['native_tick_half_open'] != [int(ticks[0]), int(ticks[-1])+1]
            or source['source_and_received_direct_sha256'] != raw_hash(words[:,mask])):
        raise ValueError('Failed projection bounds, octet mask or original receiver checksum')
    with np.load(dest/'transport/packets.npz',allow_pickle=False) as z:
        program = np.isin(z['ticks'], ticks)
        np.testing.assert_array_equal(z['ticks'][program], ticks)
        if not z['packet_ok'][program].all() or z['packet_ok'][program].shape != (150,4):
            raise ValueError('Incomplete program packets')
    return words, dict(iq_sha256=digest(iq), direct_projection_sha256=digest(dest/files[0]),
                       packets_sha256=digest(dest/files[1]), signalling_sha256=digest(dest/'signalling.json'),
                       native_tick_half_open=source['native_tick_half_open'], iq_frames=len(values), iq_sample_rate=rate,
                       valid_program_packets=600, direct_octets=N*22, direct_words_sha256=raw_hash(words),
                       fixture_manifest_sha256=manifest['receipts'][name])


def infer_one(task):
    name, work = task
    sys.path[:0] = [str(ACOUSTICS/'low-band-categorical'), str(ACOUSTICS/'intelligibility-training')]
    import donors as strong
    import score_seoul as acoustic

    dest = work/name
    dest.mkdir(exist_ok=True,parents=True)
    words, pin = receive(name, work, roster(), acoustic)
    models = {}
    for key,(file,checksum) in MODELS.items():
        with np.load(check(SPECTRUM/file, checksum), allow_pickle=False) as z:
            if key == 'lpc':
                models[key] = {k:z[k] for k in z.files if k.startswith('lpc_')}
            else:
                models[key] = {k:z[k] for k in z.files}
    base = strong.predict(*strong.acoustic_inputs(words), (models['ridge'], models['duration']))[1]
    carrier, eligible = acoustic.carrier_from_iq(words, models['lpc'])
    modes = words[:,0]
    idx = np.arange(N)
    ctx = np.concatenate([base[np.clip(idx+d,0,N-1)] for d in (-2,0,2)], axis=1)
    adapter = models['adapter']
    x = np.ones((N,129), np.float32)
    x[:,:96] = np.clip((ctx-adapter['mean'])/adapter['scale'],-6,6)
    x[:,96:128] = np.eye(32,dtype=np.float32)[modes>>3]
    order = idx.copy()
    rng = np.random.default_rng([20270114,93,0])
    for mode in np.unique(modes):
        loc = np.flatnonzero(modes == mode)
        order[loc] = rng.permutation(loc)
    wave_delta = np.tanh(x @ adapter['waveform'])
    corrections = dict(mse=np.tanh(x @ adapter['mse']), waveform=wave_delta, shuffled=wave_delta[order])
    arms = {}
    for arm in ARMS:
        bands = base.copy()
        if arm in corrections:
            bands[:,:19] = np.clip(base[:,:19]+corrections[arm],0,20)
        wave = acoustic.fusion.synthesize(bands,carrier,eligible,0)[0]['normalized'].astype('<f8',copy=False)
        if wave.shape != (N*HOP,) or not np.isfinite(wave).all():
            raise ValueError('Invalid output samples')
        np.save(dest/(arm+'.npy'),wave,allow_pickle=False)
        arms[arm] = dict(bands_sha256=raw_hash(bands),unscaled_waveform_sha256=raw_hash(wave),
                         unscaled_rms=float(np.sqrt(np.mean(wave**2))),samples=len(wave))
    write(dest/'inference.json', dict(source=name,fold=0,receiver=pin,eligible_words=int(eligible.sum()),
          carrier_sha256=raw_hash(carrier),permutation_sha256=raw_hash(order.astype('<i8')),
          shuffle_words_moved=int(np.count_nonzero(order!=idx)),arms=arms))
    print(f'{name}: fresh native IQ replay, 4 complete unscaled forecasts',flush=True)
    return digest(dest/'inference.json')


def infer(work, workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(infer_one,[(name,work) for name in ROSTER]))
    write(work/'raw-inference.json',dict(protocol_sha256=PROTOCOL,holdout_sha256=HOLDOUT,models=MODELS,
                                      receipt_sha256=dict(zip(ROSTER,rows,strict=True))))


def seal(work, calibration):
    pin = roster()
    previous = read(work/'raw-inference.json')
    if list(previous['receipt_sha256']) != list(ROSTER) or previous['holdout_sha256'] != HOLDOUT:
        raise ValueError('Incomplete original inference')
    # Both the working and published calibration receipts must exist before any forecasts can be sealed.
    frozen = read(check(calibration, digest(HERE/'calibration.json')))
    if frozen['protocol_sha256'] != PROTOCOL or [row['fold'] for row in frozen['folds']] != list(range(4)):
        raise ValueError('Incomplete or different donor calibration')
    fold = frozen['folds'][0]
    if fold['prior_gain'] != PRIOR_GAIN or not np.isfinite(fold['gain']) or fold['gain'] <= 0:
        raise ValueError('Unexpected fold-0 absolute level')
    rows = {}
    for name in pin['speakers']:
        dest = work/name
        record = read(check(dest/'inference.json',previous['receipt_sha256'][name]))
        for arm in ARMS:
            prior = record['arms'][arm]
            wave = np.load(dest/(arm+'.npy'),allow_pickle=False)
            if raw_hash(wave) != prior['unscaled_waveform_sha256'] or len(wave) != N*HOP:
                raise ValueError('Changed raw forecast')
            gain = fold['gain'] if arm in ('waveform','shuffled') else PRIOR_GAIN
            samples = gain*wave
            rounded = np.rint(samples)
            pcm = np.clip(rounded,-32767,32767).astype('<i2')
            wav = dest/(arm+'.wav')
            buf = BytesIO()
            wavfile.write(buf,RATE,pcm)
            if wav.exists():
                check(wav,sha256(buf.getbuffer()).hexdigest())
            else:
                with wav.open('xb') as out:
                    out.write(buf.getbuffer())
            above = int(np.count_nonzero(np.abs(samples)>32768))
            rms = float(np.sqrt(np.mean((pcm.astype(float)/32768)**2)))
            prior.update(gain=gain,calibrated_raw_rms_full_scale=float(np.sqrt(np.mean((samples/32768)**2))),
                         delivered_rms_full_scale=rms,raw_peak_full_scale=float(np.max(np.abs(samples))/32768),
                         raw_above_full_scale=above,raw_fraction_above_full_scale=above/len(pcm),
                         pcm_saturated_samples=int(np.count_nonzero(np.abs(rounded)>32767)),
                         calibrated_raw_sha256=raw_hash(samples),pcm_s16le_sha256=raw_hash(pcm),wav_sha256=digest(wav))
        rows[name] = record
    write(work/'seal.json',dict(protocol_sha256=PROTOCOL,holdout_manifest_sha256=HOLDOUT,
          frozen_donor_calibration_sha256=digest(calibration),raw_inference_manifest_sha256=digest(work/'raw-inference.json'),
          models=MODELS,receiver_sha256=pin['receiver_sha256'],gain_rule='waveform/shuffled use G_0; baseline/mse use prior fold 0',
          pcm_rule='symmetric clip(round-even(gain * unscaled), -32767, 32767), little-endian signed PCM16',
          sources=rows,number_of_sealed_wavs=len(rows)*len(ARMS)))
    print(f"Thirty-two WAVs sealed: {digest(work/'seal.json')}",flush=True)


def verify_seal(work):
    registered = roster()
    sealed = read(work/'seal.json')
    if (sealed['protocol_sha256'] != PROTOCOL or sealed['holdout_manifest_sha256'] != HOLDOUT
            or list(sealed['sources']) != registered['speakers'] or sealed['number_of_sealed_wavs'] != 32
            or sealed['frozen_donor_calibration_sha256'] != digest(HERE/'calibration.json')):
        raise ValueError('Complete original seal required before opening any reference')
    for name, row in sealed['sources'].items():
        if tuple(row['arms']) != ARMS or row['receiver']['fixture_manifest_sha256'] != registered['receipts'][name]:
            raise ValueError('Sealed source or arm roster changed')
        for arm,data in row['arms'].items():
            path = check(work/name/(arm+'.wav'), data['wav_sha256'])
            rate, pcm = wavfile.read(path,mmap=True)
            if rate != RATE or pcm.shape != (N*HOP,) or pcm.dtype != '<i2' or raw_hash(pcm) != data['pcm_s16le_sha256']:
                raise ValueError('Sealed signed waveform, duration or sample rate changed')
    return sealed


def score_one(task):
    name, ordinal, info, work = task
    from pystoi import stoi
    decoder = check(ROOT/'work/evs_gcc_independent/EVS_dec',
                    'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    folder = FIXTURES/name
    pin = read(check(folder/'manifest.json',info['receiver']['fixture_manifest_sha256']))
    stream = check(folder/'speech.192',pin['files']['speech.192'])
    with TemporaryDirectory() as tmp:
        target = Path(tmp)/'stock.pcm'
        subprocess.run([decoder,'-q','32',stream,target],capture_output=True,check=True)
        pcm = np.fromfile(target,'<i2')
    if pcm.shape != (N*HOP,):
        raise ValueError('Incorrect stock timeline')
    ref = pcm.astype(np.float64)
    reference_rms = float(np.sqrt(np.mean((ref/32768)**2)))
    scores = {}
    for arm,data in info['arms'].items():
        rate, pred = wavfile.read(check(work/name/(arm+'.wav'),data['wav_sha256']))
        if rate != RATE or pred.shape != pcm.shape or raw_hash(pred)!=data['pcm_s16le_sha256']:
            raise ValueError('Prediction changed after seal')
        np.random.seed(20261202+ordinal)
        scores[arm] = dict(**data,pcm16_estoi=float(stoi(ref,pred.astype(float),RATE,extended=True)),
                           raw_to_stock_rms_db=float(20*np.log10(data['calibrated_raw_rms_full_scale']/reference_rms)),
                           delivered_to_stock_rms_db=float(20*np.log10(data['delivered_rms_full_scale']/reference_rms)))
    candidate = scores['waveform']
    return dict(source=name,receiver=info['receiver'],eligible_words=info['eligible_words'],
                reference_stream_sha256=digest(stream),reference_pcm_s16le_sha256=raw_hash(pcm),
                reference_rms_full_scale=reference_rms,estoi_seed=20261202+ordinal,
                reference_samples=len(ref),seconds=len(ref)/RATE,arms=scores,
                raw_within_6dB=abs(candidate['raw_to_stock_rms_db'])<=6,
                delivered_within_6dB=abs(candidate['delivered_to_stock_rms_db'])<=6,
                clipping_guard=candidate['raw_fraction_above_full_scale']<.01,
                paired_estoi_gain={k:candidate['pcm16_estoi']-scores[k]['pcm16_estoi'] for k in ARMS if k!='waveform'})


def score(work, workers, output):
    seal = verify_seal(work)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(score_one,[(name,i,seal['sources'][name],work) for i,name in enumerate(ROSTER)]))
    # For eight equally weighted speakers, enumerate the exact bootstrap distribution of a
    # median using its two central order statistics. Expand only 6,435 count-vectors.
    from itertools import combinations_with_replacement
    from math import factorial
    draws = np.array(list(combinations_with_replacement(range(8),8)))
    weights = np.array([factorial(8)//np.prod([factorial(n) for n in np.bincount(row,minlength=8)]) for row in draws])
    if sum(weights) != 8**8:
        raise ValueError('Incomplete speaker bootstrap')
    summary = {}
    for k in ('baseline','mse','shuffled'):
        gains = np.array([r['paired_estoi_gain'][k] for r in rows])
        values = np.median(gains[draws],axis=1)
        sorted_idx = np.argsort(values)
        cdf = np.cumsum(weights[sorted_idx])
        ci = values[sorted_idx][np.searchsorted(cdf,np.ceil(np.array([.025,.975])*weights.sum()))]
        summary[k] = dict(median=float(np.median(gains)),improved=int(np.sum(gains>0)),
                          exact_speaker_bootstrap_95pct=ci.tolist())
    exact = all(r['seconds']==60 and all(a['samples']==N*HOP for a in r['arms'].values()) for r in rows)
    guard = all(r['raw_within_6dB'] and r['delivered_within_6dB'] and r['clipping_guard'] for r in rows)
    write(output,dict(protocol_sha256=PROTOCOL,holdout_manifest_sha256=HOLDOUT,seal_sha256=digest(work/'seal.json'),
          script_sha256=digest(Path(__file__)),sealed_wavs=32,fold=0,models=MODELS,
          gain_receipt_sha256=seal['frozen_donor_calibration_sha256'],gain_equation=seal['gain_rule'],
          signed_pcm_equation=seal['pcm_rule'],decoder_sha256='e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184',
          sources=rows,paired_waveform_gain=summary,median_pcm16_estoi={k:float(np.median([r['arms'][k]['pcm16_estoi'] for r in rows])) for k in ARMS},
          exact_timelines=exact,level_and_clipping_guard=guard,passes_independent_gate=exact and guard and summary['baseline']['median']>=.01))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('infer','seal','score'))
    parser.add_argument('--work', type=Path, default=WORK/'fresh-eight')
    parser.add_argument('--calibration', type=Path, default=WORK/'calibration.json')
    parser.add_argument('--output', type=Path, default=HERE/'fresh-eight.json')
    parser.add_argument('--workers', type=int, choices=range(1,5), default=2)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True,parents=True)
    with threadpool_limits(limits=1):
        if args.action == 'infer':
            infer(args.work, args.workers)
        elif args.action == 'seal':
            seal(args.work, args.calibration)
        else:
            score(args.work, args.workers, args.output)
