"""Look for physical waveform agreement across disjoint one-second chips in the two public MP3s."""
import json
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.signal import butter, sosfiltfilt

from register import HERE, RATE, source, sha

def level(x):
    return np.sqrt(np.mean(x[:x.size//240*240].reshape(-1,240)**2, axis=1))

def info_at(curve, begin, end):
    lo = max(0, int(round(begin*RATE)))
    hi = min(len(curve), int(round(end*RATE))+1)
    if lo >= hi:
        return None
    j = lo+int(np.argmax(abs(curve[lo:hi])))
    return dict(stream_s=j/RATE,r=float(curve[j]))

def analyze(stream,rx,cut):
    filt = butter(4,[150,cut],btype="bandpass",fs=RATE,output="sos")
    s,x = sosfiltfilt(filt,stream),sosfiltfilt(filt,rx)
    p = np.r_[0, np.cumsum(s*s)]
    norm = np.maximum(p[RATE:]-p[:-RATE], 1e-9)
    fft_size = next_fast_len(len(s)+RATE-1)
    yfft = rfft(s,fft_size)
    records = []
    for second in range(len(x)//RATE):
        a = x[second*RATE:(second+1)*RATE]
        corr = irfft(yfft*rfft(a[::-1],fft_size),fft_size)[RATE-1:len(s)]/np.sqrt(norm*max(1e-10,np.dot(a,a)))
        best = int(np.argmax(abs(corr)))
        rival = float(np.max(abs(corr[abs(np.arange(len(corr))-best)>RATE])))
        r = float(corr[best])
        z = dict(receiver_s=second,stream_s=best/RATE,r=r,rival_abs=rival,
                 qualifies=abs(r)>=.35 and abs(r)-rival>=.12)
        for diff in (-5,-1,0,1,5):
            t = second-.24+diff
            z[str(diff)] = info_at(corr,t-.3,t+.3)
        records.append(z)
    return records

def main():
    s,_ = source("stream")
    x,_ = source("receiver")
    out = {}
    for key,data in (("stream",s),("receiver",x)):
        rms = level(data)
        threshold = np.percentile(rms,95)
        out[key] = dict(p95=float(threshold), active_by_four_s=[
            dict(start_s=i/50,active_words={str(db):int(np.sum(rms[i:i+200]>threshold*10**(db/20))) for db in (-35,-25,-15)})
            for i in range(0,len(rms)-199,200)])
    out["by_band"] = {str(hi):analyze(s,x,hi) for hi in (3700,800)}
    out.update(protocol=sha((HERE/"landmark-protocol.md").read_bytes()),script=sha(Path(__file__).read_bytes()),
               inputs=sha((HERE/"results.json").read_bytes()))
    (HERE/"landmark.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    for k, rec in out["by_band"].items():
        print(k,[(r["receiver_s"],round(r["stream_s"]-r["receiver_s"],3),round(r["r"],2)) for r in rec if r["qualifies"]])
        print("local", [(r["receiver_s"], round(r["0"]["r"],2)) for r in rec if r["0"] and abs(r["0"]["r"])>.30])

if __name__=="__main__":
    main()
