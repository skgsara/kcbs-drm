"""Render an authored, fully received EF0201 partial-word test transmission."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly
from threadpoolctl import threadpool_limits

from common import causal, fusion, spectral
from clear_service_audio import fixture_service
from evs_pitch_trajectory import estimate_trajectory
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def read_test_projection(receiver):
    """Require the authored FAC/SDC and its transport guards. Use its data timeline."""
    fixture_service(json.loads((receiver/"signalling.json").read_bytes()))
    with np.load(receiver/"direct-slots.npz", allow_pickle=False) as src:
        ticks, words, mask = (src[key] for key in ("ticks", "direct_octets", "direct_octet_mask"))
    if (ticks.ndim != 1 or ticks.dtype.kind not in "ui" or np.any(ticks < 0)
            or np.any(np.diff(ticks.astype(np.int64)) <= 0) or words.dtype != np.uint8
            or words.shape != (len(ticks),20,33) or mask.dtype != bool or mask.shape != words.shape):
        raise ValueError("invalid native projection")
    namespace = (ticks//3) >> 16
    if not all((namespace == guard).any() for guard in (0x0f80, 0x0f81)):
        raise ValueError("authored test burst guards absent")
    data = ~np.isin(namespace, [0x0f80, 0x0f81])
    ticks, words, mask = ticks[data], words[data], mask[data]
    if (not len(ticks) or ticks[0] % 3 != 0 or len(ticks) % 3 != 0 or
            np.any(np.diff(ticks) != 1) or not np.array_equal(mask, np.broadcast_to(causal.VISIBLE, mask.shape))):
        raise ValueError("test burst requires every consecutive packet-receipted projection")
    return ticks, np.where(mask, words, np.uint8(0)).reshape(-1,33)


def ordered_excitation(words, known):
    core = causal.core_field_words(words, known)
    carrier, feedback = causal.adaptive.observed_inputs(core, known)
    full, tracks = causal.fixed_codebook_pulses(core, known)
    partial, _ = fusion.trajectory.voiced.partial_fixed_codebook_pulses(core, known)
    _, energy = causal.scaled_innovation_energy(core, known)
    _, _, factor = causal.joint_gains(core, known)
    seen = np.maximum.accumulate(np.where(np.isfinite(factor), np.arange(4), -1), axis=1)
    held = np.take_along_axis(factor, np.maximum(seen,0), axis=1)
    amplitude = np.where(seen >= 0, held, 1.) * np.power(10.,np.nan_to_num(energy.astype(float))[:,None]/20.)
    rms = np.sqrt((full.astype(float)**2).mean(axis=-1))
    scale = np.divide(amplitude*np.sqrt(tracks.mean(axis=-1)), rms, out=np.zeros_like(rms), where=rms>0)
    signal = causal.adaptive.previous.Carrier((partial*scale[...,None]).reshape(-1,256), carrier.eligible, words[:,0])
    lo, hi, _ = voiced_pitch_bounds(words, known)
    period = (lo+hi)/2
    complete = np.flatnonzero(np.isfinite(period).all(axis=1))
    period[complete] = estimate_trajectory(complete, lo[complete], hi[complete])
    added = (~np.isfinite(feedback.lag) & np.isfinite(period) & (hi-lo <= 16) & (feedback.selector>=0)
             & (feedback.gain_source>=0) & carrier.eligible[:,None])
    feedback = replace(feedback, lag=np.where(added, period, feedback.lag), enabled=feedback.enabled | added)
    excitation = causal.adaptive.resynthesize(signal, feedback).pulses.reshape(-1,4,64)
    return excitation, carrier.eligible


def infer(words, model):
    known = np.broadcast_to(causal.VISIBLE, words.shape)
    with np.load(model,allow_pickle=False) as weights:
        if json.loads(str(weights["metadata"]))["format"] != "partial-ef0201-speech-model-v1":
            raise ValueError("unexpected donor model")
        x = spectral.acoustic_features(words, known)[:,weights["band_keep"]]
        bands = np.clip(x @ weights["band_coef"].T + weights["band_intercept"], weights["band_low"], weights["band_high"])
        excitation, eligible = ordered_excitation(words, known)
        features = causal.training_features(words)[eligible]
        x = np.clip((features-weights["lpc_mean"])/weights["lpc_scale"], -8, 8)
        lpc = np.clip((x-weights["lpc_center"]) @ weights["lpc_coeff"] + weights["lpc_intercept"],
                      weights["lpc_low"], weights["lpc_high"])
    filters = np.zeros((len(words),4,17))
    filters[...,0] = 1
    filters[eligible] = causal.step_up(np.clip(np.tanh(lpc.reshape(-1,4,16)), -.995, .995))
    with TemporaryDirectory() as temp:
        render = causal.native_render(Path(temp))
        carrier = resample_poly(lfilter([1.],[1.,-.68],render(excitation,filters)), 5, 2)
    results, checks = fusion.synthesize(bands, carrier, eligible, 0)
    return {"ordered": results["normalized"], "noise": results["noise"]}, bands, dict(
        eligible_carrier_words=int(eligible.sum()), band_power_checks=checks,
        excitation_sha256=causal.wave_hash(excitation), filter_sha256=causal.wave_hash(filters),
        carrier_sha256=causal.wave_hash(carrier))


def run(receiver, model, output):
    ticks, words = read_test_projection(receiver)
    waveforms, bands, audit = infer(words, model)
    output.mkdir(parents=True, exist_ok=False)
    result = dict(first_tick=int(ticks[0]), last_tick=int(ticks[-1]), words=len(words), received_octets=len(words)*22,
                  model_sha256=causal.file_hash(model), projection_sha256=causal.file_hash(receiver/"direct-slots.npz"),
                  signalling_sha256=causal.file_hash(receiver/"signalling.json"), band_sha256=fusion.band_hash(bands),
                  band_sha256_before_right_context_edge=fusion.band_hash(bands[:-1]),
                  **audit, waveforms={})
    for name, samples in waveforms.items():
        if samples.shape != (640*len(words),) or not np.isfinite(samples).all():
            raise ValueError("invalid synthesis output")
        fs = (samples/32768).astype(np.float32)
        with (output/(name+".wav")).open("xb") as out:
            wavfile.write(out, 32000, fs)
        result["waveforms"][name] = dict(samples=len(fs), peak_full_scale=float(np.max(abs(fs))),
                                         above_full_scale=int(np.sum(abs(fs) > 1)), wave_sha256=causal.file_hash(output/(name+".wav")))
    with (output/"render.json").open("x") as out:
        out.write(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("receiver", "model", "output"):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.receiver, args.model, args.output)
