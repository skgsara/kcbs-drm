"""Place four copies across an FFT block boundary and verify the complete decision."""
import numpy as np

from queries import HERE, fp, save
from rank import assess
from scan import profiles


def main():
    rng=np.random.default_rng(1)
    r=rng.integers(0,2**32,11000,dtype=np.uint32)
    step=.125
    origin=8000
    panels=[dict(start=t,key=f"q{t}") for t in (0,40,80,120)]
    qs={p["key"]:r[origin+round(p["start"]/step):origin+round(p["start"]/step)+80] for p in panels}
    result=assess(40,panels,profiles(r,qs),qs,r,step)
    assert result["top10_separated"][0]["hop"]==origin and result["strong_fingerprint_confirmation"]
    assert result["wrong_chronologies_strict_median_only"]==21 and result["wrong_chronologies_strictly_beaten"]==23
    save(HERE/"synthetic.json",dict(origin_hop=origin,query_hops=[origin+round(p["start"]/step) for p in panels],
          fft_block=8192,strict_median_chronologies_beat=21,tiebroken_chronologies_beat=23,
          median_p=result["surrogate_p_value"],rank_code=fp.digest(HERE/"rank.py"),
          amendment=fp.digest(HERE/"chronology-amendment.md")))


if __name__=="__main__":
    main()
