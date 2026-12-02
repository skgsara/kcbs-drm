"""Compare frozen neighbouring-band listening forecasts against held stock and AM."""
import sys
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.fft import dct
from scipy.io import wavfile
from scipy.signal import resample_poly
import soundfile as sf

from forecast import ARMS, HERE, WORK, PROTOCOL, h, digest

sys.path.insert(0,str(h.STUDIES/'simulcast-validation/extended'))
from check_pcm import waveform_quality

AM = 'c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
SEAL = '5379e40d4bf7cc54b6d4ba22ea6cf7e0033fa1a2dfb018b3991ff7bc63abdf62'


def band(core):
    return dct(core,type=4,norm='ortho',axis=1)[:,96:112].copy()


def measures(x,y):
    xx,yy = np.linalg.norm(x,axis=1),np.linalg.norm(y,axis=1)
    keep = (xx>0)&(yy>0)
    if not keep.any():
        return dict(words=len(x))
    # Hellinger distance between the two 16-bin normalized band-power spectra.
    mag = np.mean(np.sum((abs(x[keep])/xx[keep,None]-abs(y[keep])/yy[keep,None])**2,axis=1)/2.)
    power = np.sum(y**2)
    return dict(words=len(x),nonzero_magnitude_pairs=int(keep.sum()), normalized_magnitude_error=float(mag),
                band_nmse=float(np.sum((x-y)**2)/power),
                signed_cosine=float(np.sum(x*y)/(np.linalg.norm(x)*np.linalg.norm(y))))


def waves(meta):
    _,base = wavfile.read(h.pinned(meta['source']))
    yield 'source',base
    with np.load(WORK/meta['file']) as z:
        rows = z['rows']
        for arm in ARMS:
            pcm = base.copy()
            pcm.reshape(-1,640)[rows] = z[arm]
            yield arm,pcm


def authored(meta):
    with np.load(WORK/meta['file']) as z:
        rows = z['rows']
    stock = np.fromfile(h.pinned(meta['stock']),'<i2')
    target = band(h.core(stock)[rows])
    report = {}
    for arm,wave in waves(meta):
        if arm!='source' and not len(rows):
            report[arm] = report['source']
            continue
        assert len(stock)==len(wave)
        np.random.seed(20261202)
        score = float(stoi(stock.astype(float),wave.astype(float),32000,extended=True))
        report[arm] = dict(estoi=score,**measures(band(h.core(wave)[rows]),target))
    return report


def radio(meta):
    path = h.check(h.ROOT/'work/dec02-spectrum/simulcast-validation/comparison/6100.wav',AM)
    am, rate = sf.read(path)
    assert am.ndim==1 and rate==12000
    ref = resample_poly(am,16,15)*32768
    with np.load(WORK/meta['file']) as z:
        rows = z['rows']
    windows = {'57-76':{},'95-114':{}}
    for arm,wave in waves(meta):
        spec = band(h.core(wave)[rows])
        for a,b in ((57,76),(95,114)):
            selected = (rows>=50*a)&(rows<50*b)
            times = rows[selected]*256-round(5.26*12800)-326
            x = spec[selected]
            r = {}
            for label,shift in (('fixed',0),('late',64000)):
                target = band(ref[times[:,None]+shift+np.arange(256)])
                r[label] = measures(x,target)
            passage = wave[32000*a:32000*b]
            r['waveform'] = waveform_quality(passage,am,50*a,0,-326)
            windows[f'{a}-{b}'][arm] = r
            if arm=='matched':
                wavfile.write(HERE/f'nov28-{a}-{b}.wav',32000,passage)
    return windows


def run():
    seal = h.get(h.check(HERE/'sealed.json',SEAL))
    assert seal['forecast_sha256']==digest(HERE/'forecast.py') and digest(HERE/'protocol.md')==PROTOCOL
    for meta in seal['sources'].values():
        assert meta['patch_sha256']==digest(WORK/meta['file'])
    held = {n:authored(m) for n,m in seal['sources'].items() if n!='nov28'}
    am = radio(seal['sources']['nov28'])
    good = {n:r for n,r in held.items() if r['matched']['words']>=25}
    winners = [n for n,r in good.items() if all(r['matched']['normalized_magnitude_error']<r[c]['normalized_magnitude_error']
                                               for c in ('source','context','rotated'))]
    median = {metric:float(np.median([r['matched'][metric]-r['source'][metric] for r in good.values()]))
              for metric in ('estoi','normalized_magnitude_error','band_nmse','signed_cosine')}
    comparable = all(v['matched']['waveform']['fixed']>v[c]['waveform']['fixed'] for v in am.values()
                     for c in ('source','rotated','context'))
    mean_gain = float(np.mean([v['matched']['waveform']['fixed']-v['source']['waveform']['fixed'] for v in am.values()]))
    clipped = sum(m['clipping']['matched'] for m in seal['sources'].values())
    result = dict(protocol_sha256=PROTOCOL,seal_sha256=SEAL,score_sha256=digest(Path(__file__)),am_sha256=AM,
                  authored=held,windows=am,eligible_sources=sorted(good),magnitude_winners=winners,median_deltas=median,
                  matched_clipped=clipped,mean_air_estoi_gain=mean_gain,both_air_estoi_win=comparable,
                  transferable_listening_gain=(len(winners)>len(good)/2 and comparable and mean_gain>=.005 and not clipped),
                  roadmap_estoi=all(r['matched']['waveform']['fixed']>=.6 for r in am.values()))
    h.save(HERE/'results.json',result)


if __name__=='__main__':
    run()
