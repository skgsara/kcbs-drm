"""Measure where the signed change in each RF waveform's spectrum actually falls."""
import argparse
from pathlib import Path
import numpy as np
from scipy.signal import welch

from score_partials import forecasts
from train import save


def run(folder,pin,out):
    waves,seal=forecasts(folder,pin)
    r={}
    for name in ('3205-main','3205-next'):
        y=waves[name]['candidate'].astype(float)
        ref=waves[name]['base'].astype(float)
        delta=y-ref
        hz,s=welch(delta,32000,window='hann',nperseg=4096,noverlap=2048)
        r[name]=dict(delta_rms_db_relative_to_base=float(10*np.log10(np.mean(delta**2)/np.mean(ref**2))),
                     fraction_welch_delta_energy_350_through_2000_hz=float(s[(hz>=350)&(hz<=2000)].sum()/s.sum()),
                     nonzero_signed_sample_differences=int(np.count_nonzero(delta)),
                     identical_receiver_frequency_duplicates=True,
                     no_peak_words=seal['sources'][name]['no_peak_words'],total_words=len(y)//640)
    save(out,dict(forecast_sha256=pin,sources=r))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecast',type=Path);p.add_argument('pin');p.add_argument('new_result',type=Path)
    a=p.parse_args();run(a.forecast,a.pin,a.new_result)
