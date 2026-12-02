"""Score four frozen acoustic predictions on 13 registered Korean speech recordings."""
import argparse
from hashlib import file_digest, sha256
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CACHE = ROOT / 'work/dec02-spectrum'
DURATION = HERE.parent / 'speech-donor-duration'
spec = importlib.util.spec_from_file_location('duration_score', DURATION / 'score.py')
duration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(duration)
a1, seoul, level = duration.a1, duration.seoul, duration.level
NEW = tuple(f's{i:02d}' for i in range(5,41,5))
HYUN = 'librivox-ko-hyun-01'
ORIGINAL = (HYUN, 's02', 's11', 's27', 's36')
SOURCES = NEW + ORIGINAL
ARMS = ('prior', 'familiar', 'diverse', 'shuffled')
VISIBLE = np.arange(33) % 3 != 1
STOCK = ROOT / 'work/evs_gcc_independent/EVS_dec'
PROTOCOL = '272ae7f38db831c8e4369604b00f1a32fb9330830353d9e9bc87b5796d699682'
PINS = {
    DURATION / 'results.json': '2568b14b66716d790ce0f06f98bf07e8b67a58d0b049baf346ad837638807b95',
    DURATION / 'score.py': '92304c85820aa3ea44f953b053708a3287e0651e9a06e4f14f1b45ea0538a579',
    STOCK: 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184',
    HERE / 'protocol.md': PROTOCOL,
}
HOLDOUTS_SHA = 'e5cf9265badd31ead450bf26d54213f6a37080fd7332a9c08feed2b2dc177976'
GAIN = 2.374780461594655
RATE = 32000


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path, value):
    require(digest(path) == value, f'fingerprint mismatch for {path}')


def load(path):
    return json.loads(path.read_bytes())


def fingerprint(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def frozen(work, manifest):
    """Validate the complete 13-source freeze before authorizing scoring references."""
    index = load(manifest)
    require(index['protocol_sha256'] == PROTOCOL, 'prediction freeze identifies a different protocol')
    checked(manifest.parent/'fit.json', index['fit_sha256'])
    pinned = index['sources']
    require(set(pinned) == set(SOURCES), 'incomplete prediction freeze')
    result = {}
    for name in SOURCES:
        row = pinned[name]
        p = work / 'out/fold-0' / (name + '.npz')
        checked(p, row['file_sha256'])
        frames = 7500 if name == HYUN else 3000
        require(frames == row['frames'], f'wrong duration on {name}')
        with np.load(p,allow_pickle=False) as z:
            require(set(z.files) == set(ARMS), 'missing prediction or timing control')
            result[name] = {arm:z[arm] for arm in ARMS}
        for bands in result[name].values():
            require(bands.shape == (frames,32) and bands.dtype == np.float32 and
                    np.isfinite(bands).all() and bands.min() >= 0 and bands.max() <= 20,
                    f'invalid magnitude spectrum on {name}')
    return pinned, result


def inputs(name, work, holdouts, old, calibration, args):
    """All challenge-side acoustic inputs are frozen visible words and donor weights."""
    if name in NEW:
        folder = work / 'holdouts' / name
        checked(folder / 'manifest.json', holdouts['receipts'][name])
        info = load(folder / 'manifest.json')
        for filename in ('projected.npz', 'challenge.wav'):
            checked(folder / filename, info['files'][filename])
        with np.load(folder/'projected.npz',allow_pickle=False) as z:
            words, mask, coords = z['words'], z['observed'], z['coords']
        require(words.shape == (3000,33) and words.dtype == np.uint8 and mask.dtype == bool and
                mask.shape == words.shape and np.all(mask == VISIBLE) and not words[:,~VISIBLE].any() and
                np.array_equal(coords,np.arange(3000)), f'invalid direct projection for {name}')
        require(fingerprint(words[:,VISIBLE]) == info['source_and_received_direct_sha256'] and
                info['received_packets'] == 600, f'incomplete source receipt on {name}')
        with np.load(args.carrier_model,allow_pickle=False) as weights:
            carrier, eligible = seoul.carrier_from_iq(words, weights)
        provenance = dict(iq_sha256=info['files']['challenge.wav'], projection_sha256=info['files']['projected.npz'],
                          native_projection_sha256=info['files']['rx/native/direct-slots.npz'])
    else:
        ref = a1.load(duration.PRIOR / ('a1-waveform.json' if name == HYUN else 'seoul-waveform.json'))
        pin = ref['folds'][0 if name == HYUN else seoul.SPEAKERS.index(name)]
        _, carrier, eligible, _, provenance = duration.conditions(calibration[name], 0, pin, args)
        if name == HYUN:
            words = a1.causal.direct_words(a1.fusion.CACHE / name / 'speech.192')
        else:
            _, full = seoul.read_test_projection(args.iq_root / name / 'rx/native')
            words = full[:3000]
        require(provenance['carrier_sha256'] == old[name]['carrier_sha256'] and
                provenance['gain'] == old[name]['gain'] == GAIN, 'earlier carrier/gain no longer reproduces')
    require(carrier.shape == (len(words)*640,) and eligible.shape == (len(words),)
            and np.isfinite(carrier).all() and not words[:,~VISIBLE].any(), 'invalid carrier')
    provenance.update(carrier_sha256=fingerprint(carrier.astype('<f8',copy=False)), frames=len(words),
                      direct_words_33_sha256=fingerprint(words), direct_columns_22_sha256=fingerprint(words[:,VISIBLE]),
                      carrier_eligible_frames=int(eligible.sum()))
    return words, carrier, eligible, provenance


def timing_control(bands, mode):
    order = np.arange(len(mode))
    rng = np.random.Generator(np.random.PCG64([20261202,1199,93,0]))
    for value in np.unique(mode):
        subset = np.flatnonzero(mode == value)
        order[subset] = rng.permutation(subset)
    delta = bands['diverse'] - bands['prior']
    expected = np.clip(bands['prior'] + delta[order],0,20)
    np.testing.assert_array_equal(bands['shuffled'],expected)
    return dict(shuffle_order_sha256=fingerprint(order.astype('<i8',copy=False)),
                moved_frames=int(np.count_nonzero(order != np.arange(len(order)))))


def render(bands, carrier, eligible):
    wave = a1.fusion.synthesize(bands, carrier, eligible, 0)[0]['normalized']
    raw = wave * GAIN
    require(raw.dtype == np.float64 and np.isfinite(raw).all(), 'invalid floating waveform')
    rounded = np.rint(raw)
    # Registered symmetric PCM16 rails: count raw exceedances before rounding.
    # Also record saturated rounded samples, which can be a different count.
    beyond = int(np.count_nonzero(np.abs(raw)>32767))
    saturated = int(np.count_nonzero(np.abs(rounded)>32767))
    pcm = np.clip(rounded,-32767,32767).astype('<i2')
    buf = BytesIO()
    wavfile.write(buf, RATE, pcm)
    return pcm, dict(bands_sha256=fingerprint(bands), raw_float64_sha256=fingerprint(raw.astype('<f8',copy=False)),
                     wav_sha256=sha256(buf.getvalue()).hexdigest(), pcm_s16le_sha256=fingerprint(pcm),
                     raw_rms_full_scale=float(np.sqrt(np.mean((raw/32768)**2))),
                     peak_raw_pcm_units=float(np.abs(raw).max()), samples=len(pcm),
                     raw_beyond_symmetric_rails=beyond, raw_fraction_beyond_symmetric_rails=beyond/len(pcm),
                     rounded_saturated_samples=saturated, pcm_rail_samples=int((np.abs(pcm.astype(np.int32))==32767).sum()))


def reference(name, work, old, temp):
    if name in NEW:
        folder = work / 'holdouts' / name
        stream = folder / 'speech.192'
        checked(stream,load(folder/'manifest.json')['files']['speech.192'])
        raw = temp / 'authored-stock.pcm'
        subprocess.run([STOCK,'-q','32',stream,raw], capture_output=True, check=True)
        pcm = np.fromfile(raw,'<i2')
    elif name == HYUN:
        path = a1.fusion.CACHE / name / 'clean.pcm'
        checked(path,old[name]['scored_stock_pcm_sha256'])
        pcm = np.fromfile(path,'<i2')
    else:
        pcm = level.stock_seoul_pcm(name, old[name])
        require(fingerprint(pcm) == old[name]['scored_stock_pcm_sha256'],'historical reference changed')
    return pcm


def summarize(rows):
    def comparison(names):
        return {arm:float(np.median([rows[n]['arms'][arm]['estoi'] for n in names])) for arm in ARMS}
    rng = np.random.Generator(np.random.PCG64(20261229))
    draws = rng.integers(0,len(NEW),size=(10000,len(NEW)))
    paired = {}
    for arm in ('prior','familiar','shuffled'):
        delta = np.array([rows[name]['paired_estoi'][arm] for name in NEW])
        bootstrap = np.median(delta[draws],axis=1)
        paired[arm] = dict(median=float(np.median(delta)), improved=int((delta>0).sum()),
                           median_bootstrap_ci95=np.quantile(bootstrap,[.025,.975]).tolist())
    hyun = rows[HYUN]['paired_estoi']
    gates = dict(new_median_gain_vs_prior_at_least_010=paired['prior']['median']>=.010,
                 new_median_gain_vs_familiar_at_least_005=paired['familiar']['median']>=.005,
                 new_six_of_eight_positive_vs_prior=paired['prior']['improved']>=6,
                 new_six_of_eight_positive_vs_familiar=paired['familiar']['improved']>=6,
                 hyun_positive_vs_prior=hyun['prior']>0,hyun_positive_vs_familiar=hyun['familiar']>0,
                 new_diverse_pcm_rms_all_within_6db=all(abs(rows[n]['arms']['diverse']['pcm_rms_difference_db'])<=6 for n in NEW),
                 new_diverse_pre_saturation_all_below_one_percent=all(
                     rows[n]['arms']['diverse']['raw_fraction_beyond_symmetric_rails']<.01 for n in NEW))
    return dict(new_median_estoi=comparison(NEW), new_paired_diverse_gain=paired,
                old_seoul_median_estoi=comparison(ORIGINAL[1:]), hyun_estoi=comparison((HYUN,)),
                old_seoul_paired_medians={a:float(np.median([rows[n]['paired_estoi'][a] for n in ORIGINAL[1:]]))
                                          for a in ('prior','familiar','shuffled')},
                hyun_diverse_reaches_060=rows[HYUN]['arms']['diverse']['estoi']>=.60, gates=gates, passed=all(gates.values()))


def main(args):
    for path, pin in PINS.items():
        checked(path,pin)
    manifest = args.manifest or args.work / 'out/fold-0/predictions.json'
    metadata, spectra = frozen(args.work,manifest)
    params = SimpleNamespace(original_work=CACHE/'intelligibility-training',iq_root=CACHE/'korean-word-wave',
                             carrier_model=CACHE/'partial-speech-rf/model.npz')
    model_pin = load(HERE.parent/'partial-speech-rf/model.json')['model_sha256']
    checked(params.carrier_model, model_pin)
    checked(args.work/'holdouts/manifest.json',HOLDOUTS_SHA)
    holdouts = load(args.work/'holdouts/manifest.json')
    require(tuple(holdouts['speakers']) == NEW, 'registered holdout order changed')
    old = {r['source']:r for r in load(DURATION/'results.json')['sources']}
    calibration = {r['source']:r for r in load(duration.PRIOR/'calibrated-receipt.json')['sources']}
    rows = {}
    with TemporaryDirectory(dir=args.work) as scratch:
        temp = Path(scratch)
        for name in SOURCES:
            words, carrier, eligible, info = inputs(name,args.work,holdouts,old,calibration,params)
            # Verify the trainer's representation of the same IQ-only word grid.
            require(metadata[name]['direct_words_sha256'] == info['direct_columns_22_sha256'],
                    'frozen predictions came from different received columns for '+name)
            bands = spectra[name]
            info.update(timing_control(bands,words[:,0]))
            info['bands_file_sha256'] = metadata[name]['file_sha256']
            info['arms'] = {}
            for arm in ARMS:
                pcm, record = render(bands[arm],carrier,eligible)
                if name in ORIGINAL and arm == 'prior':
                    earlier = old[name]['arms']['candidate']
                    for key in ('raw_float64_sha256','wav_sha256','pcm_s16le_sha256'):
                        require(record[key] == earlier[key], f'previous waveform changed on {name}: {key}')
                    require(record['bands_sha256'] == earlier['predicted_bands_sha256'],'previous spectrum changed')
                pcm.tofile(temp/(name+'-'+arm+'.pcm'))
                info['arms'][arm] = record
            rows[name] = info
            print('Rendered four frozen waveforms', name,flush=True)

        # Only after all 52 time-domain estimates exist do we access the stock scoring references.
        for ordinal,name in enumerate(SOURCES):
            ref = reference(name,args.work,old,temp)
            row = rows[name]
            require(ref.shape == (row['frames']*640,) and ref.dtype == np.int16,'reference duration or format mismatch')
            row['reference_pcm_s16le_sha256'] = fingerprint(ref)
            seed = (20261206 if name == HYUN else
                    20261202 + (seoul.SPEAKERS.index(name) if name in ORIGINAL else ordinal))
            row['estoi_seed'] = seed
            for arm in ARMS:
                pcm = np.fromfile(temp/(name+'-'+arm+'.pcm'),'<i2')
                record = row['arms'][arm]
                require(fingerprint(pcm) == record['pcm_s16le_sha256'],'prospective waveform changed')
                m = level.metrics(pcm,ref,seed)
                record.update(estoi=m['estoi'], pcm_rms_full_scale=m['rms_full_scale'],
                              pcm_rms_difference_db=m['rms_difference_db'], raw_rms_difference_db=float(
                                  20*np.log10(record['raw_rms_full_scale']/m['reference_rms_full_scale'])))
                row['reference_rms_full_scale'] = m['reference_rms_full_scale']
                if name in ORIGINAL and arm == 'prior':
                    require(abs(m['estoi'] - old[name]['arms']['candidate']['pcm16_estoi']) <= 1e-10,
                            f'earlier waveform score failed to reproduce on {name}')
            row['paired_estoi'] = {a:row['arms']['diverse']['estoi']-row['arms'][a]['estoi'] for a in ('prior','familiar','shuffled')}
            print('Scored',name,{a:round(row['arms'][a]['estoi'],5) for a in ARMS},flush=True)
    result = dict(protocol_sha256=PROTOCOL, scorer_sha256=digest(Path(__file__)), predictions_manifest_sha256=digest(manifest),
                  prior_results_sha256=PINS[DURATION/'results.json'], holdout_manifest_sha256=HOLDOUTS_SHA,
                  decoder_sha256=PINS[STOCK], carrier_model_sha256=model_pin, fold=0, gain=GAIN, sample_rate_hz=RATE,
                  rails='Raw float before rounding: |x| > 32767. Delivered S16LE: round to nearest even, clip to ±32767.',
                  bootstrap='Paired interviewee resampling, median, 10000 draws, PCG64(20261229), percentile interval.',
                  sources=rows, summary=summarize(rows))
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--manifest',type=Path)
    with threadpool_limits(limits=1):
        main(p.parse_args())
