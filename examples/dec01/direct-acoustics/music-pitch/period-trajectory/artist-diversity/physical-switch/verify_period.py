"""Recount all registered real period matches by direct lagged dot products."""
import argparse
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

import hybrid as h
from sources import W, PIN
from verify_cd import periods
r = h.r

def run():
    report = r.read(W/'results.json','4f63af43e7d9f003699dcf62e6881085eef4eb55010db5713a8d4296533b2052')
    seal = r.read(W/'forecasts/seal.json',report['seal_sha256'])
    if seal['protocol_sha256'] != PIN:
        raise ValueError('Forecast protocol mismatch')
    cd = r.BASE/'music-period-trajectory/performance'
    location = r.read(cd/'results.json','c475b01f11c58e4610224dcd9289c4e050770ad88fecee869413eb4e8d2aa212')
    pcm, rate = sf.read(r.checked(cd/'track01.flac',location['cd_sha256']),always_2d=True)
    common = gcd(32000,rate)
    official = resample_poly(pcm.mean(axis=1),32000//common,rate//common)
    duet_path = r.BASE/'nov19-received-period/reference/170940-audio.wav'
    duet, rate = sf.read(r.checked(duet_path,'5e328208aba100fa72ccf8a752cd02c034fb6154b651ffd168e596212fca6e18'),
                        start=42*48000,stop=52*48000,always_2d=True)
    assert rate == 48000
    duet = resample_poly(duet.mean(axis=1),2,3)
    anchors = {'primary':('3205',120,600,official,round(127.2531875*32000)),
               'second':('3205',720,600,official,round(139.2531875*32000)),
               'duet':('duet',0,300,duet,round((43.96-42)*32000))}
    checks = {}
    for name,(key,offset,length,signal,start) in anchors.items():
        expected = report['retrospective_radio'][name]
        truth, reliable = periods(signal[start:start+length*640])
        count = int(reliable.sum())
        if count != expected['reliable']:
            raise ValueError(f'Reference extent differs on {name}')
        data = {}
        path = W/'forecasts'/(key+'.npz')
        with np.load(r.checked(path,seal['sources'][key]['sha256']),allow_pickle=False) as z:
            for arm in ('deployed','diverse','hybrid','shifted'):
                lab = {'sequence':h.r.physical.HZ[z[arm+'_sequence'][offset:offset+length]],
                       'broadband':periods(z[arm+'_audio'][offset:offset+length])[0],
                       'oscillator':periods(z[arm+'_tone'][offset:offset+length])[0]}
                hits = {k:int(np.count_nonzero(np.abs(1200*np.log2(f[reliable]/truth[reliable]))<=100)) for k,f in lab.items()}
                if any(expected['arms'][arm]['reliable'][kind]['hits'] != n for kind,n in hits.items()):
                    raise ValueError(f'Period recount failed on {name}/{arm}')
                data[arm] = hits
        checks[name]=dict(reliable=count,counts=data)
    return dict(main_result_sha256=r.digest(W/'results.json'),forecast_sha256=report['seal_sha256'],
                direct_lag_statistic_sha256=r.digest(h.HERE.parent/'verify_cd.py'),
                checker_sha256=r.digest(Path(__file__)),reliable_matches=checks)

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    with threadpool_limits(1):
        r.write(parser.parse_args().output,run())
