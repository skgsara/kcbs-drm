"""Independently reproduce the sealed bin experiment with a zero-padded real FFT."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[5]/"work/dec02-spectrum"
QUERY = "e050e53bdef88773a878a063ccd72c606755a8d2ebf36520e60510f5afba7183"


def sha(p):
    with p.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def measure(wav, words, bins, delay):
    # Real FFT at twice the observation length puts the half-bin centers
    # exactly on the odd 12.5 Hz Fourier bins.
    taper = .5-.5*np.cos(2*np.pi*np.arange(480)/480)
    at = np.rint(12000*delay + 240*words - 120).astype(np.int64)
    assert at.min() >= 0 and at.max()+480 <= len(wav)
    frames = np.lib.stride_tricks.sliding_window_view(wav,480)[at]
    power = np.abs(np.fft.rfft(taper*frames, n=960))**2
    selected, other, rotated = [], [], []
    for group in (7,8):
        idx = (bins//16 == group)
        y = power[idx][:, 2*(16*group+np.arange(16))+1]
        total = y.sum(axis=1, keepdims=True)
        y = np.divide(y, total, out=np.full(y.shape, 1/16), where=total != 0)
        labels = bins[idx] % 16
        expected = np.eye(16)[labels]
        selected.append(np.sum(y*expected))
        other.append(np.sum(y*(1-expected))/15)
        n = len(labels)
        # Correlate each physical bin's amplitude sequence with its own
        # one-hot predicted positions, then sum at each cyclic displacement.
        fft = np.fft.rfft(y, axis=0) * np.fft.rfft(expected, axis=0).conj()
        rotated.append(np.fft.irfft(fft.sum(axis=1), n=n))
    size = len(words)
    observed = sum(selected)/size
    shifted = np.sort(rotated[1])
    k = np.searchsorted(shifted, (observed-1e-12)*size - rotated[0], side="left")
    tail = int((len(shifted)-k).sum())
    pairs = len(rotated[0])*len(rotated[1])
    return dict(words=size, group_sizes=[len(s) for s in rotated], selected=observed,
                other=sum(other)/size, contrast=(sum(selected)-sum(other))/size, rotations=pairs,
                at_least_observed=tail, rotation_tail=tail/pairs)


def main():
    listed=read(HERE/"results.json")
    spec=read(HERE/"seal.json")
    assert sha(HERE/"queries.npz") == QUERY == spec["queries"]
    assert sha(HERE/"protocol.md") == spec["protocol"] == listed["protocol"]
    assert sha(HERE/"seal.json") == listed["queries"]
    manifest=read(HERE.parent/"reference.json")["windows"]
    wave={}
    for tag, (file,pin) in {
        "am":(WORK/"simulcast-validation/comparison/6100.wav",listed["am_sha256"]),
        **{key:(WORK/"original-nov15-reference"/manifest[key]["mono"]["file"], manifest[key]["mono"]["sha256"])
           for key in ("kst","utc")}
    }.items():
        assert sha(file) == pin
        rate, wave[tag]=wavfile.read(file,mmap=True)
        assert rate==12000 and wave[tag].ndim==1 and wave[tag].dtype==np.int16
    cases=[]
    for band in ((57,76),(95,114)):
        id=f"{band[0]}-{band[1]}"
        row=listed["positive"][id]
        cases.extend([("nov28",band,"am",-5.28546875+t,row[key]) for key,t in (("matched",0),("five_later",5))])
    for name in ("first_half","second_half","whole"):
        row=listed["nov15"][name]
        band=tuple(row["range_s"])
        cases.extend([("nov15",band,"kst",84.75+int(t),curve) for t,curve in row["displaced"].items()])
        cases.extend([("nov15",band,"kst",84.75,row["matched"]),("nov15",band,"utc",84.75,row["utc_at_same_offset"])])
    errors=[]
    comparisons=0
    with np.load(HERE/"queries.npz",allow_pickle=False) as query:
        for original,band,tag,offset,expected in cases:
            words=query[original+"_local_words"]
            use=(words >= round(50*band[0])) & (words < round(50*band[1]))
            result=measure(wave[tag],words[use],query[original+"_physical_bin"][use],offset)
            for key, value in result.items():
                if key in ("selected","other","contrast","rotation_tail"):
                    delta=abs(value-expected[key])
                    errors.append(delta)
                    assert delta<1e-12, (original,band,tag,offset,key,delta)
                else:
                    assert value==expected[key], (original,band,tag,offset,key,value,expected[key])
                comparisons+=1
    audit=dict(source_queries=QUERY,primary_result=sha(HERE/"results.json"),verifier=sha(Path(__file__)),
               measurements=len(cases),quantities_compared=comparisons,maximum_absolute_difference=max(errors),
               matched_all_cartesian_upper_tail_counts=True)
    (HERE/"verification.json").write_text(json.dumps(audit,indent=2)+"\n")


if __name__ == "__main__":
    main()
