"""Confirm native slot placement, control matching and exact fallback on untouched words."""
import numpy as np
from onset import HOP, SPAN, minimum_phase, ordered_onsets, render


def main():
    words=np.zeros((12,33),np.uint8)
    words[:,0]=0x50
    words[[2,7,10],0]=0x62
    words[[2,7,10],8]=[6,15,45]
    words[[2,7,10],9]=[32,130,56]
    bands=np.zeros((len(words),32),float)
    bands[:,3:12]=.7
    rng=np.random.default_rng(970)
    base=rng.integers(-1000,1000,len(words)*HOP,dtype=np.int16)
    rows,waves,_=render(words,bands,base)
    np.testing.assert_array_equal(rows,[2,7,10])
    region=np.zeros(len(base),bool)
    for row in rows:
        region[row*HOP:row*HOP+SPAN]=True
    for wave in waves.values():
        np.testing.assert_array_equal(wave[~region],base[~region])
        assert np.count_nonzero(wave[region]!=base[region])>300
    # The caller can write each quantized event in place. Future events
    # still use the original run for both filtering and its waveform baseline.
    in_place=base.copy()
    first=np.zeros(len(base),bool)
    for row, rounded in ordered_onsets(words,bands,in_place):
        assert rounded.dtype.kind=="f" and np.array_equal(rounded,np.rint(rounded))
        start=row*HOP
        in_place[start:start+SPAN]=np.clip(rounded,-32767,32767).astype(np.int16)
        first[start:start+SPAN]=True
    np.testing.assert_array_equal(in_place,waves["ordered"])
    np.testing.assert_array_equal(first,region)
    for row, rounded in ordered_onsets(words,bands,np.zeros_like(base)):
        assert not np.any(rounded)
    filt=minimum_phase(bands[0])
    np.testing.assert_allclose(filt,minimum_phase(bands[0]+8),atol=1e-12)
    words[:,0]=0x60
    rows,waves,_=render(words,bands,base)
    assert not len(rows)
    for wave in waves.values():np.testing.assert_array_equal(wave,base)
    print("Slot placement, direct-band shape, mode and unmodified fallback controls passed.")


if __name__=="__main__":
    main()
