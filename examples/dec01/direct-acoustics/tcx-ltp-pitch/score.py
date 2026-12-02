"""Compare directly implied TCX-LTP periods with periodicity in the five open A1 music clips."""
import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

for env in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[env] = "1"
import numpy as np
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_tcx_pitch import tcx_ltp_pitch_fields

PREPARER = HERE.parent / "score.py"
spec = importlib.util.spec_from_file_location("direct_audio_prepare", PREPARER)
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)
NAMES = ("librosa-brahms", "librosa-fishin", "librosa-vibeace", "wangjaesan-02-seashore", "nov27-programme")
BINS = ROOT / "work/evs_gcc_independent"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepared(name, base, scratch, reference):
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        tmp = Path(tmp)
        if name == "nov27-programme":
            input_file = ROOT / "examples/nov27/programme.192.gz"
            source = tmp / "source.wav"
            stream, raw = tmp / "published.192", tmp / "published.raw"
            stream.write_bytes(gzip.decompress(input_file.read_bytes()))
            subprocess.run([BINS / "EVS_dec", "-q", "32", stream, raw], capture_output=True, check=True)
            with wave.open(str(source), "wb") as writer:
                writer.setparams((1, 2, 32000, 0, "NONE", "not compressed"))
                writer.writeframes(raw.read_bytes())
            seconds = None
        else:
            input_file, = (base / "sources" / name).iterdir()
            source = input_file
            seconds = 150 if name == "wangjaesan-02-seashore" else 90
        if sha(input_file) != reference["source_sha256"]:
            raise ValueError(f"{name}: open development source differs")
        encoded = prepare.create_stream(source, seconds, BINS / "EVS_cod", tmp)
        clean = tmp / "stock.pcm"
        subprocess.run([BINS / "EVS_dec", "-q", "32", encoded, clean], capture_output=True, check=True)
        hashes = dict(source_sha256=sha(input_file), g192_sha256=sha(encoded), pcm_sha256=sha(clean))
        if any(reference[k] != value for k, value in hashes.items()):
            raise ValueError(f"{name}: open development stream/stock PCM differs")
        rows = np.fromfile(encoded, "<u2").reshape(-1, 266)
        if not ((rows[:,0] == 0x6b21).all() and (rows[:,1] == 264).all()):
            raise ValueError("expected good 264-bit locally encoded words")
        mask = np.array([i in (0, 6) for i in range(33)])
        direct = np.zeros((len(rows), 33), np.uint8)
        direct[:,mask] = np.packbits(rows[:,2:][:,np.repeat(mask,8)] == 0x81,axis=1)
        pcm = np.fromfile(clean,"<i2")
    return direct, np.broadcast_to(mask, direct.shape), pcm, hashes


def observations(words, known):
    is_tcx = known[:,0] & (words[:,0] >= 0xfc)
    result = []
    for i in np.flatnonzero(is_tcx):
        f = tcx_ltp_pitch_fields(words[i],known[i])
        if f:
            result.append((int(i), int(words[i,6]) & 7, f))
    return result, int(is_tcx.sum())


def coverage(obs, n_tcx):
    spans = np.array([f["span_semitones"] for _,_,f in obs])
    return dict(observed_tcx_modes=n_tcx, enabled_with_pitch_bounds=len(obs),
                maximum_span_one_octave=int(np.sum(spans <= 12)), maximum_span_six_semitones=int(np.sum(spans<=6)),
                named_octave_counts=dict(Counter(str(f["scientific_pitch_octave"]) for _,_,f in obs
                                                 if "scientific_pitch_octave" in f)),
                octet6_low3_counts=dict(sorted(Counter(str(n) for _,n,_ in obs).items())),
                median_span_semitones=float(np.median(spans)) if len(spans) else None)


def waveform_lags(pcm, rows):
    core = resample_poly(pcm.astype(np.float64), 2, 5)
    lags = np.arange(29,232)
    observed, labels = [], []
    win = 768
    for i in rows:
        start = i * 256 + 128 - win//2
        if start < 0 or start + win > len(core):
            continue
        x = core[start:start+win]
        if x.max() == x.min():
            continue
        x = x - x.mean()
        # Zero-padded FFT for linear autocorrelation, with the two overlap
        # energies evaluated independently for each integer delay.
        spectrum = np.fft.rfft(x,2*win)
        ac = np.fft.irfft(abs(spectrum)**2, 2*win)[lags]
        energy = np.r_[0., np.cumsum(x*x)]
        norm = np.sqrt(energy[win-lags] * (energy[win] - energy[lags]))
        corr = np.divide(ac,norm,out=np.full_like(ac,-np.inf),where=norm>0)
        if not np.isfinite(corr).any():
            continue
        labels.append(int(lags[np.argmax(corr)]))
        observed.append(i)
    return np.array(observed,int), np.array(labels,int)


def music_score(name, direct, mask, pcm, hashes):
    obs, tcx = observations(direct, mask)
    meta = coverage(obs,tcx)
    obs_by_index = {i:f for i,_,f in obs}
    slots, dominant = waveform_lags(pcm, sorted(obs_by_index))
    modes = direct[slots,0]
    unique, totals = np.unique(modes,return_counts=True)
    paired = np.isin(modes, unique[totals>1])
    slots, dominant, modes = slots[paired], dominant[paired], modes[paired]
    intervals = np.array([[obs_by_index[i][k + "_lag_samples"] for k in ("short","long")] for i in slots])
    def hit(ranges):
        return ((ranges[:,:,0] <= dominant[:,None]) & (dominant[:,None] <= ranges[:,:,1])).any(axis=1)
    observed_hits = int(hit(intervals).sum())
    strata = [np.flatnonzero(modes==mode) for mode in np.unique(modes)]
    seed = hashlib.sha256(("tcx-ltp-pitch/" + name).encode()).digest()[:8]
    rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed,"big")))
    null = []
    for _ in range(31):
        order = np.arange(len(slots))
        for idx in strata:
            cycle = rng.permutation(idx)
            order[cycle] = np.roll(cycle,1)
        null.append(int(hit(intervals[order]).sum()))
    return dict(**hashes, **meta, paired_frames=len(slots), observed_hits=observed_hits, shuffled_hits=null,
                observed_hit_fraction=observed_hits/len(slots), mean_shuffled_hit_fraction=float(np.mean(null)/len(slots)),
                difference=float((observed_hits-np.mean(null))/len(slots)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path,default=ROOT/"work/dec01-iq/a1-baseline")
    args = p.parse_args()
    args.out.parent.mkdir(exist_ok=True,parents=True)
    if sha(HERE/"protocol.md") != (HERE/"protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol hash differs")
    ref_file = HERE.parent/"tcx-gain-pcm/receipt.json"
    refs = json.loads(ref_file.read_bytes())["recordings"]
    music = {}
    for name in NAMES:
        music[name] = music_score(name,*prepared(name,args.cache,args.out.parent,refs[name]))
        print(name, music[name]["paired_frames"], music[name]["difference"],flush=True)
    rf = {}
    for khz in (3205,6140):
        base = ROOT/f"work/dec01-iq/issue4-{khz}"
        for label,sub in (("primary",base),("diversity",base/"diversity")):
            path=sub/"transport/direct-slots.npz"
            with np.load(path,allow_pickle=False) as z:
                w,m = z["direct_octets"].reshape(-1,33), z["direct_octet_mask"].reshape(-1,33)
                obs, n_tcx = observations(w,m)
                rf[f"{khz}_{label}"] = dict(sha256=sha(path), observed_modes=int(m[:,0].sum()), **coverage(obs,n_tcx))
    examples = {}
    for n in range(8):
        w = bytearray(33)
        w[0], w[6] = 0xff, 0x18|n
        examples[str(n)] = tcx_ltp_pitch_fields(w,[i in (0,6) for i in range(33)])
    d = np.array([v["difference"] for v in music.values()])
    result=dict(music=music, rf=rf, prefix_table=examples, median_hit_difference=float(np.median(d)),
                meets_acoustic_criterion=bool(np.all(d>0) and np.median(d)>=.05),
                hashes={str(p.relative_to(ROOT)):sha(p) for p in [HERE/"protocol.md",Path(__file__),
                    ROOT/"scripts/evs_direct_tcx_pitch.py",PREPARER,ref_file,BINS/"EVS_cod",BINS/"EVS_dec"]})
    text=json.dumps(result,indent=2,allow_nan=False)+"\n"
    with args.out.open("x") as f:
        f.write(text)


if __name__ == "__main__":
    main()
