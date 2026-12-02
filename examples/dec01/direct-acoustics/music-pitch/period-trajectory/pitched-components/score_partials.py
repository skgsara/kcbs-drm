"""Measure upper spectral peaks and signed spectrum errors after a complete forecast seal."""
import argparse
from hashlib import file_digest, sha256
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
ROOT = PARENT.parents[4]
WORK = ROOT / 'work/dec02-spectrum/music-period-trajectory'
PROTO = 'eb9c314788b6447d30d71c2fa8b0f4aa19dee2fc09477d8656f2b3e7521e2311'
PRIOR = PARENT / 'bass-synthesis'
ARMS = ('base', 'candidate', 'shifted')
MONTAGES = ('mixed-a', 'mixed-b', 'fresh-a', 'fresh-b')
RADIO = ('3205-main', '6140-main', '3205-next', '6140-next')
HOP, RATE = 640, 32000
BINS = np.fft.rfftfreq(6400, 1/RATE)
UPPER = (BINS >= 350) & (BINS < 2000)
GAIN_BAND = (BINS >= 2500) & (BINS < 5000)
ORDERS = list(permutations(range(3)))


def sha(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def checked(path, pin):
    if sha(path) != pin:
        raise ValueError(f'Unexpected resource checksum: {path}')
    return path


def read(path):
    return json.loads(path.read_bytes())


def raw(v):
    return sha256(np.ascontiguousarray(v).tobytes()).hexdigest()


def active(pcm):
    y = np.asarray(pcm, dtype=np.float64).reshape(-1, HOP)
    return np.mean(y * y, axis=1) > (32768 * 10 ** (-60 / 20)) ** 2


def full_distance(wave, target, use):
    """Published native 20 ms 50–<8000 Hz metric; retain the original float32 FFT convention."""
    win = np.hanning(HOP).astype('f4')
    def db(y):
        y = np.asarray(y, dtype='f4').reshape(-1, HOP)[use]
        return 20 * np.log10(1 + np.abs(np.fft.rfft(y * win, axis=1))[:, 1:160])
    return float(np.sqrt(np.mean((db(wave) - db(target)) ** 2, axis=1)).mean())


def peak_counts(target_hz, got_hz):
    """Select each peak at most once by maximizing over the 3! assignments including empty slots."""
    assert target_hz.shape == got_hz.shape and target_hz.shape[1] == 3
    ref_valid, out_valid = target_hz > 0, got_hz > 0
    reference = 1200 * np.log2(np.maximum(target_hz, 1))
    actual = 1200 * np.log2(np.maximum(got_hz, 1))
    m = np.zeros(len(reference), dtype=np.int64)
    for order in ORDERS:
        use = ref_valid & out_valid[:, order]
        acceptable = np.abs(reference - actual[:, order]) <= 50
        m = np.maximum(m, np.sum(use & acceptable, axis=1))
    truth_n, est_n = ref_valid.sum(axis=1), out_valid.sum(axis=1)
    top_count = ref_valid[:, 0]
    top_hit = top_count & out_valid[:, 0] & (np.abs(reference[:, 0] - actual[:, 0]) <= 50)
    cells = np.column_stack((m, truth_n, est_n, top_count, top_hit))
    return cells


def aggregate(cells):
    matched, ntruth, nout, strongest_n, strongest_hit = map(int, cells.sum(axis=0))
    return dict(f1=2 * matched / (ntruth + nout) if ntruth + nout else 0.,
                precision=matched/nout if nout else 0., recall=matched/ntruth if ntruth else 0.,
                matches=matched, reference_count=ntruth, output_count=nout,
                false_positive=nout-matched, missed=ntruth-matched,
                strongest_correct=strongest_hit, strongest_denominator=strongest_n,
                strongest_accuracy=strongest_hit/strongest_n if strongest_n else 0.)


def bootstrap(stats):
    """Paired 1-second nonoverlapping source-block bootstrap of micro F1 contrasts."""
    names = ('base', 'shifted')
    n = len(stats['candidate'])
    chunks = np.arange(0, n, 50)
    sums = {k: np.add.reduceat(v, chunks, axis=0) for k, v in stats.items()}
    rng = np.random.default_rng(2026120426)
    sample = rng.integers(0, len(chunks), (4000, len(chunks)))
    def ratios(v):
        totals = v[sample].sum(axis=1)
        a, den = 2 * totals[:, 0], totals[:, 1] + totals[:, 2]
        return np.divide(a, den, out=np.zeros(len(a)), where=den>0)
    candidate = ratios(sums['candidate'])
    return {name: np.quantile(candidate-ratios(sums[name]), [.025,.975]).tolist() for name in names}


def measure(waves, target, stock=None, cd=False):
    """Score 32 kHz mono signals on the native PCM16 amplitude scale, with fixed sample alignment."""
    from partials import peaks, spectrum

    target = np.asarray(target)
    if target.ndim != 1 or len(target) % HOP or set(waves) != set(ARMS):
        raise ValueError('Expected complete 20 ms words and all three treatment arms')
    active_ref = active(target)
    if not active_ref.any():
        raise ValueError('No active target words')
    if stock is not None:
        stock = np.asarray(stock).reshape(-1)
        if stock.shape != target.shape:
            raise ValueError('Stock and comparison clocks differ')
        active_stock = active(stock)
    else:
        active_stock = None
    for y in waves.values():
        if y.ndim != 1 or y.dtype != np.int16 or y.shape != target.shape:
            raise ValueError('Expected the complete signed forecast WAV samples')
    rs = abs(spectrum(target))
    if rs.shape != (len(target)//HOP, len(BINS)):
        raise ValueError('Wrong spectral window clock')
    gain = 1.
    if cd:
        base = abs(spectrum(waves['base']))
        gain = float(np.sqrt(np.sum(base[:, GAIN_BAND]**2) / np.sum(rs[:, GAIN_BAND]**2)))
        del base
    target_db = 20 * np.log10(1 + gain * rs[active_ref][:, UPPER])
    del rs
    hz, _ = peaks(target)
    arms, per_word = {}, {}
    for name, y in waves.items():
        estimated, _ = peaks(y)
        cells = peak_counts(hz, estimated)
        cells[~active_ref] = 0
        per_word[name] = cells
        ys = np.abs(spectrum(y))
        diff = 20 * np.log10(1 + ys[active_ref][:, UPPER]) - target_db
        del ys
        arms[name] = dict(peaks=aggregate(cells),
                          upper_lsd_db=float(np.sqrt(np.mean(diff ** 2, axis=1)).mean()),
                          full_reference_lsd_db=full_distance(y, target * gain, active_ref),
                          full_stock_lsd_db=full_distance(y, stock, active_stock) if stock is not None else None,
                          rail_samples=int(np.sum((y == 32767) | (y == -32768))))
    return dict(words=len(target)//HOP, active_words=int(active_ref.sum()),
                active_stock_words=int(active_stock.sum()) if active_stock is not None else None,
                common_reference_gain=gain, arms=arms,
                paired_block_bootstrap_95_candidate_minus=bootstrap(per_word))


def forecasts(folder, pin):
    seal=read(checked(folder/'seal.json',pin))
    records=seal['sources']
    assert seal['protocol_sha256']==PROTO and len(records)==24
    names=set(records)
    fma=names-set(MONTAGES)-set(RADIO)
    roster = read(checked(ROOT/'work/dec02-spectrum/music-artist-diversity/registry.json',
                          'e1610e77870947d1186747adceefcb707212569d96c7d2006ce68cf95e2a1ce4'))['registry']
    expected_fma = {f"fma-{r['track_id']:06d}" for r in roster if r['role'] == 'test'}
    assert len(expected_fma) == 16 and fma == expected_fma
    waves={}
    for k,r in records.items():
        with np.load(checked(folder/r['file'],r['sha256']),allow_pickle=False) as z:
            assert set(ARMS)<=set(z.files)
            arm={a:z[a] for a in ARMS}
        length=len(arm['base'])
        assert length>0 and length%HOP==0
        for a,y in arm.items():
            if y.dtype!=np.int16 or y.shape!=(length,) or raw(y)!=r['pcm_sha256'][a]:
                raise ValueError(f'Wrong signed waveform for {k}/{a}')
        if k not in fma:
            waves[k]=arm
    for a,b in [('mixed-a','mixed-b'),('fresh-a','fresh-b'),('3205-main','6140-main'),('3205-next','6140-next')]:
        for k in ARMS:
            np.testing.assert_array_equal(waves[a][k],waves[b][k])
    if raw(waves['3205-main']['base'])!='d1f3ad446a062b8fbf769236c7fbbdbaa89131ed3163a6d9ce30b47047c7a786':
        raise ValueError('Primary baseline differs from released bass mixture')
    return waves,seal


def main(folder, pin, output):
    checked(HERE/'protocol.md',PROTO)
    waves,seal=forecasts(folder,pin)
    # All 24 signed forecast archives and the four matched A/B pairs were
    # exhaustively checked before any held-out stock/CD loader can be imported.
    sys.path.insert(0,str(PRIOR))
    import score_bass as previous
    from compare_cd import read_mono
    from partials import __file__ as peak_source

    j=read(PRIOR/'results.json')
    authored_a,authored_b=previous.read_stock()
    scored={}
    for name,stock,cuts in [('mixed-a',authored_a,previous.prior.MIXED_CUTS),
                            ('fresh-a',authored_b,previous.prior.FRESH_CUTS)]:
        for key,(lo,hi) in cuts.items():
            src={k:v[lo*HOP:hi*HOP] for k,v in waves[name].items()}
            reference=stock[lo:hi].ravel()
            scored[key]=measure(src, reference, stock=reference)
            earlier=j['scores'][key]['arms']['candidate']['full_stock_lsd_db']
            assert abs(scored[key]['arms']['base']['full_stock_lsd_db']-earlier)<1e-5
    historic=previous.history()
    assert raw(historic)==j['stock_12s_sha256']
    cd,_=read_mono(WORK/'performance/track01.flac')
    first=j['cd_excerpt_first_sample_32k']
    assert first==4072102
    radios={}
    for key,start,count,label in [('main',first,600,historic),('next',first+650*HOP,500,None)]:
        target=cd[start:start+count*HOP]
        if key=='main':
            assert raw(target)==j['cd_excerpt_sha256']
        m=measure(waves['3205-'+key],target,stock=label,cd=True)
        m.update(cd_start_sample_32k=start,reference_sha256=raw(target))
        radios[key]=m
    baseline=radios['main']['arms']['base']['full_stock_lsd_db']
    assert abs(baseline-9.614216804504395)<1e-5
    def delta(row,name,metric):
        a=row['arms']
        return (a['candidate']['peaks']['f1']-a[name]['peaks']['f1'] if metric=='f1'
                else a['candidate'][metric]-a[name][metric])
    paired={arm:{m:float(np.median([delta(v,arm,m) for v in scored.values()]))
                 for m in ('f1','upper_lsd_db','full_stock_lsd_db')} for arm in ('base','shifted')}
    rng=np.random.default_rng(2026120427)
    ids=rng.integers(0,len(scored),size=(10000,len(scored)))
    intervals={}
    for arm in ('base','shifted'):
        x=np.asarray([delta(v,arm,'f1') for v in scored.values()])
        intervals[arm]=np.quantile(np.median(x[ids],axis=1),[.025,.975]).tolist()
    gates=dict(authored_f1_vs_base=paired['base']['f1']>=.025,
               authored_f1_vs_shift=paired['shifted']['f1']>0,
               primary_stock_full=delta(radios['main'],'base','full_stock_lsd_db')<=.10,
               authored_stock_full=paired['base']['full_stock_lsd_db']<=.10)
    for k,v in radios.items():
        gates[k+'_f1_vs_base']=delta(v,'base','f1')>=.025
        gates[k+'_f1_vs_shift']=delta(v,'shifted','f1')>0
    receipt=dict(protocol_sha256=PROTO,forecast_sha256=pin,model_sha256=seal['model_sha256'],
                 measure_sha256=sha(Path(__file__)),published_peak_extraction_sha256=sha(Path(peak_source)),
                 historical_primary_sha256=raw(historic),stock_reader_sha256=sha(Path(previous.__file__)),
                 prior_base_reference_sha256=sha(PRIOR/'results.json'),previous_base_reproduced=True,
                 named_sources=scored,radio=radios,median_authored_candidate_minus=paired,
                 paired_authored_median_f1_bootstrap_95=intervals,eight_and_broadcast_gates=gates,
                 passes_eight_and_broadcast=all(gates.values()))
    with output.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False);f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecast',type=Path);p.add_argument('sha256');p.add_argument('output',type=Path)
    args=p.parse_args()
    main(args.forecast,args.sha256,args.output)
