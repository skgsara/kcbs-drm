"""Export the fixed 60-second IQ-only slab containing the nominal civil-time opening."""
import hashlib
import subprocess
from scipy.io import wavfile
from analysis import BASE,HERE,LISTEN,digest,read,save

def main():
    score=read(HERE/"replay-validation.json")
    row=next(r for r in score["intervals"] if r["seconds"]==[340.,400.])
    if not score["clocked_shape_gate"] or not row["exceeds_q99"] or not row["exceeds_fixed_controls"]:
        raise ValueError("selected civil-time interval not supported by fixed-clock comparison")
    rx=read(LISTEN/"report.json")
    [item]=rx["music"]["files"]
    path=LISTEN/item["file"]
    if digest(path)!=item["sha256"] or item["sha256"]!=score["estimate_sha256"][item["file"]]:
        raise ValueError("unverified radio output")
    rate,wave=wavfile.read(path,mmap=True)
    if rate!=32000:
        raise ValueError("changed receiver rate")
    bounds=[BASE+round(s*50) for s in row["seconds"]]
    start=item["first_native_tick"]*20+item["first_slot"]
    lo,hi=[t-start for t in bounds]
    if not 0<=lo<hi<=len(wave)//640:
        raise ValueError("slab outside radio waveform")
    audio=wave[640*lo:640*hi].astype("<i2",copy=False).tobytes()
    dest=HERE/"march-3205-native-340-400s-music-estimate.flac"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-f","s16le","-ar",str(rate),"-ac","1",
                    "-i","pipe:0","-map_metadata","-1","-fflags","+bitexact","-flags:a","+bitexact","-c:a","flac",str(dest)],
                   input=audio,check=True)
    recovered=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(dest),"-f","s16le","pipe:1"])
    if audio!=recovered:
        raise ValueError("excerpt lost receiver samples")
    received=sum(max(0,min(hi,b+n)-max(lo,b)) for b,n in item["received_ranges"])
    save(HERE/"excerpt.json",dict(filename=dest.name,sha256=digest(dest),pcm16le_sha256=hashlib.sha256(audio).hexdigest(),
                                 sample_rate=rate,samples=len(audio)//2,native_words_half_open=bounds,
                                 receiver_seconds=row["seconds"],received_words=received,slots=hi-lo,
                                 receiver_waveform_sha256=item["sha256"],same_rf_validation=row))

if __name__=="__main__":
    main()
