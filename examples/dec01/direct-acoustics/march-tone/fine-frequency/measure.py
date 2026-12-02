"""Measure signed innovation coherence on independent oscillators and the March IQ projection."""
import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(ROOT/"scripts"), str(HERE.parent/"continuous")]
from holdout import encode
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_gsc_excitation import gsc_excitation
from evs_transition_innovation import transition_innovation
from receiver_acelp_layout import core_field_words

PROTOCOL = "ae351439c7f3281760dde7eb7e40285da1eeaace1142098021265872ba212642"
FREQUENCIES = (250,400,625,750,850,900,925,949,950,970,985,990,995,998,999,1000,1001,1002,
               1005,1010,1015,1030,1050,1075,1081.163,1082,1085,1088,1100,1150,1250,1500,2000,2800,3500)
VISIBLE = np.arange(33)%3 != 1
ORIGIN = 25463983*60
CORE = 12800
SEED = 2026120243


def digest(p):
    with p.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def events(compact):
    words = np.zeros((len(compact),33),np.uint8)
    words[:,VISIBLE] = compact
    mask = np.broadcast_to(VISIBLE,words.shape)
    gen, g_known = partial_fixed_codebook_pulses(core_field_words(words,mask),mask)
    transition, t_known = transition_innovation(words,mask)
    if np.any(g_known&t_known):
        raise ValueError("signed evidence branches overlap")
    pulses = np.where(g_known,gen,np.where(t_known,transition,0)).reshape(-1,256)
    audio = gsc_excitation(words,mask)
    for col, sf in enumerate((2,3,3)):
        positions = audio["pulse_positions"][:,col]
        chosen = (positions>=0)&(audio["pulse_signs"][:,col]!=0)
        rows = audio["source_row"][chosen]
        pos = 64*sf+positions[chosen].astype(np.int32)
        if np.any(pulses[rows,pos]!=0):
            raise ValueError("two fields claim the same nonzero sample")
        pulses[rows,pos] = audio["pulse_signs"][chosen,col]
    return pulses


def peak(block):
    strength = np.abs(block).sum()
    if not strength:
        return 0., 0., 0., None
    step = .25
    f = np.fft.rfft(block,n=CORE*4)[1000:14001]
    p = np.abs(f)
    i = int(np.argmax(p))
    other = p[np.abs(np.arange(len(p))-i)>2/step].max()
    return 250.+i*step, float(p[i]/strength), float(p[i]/other), float(np.angle(1j*f[i]))


def estimate(compact, relative, shuffle_seed=None):
    pulses = events(compact)
    if shuffle_seed is not None:
        shifts = np.random.default_rng(shuffle_seed).integers(0,256,len(pulses))
        pulses = np.stack([np.roll(r,j) for r,j in zip(pulses,shifts)]) if len(pulses) else pulses
    grid = np.zeros((100,256),np.float64)
    grid[relative] = pulses
    rows = int(np.count_nonzero(np.any(pulses,axis=1)))
    count = int(np.count_nonzero(pulses))
    result = dict(observed_words=len(compact), words_with_signed_pulses=rows, nonzero_samples=count, accepted=False)
    if len(compact)<75 or rows<30 or count<50:
        return result
    value, coherence, margin, phase = peak(grid.ravel())
    halves = [peak(chunk.ravel()) for chunk in np.split(grid,2)]
    accept = margin>=1.5 and all(abs(v-value)<=1 and c>=.12 for v,c,_,_ in halves)
    return dict(**{k:v for k,v in result.items() if k!="accepted"}, peak_hz=value, coherence=coherence,
                peak_ratio=margin, halves_hz=[v[0] for v in halves], halves_coherence=[v[1] for v in halves],
                phase_center=float(np.angle(np.exp(1j*(phase+2*np.pi*value)))),accepted=bool(accept))


def signal(freq,rate,phase,level,rng):
    t = np.arange(3*rate)/rate
    amp = 32767*10**(level/20)
    x = amp*np.sin(2*np.pi*freq*t+phase)
    if rate==44100:
        x += rng.normal(0,amp/np.sqrt(2)*10**(-24/20),len(t))
    g = math.gcd(rate,32000)
    x = resample_poly(x,32000//g,rate//g)
    return np.clip(np.rint(x),-32767,32767).astype("<i2")


def tests(encoder, work):
    rng = np.random.default_rng(SEED)
    rows, polarity = [], []
    for hz in FREQUENCIES:
        for rate in (32000,44100,48000):
            phase = rng.uniform(-np.pi,np.pi)
            level = rng.uniform(-31,-10)
            pcm = signal(hz,rate,phase,level,rng)
            words = encode(encoder,work,pcm)
            estimate_row = estimate(words,np.arange(100))
            if estimate_row["accepted"]:
                # The retained part starts one second into the source. Center is two seconds.
                diff = estimate_row["phase_center"] - phase - 4*np.pi*hz
                estimate_row["signed_phase_error_degrees"] = float(np.rad2deg(np.angle(np.exp(1j*diff))))
            rows.append(dict(hz=hz, source_rate=rate, level_dbfs=level, phase=phase, **estimate_row))
            if rate==32000:
                neg = encode(encoder,work,-pcm)
                bits = np.unpackbits(words^neg,axis=1)
                polarity.append(dict(hz=hz, unchanged_words=int(np.sum(~bits.any(axis=1))),
                                     bit_differences=int(bits.sum()), unchanged_mode_words=int(np.sum(words[:,0]==neg[:,0]))))
    nulls=[]
    for i in range(6):
        x = np.zeros(96000,dtype="<i2") if i<3 else np.rint(rng.normal(0,1000,96000)).astype("<i2")
        nulls.append(estimate(encode(encoder,work,x),np.arange(100)))
    accepted = [r for r in rows if r["accepted"]]
    good = [r for r in accepted if abs(r["peak_hz"]-r["hz"])<=1]
    near = [r for r in rows if 985<=r["hz"]<=1015]
    phase_hits = sum(abs(r["signed_phase_error_degrees"])<=30 for r in good)
    near_hits = sum(r["accepted"] and abs(r["peak_hz"]-r["hz"])<=1 for r in near)
    false = sum(abs(r["peak_hz"]-1000)<=1 and abs(r["hz"]-1000)>2 for r in accepted)
    passes = (len(accepted)>=len(rows)/2 and len(good)>=.9*len(accepted) and near_hits>=len(near)/2
              and false==0 and not any(r["accepted"] for r in nulls))
    return dict(encoder_sha256=digest(encoder),tones=rows,opposite_polarity=polarity,background=nulls,
                accepted=len(accepted),accurate=len(good),near_accuracy=[near_hits,len(near)],false_target_calls=false,
                phase_hits=[phase_hits,len(good)],frequency_gates=passes,phase_gate=bool(good and phase_hits>=.9*len(good)))


def radio(path):
    with np.load(path,allow_pickle=False) as z:
        coords=(20*z["ticks"][:,None]+np.arange(20)).ravel()-ORIGIN
        present=z["direct_octet_mask"][...,VISIBLE].all(axis=-1).ravel()
        visible=z["direct_octets"][...,VISIBLE].reshape(-1,22)[present]
    coords=coords[present]
    results={}
    for start,stop in ((20,80),(100,220)):
        rows=[];modes=Counter()
        for sec in range(start,stop,2):
            take=(coords>=50*sec)&(coords<50*(sec+2))
            w=visible[take]; j=coords[take]-50*sec
            modes.update(map(int,w[:,0]))
            ordered=estimate(w,j)
            null=estimate(w,j,[SEED, sec])
            rows.append(dict(start_second=sec,ordered=ordered,scrambled=null))
        results[str(start)]=dict(windows=rows,mode_word_counts={f"{k:02X}":v for k,v in sorted(modes.items())})
    tone=results["20"]["windows"];quiet=results["100"]["windows"]
    calls=[r["ordered"]["peak_hz"] for r in tone if r["ordered"]["accepted"]]
    med=float(np.median(calls)) if calls else None
    agree=sum(abs(v-med)<=1 for v in calls)
    sc=sum(r["scrambled"]["accepted"] for r in tone)
    quiet_calls=sum(r["ordered"]["accepted"] for r in quiet)
    return dict(projection_sha256=digest(path),passages=results,tone_calls=len(calls),quiet_calls=quiet_calls,
                coherence_control_calls=sc,median_accepted_hz=med,agreement=agree,
                radio_gate=len(calls)>=24 and agree>=.9*len(calls) and quiet_calls<=1 and sc<=1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("receiver",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if digest(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("study protocol changed")
    cases={}
    with TemporaryDirectory() as tmp:
        for name,path in (("float","work/evs_gcc_independent/EVS_cod"),
                          ("fixed","work/dec02-spectrum/independent/fixed-src/EVS_cod")):
            cases[name]=tests(ROOT/path,Path(tmp))
            print(name,"tones",len(cases[name]["tones"]),"with calls",cases[name]["accepted"],flush=True)
    report=json.loads((args.receiver/"report.json").read_bytes())
    source=Path(report["source"])
    if report["consumed_sample_pairs"]!=10921472 or not any(v["service_id"]=="A00002" for v in report["services"]):
        raise ValueError("unexpected March source or service")
    out=radio(args.receiver/report["direct_slots"]["file"])
    result=dict(protocol_sha256=PROTOCOL,code_sha256=digest(Path(__file__)),source_iq_sha256=digest(source),
                source_iq_pairs=report["consumed_sample_pairs"],synthetic=cases,radio=out,
                may_render=all(v["frequency_gates"] and v["phase_gate"] for v in cases.values()) and out["radio_gate"])
    with args.output.open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
