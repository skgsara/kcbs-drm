"""Compare sealed signed half-hop waveforms at the published archive and radio clocks."""
import argparse
import hashlib
import json
from math import gcd
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ART = HERE.parent
DIRECT = ART.parents[1]
ROOT = DIRECT.parents[2]
FIELD = ROOT/'work/dec02-spectrum'
STUDY = FIELD/'music-artist-diversity'
WORK = STUDY/'half-hop'
REFS = WORK/'offline-references'
SOLO = DIRECT/'music-pitch/period-trajectory/pcm-fingerprints/solo'
A1 = DIRECT/'on-air-music-quality'
ERASURE = ART/'performance-erasure'
PROTO = '1e9813d338c50125c9dc452ff4cad4c910e1f1354925085248ad174961fb5041'
ARMS = ('baseline', 'corrected', 'renderer', 'shuffle')
WINDOW = np.hanning(640).astype('f4')
SEED = 2026120325
DRAWS = 2000


def read(path):
    return json.loads(path.read_bytes())


def checked(path, pin=None):
    with path.open('rb') as stream:
        value = hashlib.file_digest(stream, 'sha256').hexdigest()
    if pin is not None and value != pin:
        raise ValueError(f'{path}: {value} != {pin}')
    return value


def raw(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n')


def active(x):
    return np.mean(x.reshape(-1, 640).astype(float)**2, axis=1) > (32768*.001)**2


def levels(x):
    return 20*np.log10(1+abs(np.fft.rfft(x.reshape(-1, 640).astype('f4')*WINDOW, axis=1)[:, 1:160]))


def bootstrap(delta, observed):
    """Draw paired eligible words, then whole chronological blocks preserving their unequal denominators."""
    diff = delta[:, observed].astype(float)
    n = diff.shape[1]
    rng = np.random.default_rng(SEED)
    frames = []
    for offset in range(0, DRAWS, 50):
        choice = rng.integers(n, size=(min(50, DRAWS-offset), n))
        frames.append(diff[:, choice].mean(axis=2))
    # Keep empty RF-gap seconds on the chronological clock. Draws with zero selected data are excluded.
    samples = np.where(observed[None, :], delta, 0).astype(float)
    starts = np.arange(0, len(observed), 50)
    bins = np.add.reduceat(samples, starts, axis=1)
    sizes = np.add.reduceat(observed.astype(int), starts)
    picked = np.random.default_rng(SEED).integers(len(starts), size=(DRAWS, len(starts)))
    den = sizes[picked].sum(axis=1)
    block = bins[:, picked].sum(axis=2)[:, den>0]/den[den>0]
    return np.quantile(np.concatenate(frames, axis=1), [.025,.975], axis=1).T, np.quantile(block, [.025,.975], axis=1).T


def compare(waves, truth, mask, gain=1., origin=0, do_bootstrap=True):
    target = (truth.astype(float)*gain).reshape(-1, 640)
    ref = levels(target)
    metric, full = {}, {}
    assert mask.shape == (len(target),) and mask.any()
    for arm, y in waves.items():
        assert y.shape == target.shape and y.dtype == np.int16
        residual = levels(y)-ref
        full[arm] = np.sqrt(np.mean(residual**2, axis=1))
        shape = residual-residual.mean(axis=1, keepdims=True)
        power = np.mean(y[mask].astype(float)**2)
        metric[arm] = dict(full_db=float(full[arm][mask].mean()), centered_db=float(np.sqrt((shape[mask]**2).mean(1)).mean()),
                  relative_level_db=float(10*np.log10(power/np.mean(target[mask]**2))) if power else None,
                  signed_rail_samples=int(np.isin(y, [-32768,32767]).sum()), signed_pcm_sha256=raw(y))
    row = dict(words=len(mask), active=int(mask.sum()), relative_first_word=origin, reference_gain=gain,
               scored_reference_sha256=raw(target.astype('<f8')), active_mask_sha256=raw(mask), arms=metric)
    if do_bootstrap:
        controls = ('baseline', 'renderer', 'shuffle')
        delta = np.stack([full[k]-full['corrected'] for k in controls])
        by_frame, by_second = bootstrap(delta, mask)
        row['corrected_gain_over'] = {k:dict(full_db=float(delta[i,mask].astype(float).mean()),
                    frame_bootstrap95=by_frame[i].tolist(), second_block_bootstrap95=by_second[i].tolist())
                    for i,k in enumerate(controls)}
    return row


def history():
    REFS.mkdir(parents=True, exist_ok=True)
    path = REFS/'historical.npy'
    if not path.exists():
        code = """import numpy as np,sys
from evaluate import reference
ids,_,pcm,_,_,_=reference()
assert np.array_equal(ids[260:860],np.arange(2631293400,2631294000))
np.save(sys.argv[1],pcm.reshape(-1,640)[260:860])"""
        subprocess.run([sys.executable, '-B', '-c', code, path], cwd=A1, check=True)
    pcm = np.load(path, allow_pickle=False)
    assert pcm.shape == (600,640) and raw(pcm) == '118ed4487ae3dc446ae54587c17c3c4b7f4c6be544d7ae14cb15f133189b994b'
    return pcm


def studio_master(label):
    if label in ('primary','second'):
        path = FIELD/'music-period-trajectory/performance/track01.flac'
    else:
        stamp = '170940' if label == 'duet' else '173139'
        path = FIELD/f'nov19-received-period/reference/{stamp}-audio.wav'
    if label == 'solo':
        old = read(SOLO/'quality/results.json')
        pin = old['archive_wav']
        gain = old['levels']['gain_used']
        start = old['first_comparison_sample']
        count = old['stock_frames']
        stream, decoded = old['stock_g192'], old['stock_intact_pcm_sha256']
    else:
        old = read(ERASURE/f'{label}.json')
        pin, gain, start = old['reference_sha256'], old['common_gain'], old['first_reference_sample']
        count, stream, decoded = old['stock_history_words'], old['stock_g192_sha256'], old['stock_decoded_sha256']
    checked(path, pin)
    data, rate = sf.read(path, always_2d=True)
    f = gcd(rate,32000)
    master = resample_poly(data.mean(1), 32000//f, rate//f)[:count*640]*32768
    signed = np.rint(master*gain).astype('<i2')
    # Cache and verify the exact past full-history stock decoder outputs, including their original delay settings.
    REFS.mkdir(parents=True, exist_ok=True)
    cache = REFS/f'{label}-stock.npy'
    if not cache.exists():
        codec = ROOT/'work/evs_gcc_independent'
        with TemporaryDirectory() as td:
            d = Path(td)
            signed.tofile(d/'source.pcm')
            subprocess.run([codec/'EVS_cod','-q','-max_band','SWB','13200','32',d/'source.pcm',d/'song.g192'],
                           capture_output=True, check=True)
            checked(d/'song.g192', stream)
            subprocess.run([codec/'EVS_dec','-q','32',d/'song.g192',d/'out.pcm'], capture_output=True, check=True)
            pcm = np.fromfile(d/'out.pcm', '<i2')
        assert len(pcm)==count*640 and raw(pcm)==decoded
        np.save(cache, pcm)
    stock = np.load(cache, allow_pickle=False)
    assert raw(stock)==decoded and len(stock)==count*640
    return old, master, signed, stock, start, gain


def fma_cases():
    for row in read(STUDY/'stock/stock.json')['sources']:
        if row['role']=='test':
            name = f"fma-{row['track_id']:06d}"
            path = STUDY/'stock'/f"{row['track_id']:06d}.npz"
            checked(path, row['track_sha256'])
            with np.load(path, allow_pickle=False) as z:
                yield name, z['stock'].reshape(-1,640)


def solo_native():
    """Previously sealed full primary native waveform and gaps, held fixed for all solo arms."""
    seal = read(SOLO/'queries.json')
    published = SOLO/'mothers-voice-native-0-110s.flac'
    checked(published, seal['panels']['primary']['flac_sha256'])
    pcm, rate = sf.read(published, dtype='int16')
    assert rate == 32000 and raw(pcm) == seal['panels']['primary']['signed_pcm_sha256']
    path = FIELD/'music-period-trajectory/pcm-fingerprints/solo/queries.npz'
    checked(path, seal['all_queries'])
    with np.load(path, allow_pickle=False) as z:
        received = ~z['gap-primary']
    assert received.shape == (5500,) and received.sum() == 5054
    return pcm.reshape(-1,640), received


def established():
    led = read(ART/'bass/forecast.json')['forecasts']
    old = {}
    for name, row in led.items():
        if name.startswith('fma-') or name in ('3205','6140'):
            path = STUDY/'bass-forecast'/row['file']
            checked(path, row['sha256'])
            with np.load(path, allow_pickle=False) as z:
                old[name] = z['augmented_bass'].reshape(-1,640)
    path = STUDY/'temporal/within-band/duet.npz'
    checked(path, read(ART/'temporal-spectrum/within-band/forecasts.json')['forecasts']['duet']['sha256'])
    with np.load(path, allow_pickle=False) as z:
        old['duet'] = z['baseline'].reshape(-1,640)
    old['solo'] = solo_native()[0]
    return old


def baseline_replay():
    old = established()
    known = read(ART/'bass/results.json')
    snd = {}
    for name, truth in fma_cases():
        r = compare({'baseline':old[name]},truth,active(truth),do_bootstrap=False)
        snd[name] = r['arms']['baseline']['full_db']
        want = known['fma'][name]['arms']['augmented_bass']['full_db']
        assert abs(snd[name]-want) < .001
    radio = {}
    a1 = history()
    row = compare({'baseline':old['3205'][120:720]}, a1, active(a1), do_bootstrap=False)
    radio['historical'] = row['arms']['baseline']['full_db']
    assert abs(radio['historical']-known['radio']['historic']['arms']['augmented_bass']['full_db']) < .001
    solo, received = solo_native()
    for label in ('primary','second','duet','solo'):
        prior, master, signed, stock, p, gain = studio_master(label)
        if label == 'solo':
            waves = solo
            n = 5500
            ref = signed[p:p+n*640]
            gain=1.
            want = prior['panels']['primary-received']['comparisons']['listener_vs_master']['full_db']
            want_stock = prior['panels']['primary-received']['comparisons']['listener_vs_intact_stock']['full_db']
            mask = received
        elif label == 'duet':
            waves = old['duet']
            n = 300
            ref = master[p:p+n*640]
            want = read(ART/'temporal-spectrum/within-band/results.json')['duet']['43.96']['arms']['baseline']['full_db']
            want_stock = prior['by_offset']['0']['estimated_vs_stock']['full_db']
            mask = np.ones(n, bool)
        else:
            lo = 120 if label=='primary' else 720
            waves=old['3205'][lo:lo+600]
            n=600
            ref=master[p:p+n*640]
            want=known['radio'][label]['arms']['augmented_bass']['full_db']
            want_stock=prior['by_offset']['0']['estimated_vs_stock']['full_db']
            mask=np.ones(n,bool)
        current = compare({'baseline':waves}, ref, active(ref)&mask, gain, do_bootstrap=False)['arms']['baseline']['full_db']
        intact=stock[p:p+n*640]
        good = compare({'baseline':waves}, intact, active(intact)&mask, do_bootstrap=False)['arms']['baseline']['full_db']
        if not(abs(current-want)<.001 and abs(good-want_stock)<.001):
            raise ValueError(f'{label} baseline mismatch: {current}, {good} vs {want}, {want_stock}')
        radio[label] = dict(master=current, intact=good)
    return dict(fma=snd, radio=radio)


def sealed():
    path = WORK/'forecasts/forecasts.json'
    manifest = read(path)
    roster = manifest['forecasts']
    artists = {k for k in read(ART/'bass/forecast.json')['forecasts'] if k.startswith('fma-')}
    assert len(artists)==16 and set(roster)==artists|{'3205','6140','duet','solo'}
    waves,first = {},{}
    for key,row in roster.items():
        src = path.parent/row['file']
        checked(src,row['sha256'])
        with np.load(src,allow_pickle=False) as z:
            w = {arm:z[arm] for arm in ARMS}
            start,n = int(row['first_native_word']),int(row['words'])
            observed = z['received'].astype(bool)
            assert observed.shape==(n,)
            assert all(y.shape==(n,640) and y.dtype==np.int16 and not y[~observed].any() for y in w.values())
            np.testing.assert_array_equal(z['coordinates'],np.arange(start,start+n))
            assert z['model_hash'].item()==manifest['model_sha256']
            if key=='solo':
                assert start==2597316300 and n==5500
                np.testing.assert_array_equal(observed,solo_native()[1])
            elif key=='duet':
                assert start<=2597253360 and start+n>=2597253660
            elif key in ('3205','6140'):
                assert start==2631293280 and n>=1320 and observed[:1320].all()
            else:
                assert observed.all()
        waves[key],first[key] = w,start
    for arm in ARMS:
        np.testing.assert_array_equal(waves['3205'][arm][:1320],waves['6140'][arm][:1320])
    return path,manifest,waves,first


def sliced(waves,first,n):
    return {arm:y[first:first+n] for arm,y in waves.items()}


def quality(waves,target,mask,origin,threshold):
    report = compare(waves,target,active(target)&mask,origin=origin)
    report['threshold_25_percent'] = threshold
    report['reaches_25_percent'] = {arm:v['full_db']<=threshold for arm,v in report['arms'].items()}
    return report


def performances(waves,first):
    radio = {}
    a1 = history()
    for k in ('3205','6140'):
        radio['historical-'+k] = compare(sliced(waves[k],120,600),a1,active(a1),origin=120)
    for label in ('primary','second','duet','solo'):
        prior,master,signed,stock,index,gain = studio_master(label)
        if label=='solo':
            _,obs = solo_native()
            for panel,lo,n in [('primary',0,5500),('first-half',0,2750),('second-half',2750,2750)]:
                w = sliced(waves['solo'],lo,n)
                seg = slice(index+lo*640,index+(lo+n)*640)
                for maskname,mask in [('all',np.ones(n,bool)),('received',obs[lo:lo+n])]:
                    kind = panel+'-'+maskname
                    lim = prior['panels'][kind]['threshold_25_db']
                    m = compare(w,signed[seg],active(signed[seg])&mask,origin=lo)
                    v = quality(w,stock[seg],mask,lo,lim)
                    radio['solo-'+kind] = dict(master=m,intact_stock=v,master_gain=gain)
            continue
        if label=='duet':
            source,lo,n = 'duet',2597253360-first['duet'],300
        else:
            source,lo,n = '3205',120 if label=='primary' else 720,600
        w = sliced(waves[source],lo,n)
        for shift in ([-640,0,640] if label=='duet' else [0]):
            seg = slice(index+shift,index+shift+n*640)
            t,g = master[seg],stock[seg]
            lim = prior['by_offset'][str(shift)]['curve']['25']['mean']
            m = compare(w,t,active(t),gain,lo)
            m['unity_gain_sensitivity'] = compare(w,t,active(t),1.,lo,False)['arms']
            v = quality(w,g,np.ones(n,bool),lo,lim)
            title = 'duet'+(f'{shift:+d}' if shift else '') if label=='duet' else 'cd-'+label
            radio[title] = dict(master=m,intact_stock=v)
    return radio


def score():
    checked(HERE/'score-protocol.md',PROTO)
    path,manifest,waves,first = sealed()
    identity = {}
    for name,known in established().items():
        i = 2597253360-first[name] if name=='duet' else 0
        full = waves[name]['baseline'][i:i+len(known)]
        np.testing.assert_array_equal(full,known)
        identity[name] = dict(identical=True,prior=raw(known),current=raw(full))
    radio = performances(waves,first)
    fma = {k:compare(waves[k],v,active(v)) for k,v in fma_cases()}
    controls = ('baseline','renderer','shuffle')
    df = np.array([[r['corrected_gain_over'][k]['full_db'] for k in controls] for r in fma.values()])
    idx = np.random.default_rng(SEED).integers(len(df),size=(DRAWS,len(df)))
    boot = np.median(df[idx],axis=1)
    artist = {k:dict(median_gain=float(np.median(df[:,i])),improving=int((df[:,i]>0).sum()),
                     artist_bootstrap95=np.quantile(boot[:,i],[.025,.975]).tolist()) for i,k in enumerate(controls)}
    a1 = radio['historical-3205']['corrected_gain_over']
    def gain(r):
        return r['corrected_gain_over']['baseline']['full_db']
    gates = dict(historical_A1=a1['baseline']['full_db']>0,cd_primary=gain(radio['cd-primary']['master'])>0,
                 cd_second=gain(radio['cd-second']['master'])>0,fma16_median=artist['baseline']['median_gain']>=.10,
                 fma16_count=artist['baseline']['improving']>=10)
    positional = {k:a1[k]['full_db']>0 and artist[k]['median_gain']>0 for k in ('renderer','shuffle')}
    out = dict(protocol_sha256=PROTO,model_sha256=manifest['model_sha256'],forecast_sha256=checked(path),
               scorer_sha256=checked(Path(__file__)),baseline_identity=identity,prior_baseline_replay=baseline_replay(),
               radio=radio,fma=fma,artist_summary=artist,required_gates=gates,passes_required=all(gates.values()),
               positional_controls=positional,passes_required_and_controls=all(gates.values()) and all(positional.values()),
               stronger_historical_point_10=a1['baseline']['full_db']>=.10,duet_positive=gain(radio['duet']['master'])>0,
               solo_received_positive=gain(radio['solo-primary-received']['master'])>0)
    save(HERE/'waveform-scores.json',out)
    print(json.dumps(gates,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['baseline','score'])
    if parser.parse_args().action=='baseline':
        print(json.dumps(baseline_replay(),indent=2))
    else:
        score()
