"""Freeze and search the signed solo listening waveform on its native radio clock."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fingerprint as fp

OUT = fp.OUT / "solo"
IQ = fp.ROOT / "work/dec01-iq/nov19-level/original.cs8"
LISTEN = fp.FIELD / "programme-listening/nov19-solo-reacquire"
PREVIOUS = fp.FIELD / "nov19-received-period/173139/diversity/transport/direct-slots.npz"
REGISTER = "6c5d3f9ecbe53160910c5dfd17f302706231c433f5d6db592b8f801f79230bbe"
RAW = "0764eb4f22d318efdda8572efe78269796f6ae8bd6257b63738537c95617486f"
DIRECT = "3457e36d4027ef8e62c4b20d7085560ef69c9865d39a896c8039dc30bbb348a6"
FIRST, WORDS, RECEIVED = 2597316300, 16280, 14794
SAMPLES_PER_WORD = 640
PANELS = {"primary":(0,110), "adjacent":(110,125), "first-half":(0,55), "second-half":(55,110)}
TARGET = "173139"


def read_json(path):
    return json.loads(path.read_bytes())


def native_audio():
    """Reassemble every delivered sample and verify its packet mask and sample times."""
    report = read_json(LISTEN/"report.json")
    native = read_json(fp.checked(LISTEN/report["receiver_report"],report["receiver_report_sha256"]))
    profile = report["music"]
    if (report["iq_sha256"] != RAW or report["sample_rate_hz"] != 912000 or
        report["consumed_sample_pairs"] != 298538240 or report["verified_audio_words"] != 0 or
        report["services"][0]["service_id"] != "A00002" or native["channel_offset_hz"] != 0 or
        profile["profile"] != "119_source_spectrum_with_bass" or profile["projection_sha256"] != DIRECT):
        raise ValueError("Unexpected source, acoustic profile or native reception")
    fp.checked(IQ, RAW)
    old = fp.checked(PREVIOUS, DIRECT)
    directory = LISTEN/"radio"
    delivery = fp.checked(directory/native["diversity"]["direct_slots"]["file"], DIRECT)
    with np.load(old, allow_pickle=False) as historical, np.load(delivery, allow_pickle=False) as archive:
        for name in ("ticks","direct_octets","direct_octet_mask"):
            np.testing.assert_array_equal(historical[name],archive[name])
        row,slot = np.nonzero(archive["direct_octet_mask"].sum(axis=-1)==22)
        coords = 20*archive["ticks"][row]+slot
    if (len(coords),int(coords[0]),int(coords[-1])) != (RECEIVED,FIRST,FIRST+WORDS-1):
        raise ValueError("Historical native grid changed")
    audio = np.zeros((WORDS,SAMPLES_PER_WORD),dtype="<i2")
    mask = np.zeros(WORDS,dtype=bool)
    file_pins = {}
    previous_end = FIRST
    for entry in profile["files"]:
        path = fp.checked(LISTEN/entry["file"],entry["sha256"])
        pcm,sr = sf.read(path,dtype="int16")
        if sr != 32000 or pcm.ndim != 1 or len(pcm)%SAMPLES_PER_WORD:
            raise ValueError("Incorrect signed listening clock")
        frames = pcm.reshape(-1,SAMPLES_PER_WORD)
        start = entry["first_native_tick"]*20 + entry["first_slot"]
        end = start+len(frames)
        if start < previous_end or end > FIRST+WORDS:
            raise ValueError("Overlapping or out-of-range native timeline")
        previous_end = end
        audio[start-FIRST:end-FIRST] = frames
        file_pins[entry["file"]] = entry["sha256"]
        for offset,size in entry["received_ranges"]:
            if not (0 <= offset < offset+size <= len(frames)):
                raise ValueError("Invalid received range")
            mask[start-FIRST+offset:start-FIRST+offset+size] = True
    np.testing.assert_array_equal(np.flatnonzero(mask)+FIRST,coords)
    if audio[~mask].any():
        raise ValueError("Nonzero listening samples in native reception gap")
    return audio,mask,file_pins


def freeze():
    OUT.mkdir(parents=True,exist_ok=False)
    audio,mask,wavs = native_audio()
    fields,receipts = {},{}
    for name,(a,b) in PANELS.items():
        piece = audio[50*a:50*b].ravel()
        present = mask[50*a:50*b]
        signal = OUT/(name+".flac")
        sf.write(signal,piece,32000,subtype="PCM_16")
        check,sr = sf.read(signal,dtype="int16")
        if sr != 32000:
            raise ValueError("Incorrect lossless export rate")
        np.testing.assert_array_equal(check,piece)
        codes = fp.fingerprint(samples=piece)
        fields[name] = codes
        fields["gap-"+name] = ~present
        receipts[name] = dict(native_begin=FIRST+50*a,native_end_exclusive=FIRST+50*b,
             received_words=int(present.sum()),gap_words=int((~present).sum()),samples=piece.size,
             codes=len(codes),fingerprint_sha256=sha256(codes.tobytes()).hexdigest(),
             signed_pcm_sha256=sha256(piece.tobytes()).hexdigest(),lossless_file=signal.name,flac_sha256=fp.digest(signal))
    np.savez(OUT/"queries.npz",**fields)
    fp.write(OUT/"queries.json",dict(protocol=REGISTER,code=fp.digest(Path(__file__)),iq_sha256=RAW,
             consumed_pairs=298538240,sample_rate=912000,projection=fp.digest(PREVIOUS),whole_listening_files=wavs,
             whole_timeline_pcm=sha256(audio.tobytes()).hexdigest(),first_native_word=FIRST,words=WORDS,
             total_received_words=RECEIVED,clock=fp.clock(),all_queries=fp.digest(OUT/"queries.npz"),
             normal_report=fp.digest(LISTEN/"report.json"),panels=receipts))


def checked_codes():
    sealed=read_json(OUT/"queries.json")
    if sealed["protocol"]!=REGISTER or sealed["clock"]!=fp.clock() or sealed["projection"]!=DIRECT:
        raise ValueError("Invalid sealed native projections or fingerprint clock")
    for data in sealed["panels"].values():
        fp.checked(OUT/data["lossless_file"],data["flac_sha256"])
    return sealed,np.load(fp.checked(OUT/"queries.npz",sealed["all_queries"]),allow_pickle=False)


def catalogue():
    """Read references only after the signed IQ data and every query are sealed."""
    _,receipt=checked_codes()
    receipt.close()
    saved=read_json(HERE.parent/"results.json")["references"]
    paths=fp.sources()
    if set(paths)!=set(saved):
        raise ValueError("Changed catalogue roster")
    arrays={}
    for k,p in paths.items():
        fp.checked(p,saved[k]["source_sha256"])
        f=fp.fingerprint(path=p)
        if sha256(f.tobytes()).hexdigest()!=saved[k]["fingerprint_sha256"]:
            raise ValueError("Reference fingerprint differs from the earlier blind search")
        arrays[k]=f
    np.savez(OUT/"catalogue.npz",**arrays)
    fp.write(OUT/"catalogue.json",dict(queries=fp.digest(OUT/"queries.json"),fingerprints=fp.digest(OUT/"catalogue.npz"),
                                      earlier_catalogue=fp.digest(HERE.parent/"results.json")))


def search(query, arrays, start, step):
    # A recording shorter than the query has zero complete search placements.
    cat=fp.Catalogue({k:f for k,f in arrays.items() if len(f)>=len(query)})
    result=fp.compare(query,cat,TARGET,start,step)
    return result,cat


def score():
    info,archive=checked_codes()
    inventory=read_json(OUT/"catalogue.json")
    if inventory["queries"]!=fp.digest(OUT/"queries.json") or inventory["earlier_catalogue"]!=fp.digest(HERE.parent/"results.json"):
        raise ValueError("Reference catalogue is not bound to these queries and the prior reference set")
    with np.load(fp.checked(OUT/"catalogue.npz",inventory["fingerprints"]),allow_pickle=False) as z:
        arrays={k:z[k] for k in z}
    step=info["clock"]["step_seconds"]
    path = fp.sources()[TARGET]
    rng = np.random.default_rng(20261202)
    results={}
    try:
        for name,(a,b) in PANELS.items():
            start=147.95+a
            gaps=archive["gap-"+name]
            query=archive[name]
            iq,cat=search(query,arrays,start,step)
            with sf.SoundFile(path) as f:
                sr=f.samplerate
                f.seek(round(start*sr))
                ref=f.read(round(sr*(b-a)),always_2d=True)
                if len(ref)!=round(sr*(b-a)):
                    raise ValueError("Reference failed to cover the registered interval")
            y=sosfilt(butter(4,[300,3400],btype="bandpass",fs=sr,output="sos"),ref.mean(axis=1))
            y[gaps[np.minimum(np.arange(len(y))*50//sr,len(gaps)-1)]]=0
            positive,_=search(fp.fingerprint(samples=32768*y,sr=sr),arrays,start,step)
            row=dict(target=TARGET,target_seconds=start,query_codes=len(query),received_words=int((~gaps).sum()),
                 gap_words=int(gaps.sum()),iq=iq,positive=positive,considered_catalogue_tracks=len(arrays),
                 tracks_with_a_legal_placement=len(cat.refs),
                 other_track_margin_bits=iq["best_incorrect_track"]["differing_bits"]-iq["nearest_expected"]["differing_bits"])
            if name in ("primary","adjacent") and iq["correct_within_half_second"]:
                length=round(2/step)
                blocks=[query[i:i+length] for i in range(0,len(query),length)]
                null=[]
                for _ in range(99):
                    wrong=np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
                    null.append(min(int(v.min()) for v in cat.errors(wrong).values()))
                row["shuffled_minimum_differing_bits"]=null
                row["accepted"]=positive["correct_within_half_second"] and iq["best"]["differing_bits"]<min(null)
            elif name in ("first-half","second-half"):
                row["secondary_correct_track_and_clock"]=iq["correct_within_half_second"] and positive["correct_within_half_second"]
            else:
                row["accepted"]=False
            results[name]=row
    finally:
        archive.close()
    fp.write(OUT/"results.json",dict(protocol=REGISTER,queries=fp.digest(OUT/"queries.json"),
             catalogue=fp.digest(OUT/"catalogue.json"),reference_performance_sha256=fp.digest(path),panels=results,
             scorer=fp.digest(Path(__file__))))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("freeze","catalogue","score"))
    args=p.parse_args()
    fp.checked(HERE/"protocol.md",REGISTER)
    {"freeze":freeze,"catalogue":catalogue,"score":score}[args.stage]()
