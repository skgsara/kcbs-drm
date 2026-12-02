"""Score already rendered waveforms against the predeclared stock reference."""
import argparse
import json
from pathlib import Path

import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

from common import ACOUSTICS, HERE, ROOT, causal, fusion, spectral
from render import read_test_projection


TARGET = "librivox-ko-hyun-01"
WORDS = 3000


def estoi(truth, estimate):
    np.random.seed(20261206)
    return float(stoi(truth, estimate, 32000, extended=True))


def levels(pcm):
    energy = np.mean(pcm.reshape(-1,640)**2,axis=1)
    return 10*np.log10(np.maximum(energy,1.)/32768**2)


def score(a, b, verification, pcm_file, old_bands, output):
    records = [json.loads((folder/"rendered/render.json").read_bytes()) for folder in (a,b)]
    transport = json.loads(verification.read_bytes())
    fold = next(r for r in json.loads((ACOUSTICS/"speech-alignment/receipt.json").read_bytes())["folds"] if r["source"] == TARGET)
    ref_hash = causal.file_hash(pcm_file)
    if ref_hash != fold["stock"]["normal_sha256"]:
        raise ValueError("target must be the pinned stock decode")
    truth = np.fromfile(pcm_file,"<i2",count=WORDS*640).astype(float)
    ticks, words = read_test_projection(a/"native")
    if (len(words)!=WORDS or len(truth)!=640*WORDS or records[0]!=records[1]
            or transport["source_stream_sha256"]!=fold["stock"]["encoded_sha256"]
            or transport["confirmed_source_octets_per_side"]!=WORDS*22
            or not transport["all_projected_archives_identical"] or transport["missing_or_different_octets_per_side"]!=0
            or [int(ticks[0]),int(ticks[-1])] != [transport["first_received_tick"],transport["last_received_tick"]]
            or any(transport["views"][side]["full_projection_sha256"]!=records[i]["projection_sha256"]
                   for i,side in enumerate(("a","b")))):
        raise ValueError("authored front-end verification or independently rendered artifacts differ")
    previous = np.load(old_bands,allow_pickle=False)
    band_ref = fusion.band_hash(previous[:WORDS-1])
    if (fusion.band_hash(previous)!=fold["predicted_spectra_sha256"] or
            band_ref!=records[0]["band_sha256_before_right_context_edge"]):
        raise ValueError("RF model did not reproduce the full-recording band predictor before the context edge")
    voiced = (words[:,0] & 0xfc)==0x58
    centers = np.flatnonzero(voiced[:-2] & voiced[1:-1] & voiced[2:])+1
    pitch = fusion.trajectory.voiced
    corr, peaks, active = pitch.autocorrelation(truth,centers)
    strength = corr[np.arange(len(centers)),peaks]
    eligible = active & (strength>=.60)
    centers, peaks, strength = centers[eligible], peaks[eligible], strength[eligible]
    bands = spectral.spectral_labels(truth)
    results = {}
    for arm in ("noise","ordered"):
        paths = [folder/"rendered"/(arm+".wav") for folder in (a,b)]
        hashes = [causal.file_hash(path) for path in paths]
        if hashes[0]!=hashes[1] or hashes[0]!=records[0]["waveforms"][arm]["wave_sha256"]:
            raise ValueError("changing independently generated RF filler changed waveform bytes")
        rate, samples = wavfile.read(paths[0])
        if rate!=32000 or samples.dtype!=np.float32 or samples.shape!=truth.shape or not np.isfinite(samples).all():
            raise ValueError("bad received waveform")
        estimate = samples.astype(float)*32768
        shift = np.roll(estimate,20*rate)
        predicted = spectral.spectral_labels(estimate)
        results[arm] = dict(**records[0]["waveforms"][arm], estoi=estoi(truth,estimate),
                            circular_shift_20s_estoi=estoi(truth,shift),
                            median_centered_32band_rms_db=fusion.alignment.augmentation.spectrum_shape_db(bands,predicted),
                            log_rms_envelope_pearson_r=float(np.corrcoef(levels(truth),levels(estimate))[0,1]),
                            **pitch.pitch_metrics(estimate,centers,strength,peaks))
    result = dict(source=TARGET, reference_pcm_sha256=ref_hash, seconds=60, samples=len(truth),
                  alignment_samples=0, reference_peak_full_scale=float(np.max(abs(truth))/32768),
                  radio_verification_sha256=causal.file_hash(verification), receiver_render=records[0],
                  refit_source_band_comparison=dict(original_all_frames_sha256=fold["predicted_spectra_sha256"],
                                                    exact_rf_frames_before_context_edge=WORDS-1, prefix_sha256=band_ref),
                  same_float_wav_bytes_both_rf_views=True, metrics=results,
                  ordered_minus_noise_estoi=results["ordered"]["estoi"]-results["noise"]["estoi"],
                  reaches_060=results["ordered"]["estoi"]>=.60,
                  sha256={p.name:causal.file_hash(p) for p in (HERE/n for n in
                        ("common.py","protocol.md","prepare.py","render.py","receive.py","evaluate.py","transmit.py","verification.py"))})
    with output.open("x") as out:
        out.write(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("first","second","radio_verification","reference_pcm","previous_bands","output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        score(args.first,args.second,args.radio_verification,args.reference_pcm,args.previous_bands,args.output)
