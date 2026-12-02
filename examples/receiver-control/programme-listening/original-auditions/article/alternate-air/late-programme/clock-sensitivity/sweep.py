"""Quantify fixed-IQ score sensitivity to a bounded archive timing error."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pystoi
import soundfile as sf
from pystoi import stoi

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from clean_words import ARCHIVE_START, DURATION, RATE, archive, check, previous

REG = "751f2d913350490dd08e9d0ce8732b977c6700408d019bd38ecd057f38739fa9"
PRIOR = "552719091ea4731ddbae77e1ed67febacbb9a38ac193434ed6b19c829dec54b8"
SHIFTS = (0,-10,-5,5,10)
STEPS = list(range(-40,41))
HALO = 40*(RATE//1000)


def extended_archive(seconds):
    centre = archive(ARCHIVE_START+seconds, DURATION)
    wider = archive(ARCHIVE_START+seconds-1, DURATION+2)
    left = wider[RATE-HALO:RATE]
    end = RATE*(1+DURATION)
    right = wider[end:end+HALO]
    shoulder = np.r_[left,centre,right]
    return shoulder, dict(centre_sample_sha256=sha256(centre.tobytes()).hexdigest(),
                          extended_sample_sha256=sha256(shoulder.tobytes()).hexdigest(),
                          centre_max_absolute_redelivery_difference=float(np.max(abs(wider[RATE:end]-centre))))


def best(scores):
    return min(STEPS,key=lambda ms:(-scores[ms+40],abs(ms),ms))


def envelope(scores, radius):
    selected=scores[40-radius:41+radius]
    return dict(minimum=min(selected),maximum=max(selected))


def main():
    previous.checked(HERE/"protocol.md", REG)
    iq,path=check()
    prior=previous.read(previous.checked(HERE.parent/"results.json",PRIOR))
    clean=previous.read(previous.checked(HERE.parent/"clean-hypotheses.json",prior["clean_reference_readers"]))
    signal,rate=sf.read(path,dtype="int16")
    assert rate==RATE and prior["source_wav"]==iq["source"] and pystoi.__version__==prior["pystoi_version"]
    covered=np.zeros(len(signal)//640,dtype=bool)
    for first,n in iq["received_ranges"]:
        covered[first:first+n]=True
    base={}
    checks={}
    for seconds in SHIFTS:
        base[seconds],checks[str(seconds)]=extended_archive(seconds)
    assert checks["0"]["centre_sample_sha256"]==clean["arms"]["matched"]["float64_mono_32k"]
    blocks=[]
    for i,registered in enumerate(prior["quality"]):
        first=registered["native_first_word_offset"]
        assert registered["received_slots"]==400 and covered[first:first+400].all()
        query=signal[first*640:(first+400)*640]
        assert sha256(query.astype("<i2").tobytes()).hexdigest()==registered["signed_block_pcm_sha256"]
        query=query.astype(float)/32768
        trials={}
        for origin,array in base.items():
            scores=[]
            for ms in STEPS:
                lo=HALO+i*8*RATE+ms*(RATE//1000)
                target=array[lo:lo+8*RATE]
                assert len(target)==len(query)
                np.random.seed(prior["block_dither_seeds"][i])
                scores.append(float(stoi(target,query,RATE,extended=True)))
            assert scores[40]==registered["extended_stoi_by_reference_displacement_s"][str(origin)]
            winner=best(scores)
            trials[str(origin)]=dict(scores=scores,peak_ms=winner,peak=scores[winner+40],
                                     fixed=scores[40],within_20_ms=envelope(scores,20),within_40_ms=envelope(scores,40))
        blocks.append(dict(article_s=registered["article_s"],received_slots=registered["received_slots"],
                           signed_iq_block=registered["signed_block_pcm_sha256"],trials=trials,
                           oracle_reaches_point_six=trials["0"]["peak"]>=.60))
        print("Block",i+1,"complete",flush=True)
    transfer={}
    for train,test in ((0,1),(1,0)):
        chosen=blocks[train]["trials"]["0"]["peak_ms"]
        trials=blocks[test]["trials"]
        held=trials["0"]["scores"][chosen+40]
        transfer[f"{train+1}_to_{test+1}"]=dict(selected_ms=chosen,held_estoi=held,
            fixed_estoi=trials["0"]["fixed"],change=held-trials["0"]["fixed"],
            maximum_wrong_time_at_selected_ms=max(trials[str(s)]["scores"][chosen+40] for s in SHIFTS if s),
            maximum_wrong_time_over_all_81_offsets=max(trials[str(s)]["peak"] for s in SHIFTS if s))
    previous.save(HERE/"results.json",dict(registration=REG,prior=PRIOR,code=previous.digest(Path(__file__)),
        archive_shoulder_receipts=checks,offsets_ms=STEPS,
        reference_offset_definition="positive means the clean archive was read later",results=blocks,
        disjoint_block_transfer=transfer))


if __name__=="__main__":
    main()
