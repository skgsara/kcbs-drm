"""Verify physical bounds against TS 26.443 and sealed real signed pair forecasts."""
from pathlib import Path
import numpy as np

from harmonics import HERE, LONG, h, select
from evs_direct_tcx_pitch import _lag,tcx_ltp_pitch_fields
from project_evs_group import DIRECT_COLUMNS

def main():
    t=np.arange(2560)/32000
    prefixes=[];references=[];spectra=[];feasible=[]
    for code in range(8,16):
        word=np.zeros(33,"u1");word[0]=252;word[6]=16+code
        fields=tcx_ltp_pitch_fields(word,DIRECT_COLUMNS)
        legal=set()
        for layout in ("short","long"):
            a,b=fields[layout+"_index"]
            legal.update(12800./_lag(i) for i in range(a,b+1))
        for layout in ("short","long"):
            a,b=fields[layout+"_index"]
            fundamental=12800./_lag((a+b)//2)
            tone=sum(np.cos(2*np.pi*f*fundamental*t+.13*f)/np.sqrt(f) for f in range(1,9))
            spectra.append(np.log1p(abs(np.fft.rfft(tone*10000*LONG))))
            prefixes.append(code);references.append(fundamental);feasible.append(legal)
    hz,_=select(np.array(spectra),np.array(prefixes,"u1"))
    errors=1200*np.log2(hz/np.array(references))
    assert all(q in legal for q,legal in zip(hz,feasible,strict=True))
    assert np.median(abs(errors))<45
    data=h.read(HERE/"forecasts.json")
    equal=data["cases"]["3205"]["signed"]==data["cases"]["6140"]["signed"]
    assert equal
    fit=h.read(HERE/"fit.json")
    assert fit["weights"]==h.digest(HERE/"weights.npz")
    h.write(HERE/"verification.json",dict(code=h.digest(Path(__file__)),forecasts=h.digest(HERE/"forecasts.json"),
          model=fit["weights"],prefixes=prefixes,target_hz=references,estimate_hz=hz.tolist(),
          frequency_fixture_max_abs_cents=float(max(abs(errors))),frequency_fixture_median_abs_cents=float(np.median(abs(errors))),
          all_16_frequencies_in_direct_union=True,both_carriers_all_signed_equal=equal))

if __name__=="__main__":
    main()
