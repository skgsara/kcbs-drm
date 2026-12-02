"""Replay the four-source, full-word oracle ablation on a little-endian GCC host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from pystoi import stoi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NAMES = ("librivox-ko-hyun-01", "librivox-en-spc160-duringmusic",
         "librivox-en-spc160-withaflower", "librivox-en-spc160-anticipation")
COORD = [("frame", "<i4"), ("subframe", "<i4"), ("mode", "<i4")]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(source, build_dir):
    build_dir.mkdir()
    # Parse input indices with the native vector. Evaluate the altered vector with
    # identical shaping arguments before it replaces that vector for synthesis.
    additions = {
        "inov_dec.c": {
            "    cb_shape( 1, 1, 0, sharpFlag, 0, g1, g2, p_Aq, code, tilt_code, pt_pitch );":
                """    extern float *pulse_before_shaping(const float *);
    float *alternative = pulse_before_shaping(code);
    if (alternative)
        cb_shape(1, 1, 0, sharpFlag, 0, g1, g2, p_Aq, alternative, tilt_code, pt_pitch);""",
        },
        "dec_gen_voic.c": {
            "        inov_decode( st,":
                """        extern void pulse_enter(int, int);
        pulse_enter(st->total_brate == 13200 && st->bwidth == SWB && L_frame == 256 ?
                    get_indice(st, 0, 8) : -1, i_subfr);""",
            "        st->tilt_code = est_tilt(":
                """        extern void pulse_after_gain(float *, float *, float *, float *, float *);
        pulse_after_gain(code, &gain_pit, &gain_code, &gain_inov, &norm_gain_code);""",
        }
    }
    sources = sorted((source / "lib_dec").glob("*.c")) + sorted((source / "lib_com").glob("*.c"))
    for name, changes in additions.items():
        original = source / "lib_dec" / name
        code = original.read_text()
        for anchor, hook in changes.items():
            if code.count(anchor) != 1:
                raise ValueError(f"expected one hook site for {anchor!r} in {name}")
            code = code.replace(anchor, hook + "\n" + anchor)
        modified = build_dir / name
        modified.write_text(code)
        sources[sources.index(original)] = modified
    binary = build_dir / "EVS_dec_ablate"
    includes = ["-I" + str(source / d) for d in ("lib_com", "lib_dec", "lib_enc")]
    with (build_dir / "build.log").open("wb") as log:
        subprocess.run(["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing", *includes, *sources,
                        HERE / "pulse_hooks.c", "-lm", "-o", binary], check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    return binary


def decode(binary, stream, pcm, env):
    with pcm.with_suffix(".log").open("wb") as log:
        subprocess.run([binary, "-q", "32", stream, pcm], env=env, check=True,
                       stdout=log, stderr=subprocess.STDOUT)


def verify_trace(source, dest, modes):
    eligible = np.isin(modes & 0xfc, [0x50, 0x58])
    frames = np.repeat(np.flatnonzero(eligible), 4)
    subframes = np.tile(np.arange(4), eligible.sum())
    oracle = np.fromfile(dest / "oracle-vector.bin", dtype=COORD + [("x", "<f4", (64,))])
    gains = np.fromfile(dest / "oracle-gain.bin", dtype=COORD + [("gain", "<f4", (4,))])
    for records in (oracle, gains):
        np.testing.assert_array_equal(records["frame"], frames)
        np.testing.assert_array_equal(records["subframe"], subframes)
        np.testing.assert_array_equal(records["mode"], modes[frames])
    if not np.isfinite(gains["gain"]).all():
        raise ValueError("nonfinite reference gain")
    masks = np.fromfile(source / "track-mask.u8", "u1").reshape(len(modes), 4)[frames, subframes]
    tracks = ((masks[:, None] >> np.arange(4)) & 1).astype(bool)
    samples = np.tile(tracks, (1, 16))
    reconstructed = np.load(source / "expected-pulses.npy", allow_pickle=False)[frames, subframes]
    np.testing.assert_array_equal(oracle["x"][samples], reconstructed[samples])
    energy = oracle["x"].astype(np.float64)**2
    return dict(eligible_frames=int(eligible.sum()), eligible_subframes=len(oracle),
                known_tracks=int(tracks.sum()), possible_tracks=int(tracks.size),
                confirmed_pre_shaping_samples=int(samples.sum()), direct_sample_mismatches=0,
                observed_squared_pulse_sum=float(energy[samples].sum()), eligible_squared_pulse_sum=float(energy.sum()),
                observed_energy_fraction=float(energy[samples].sum() / energy.sum()))


def score(name, source, dest, stock, traced, ordinal):
    dest.mkdir()
    inputs = json.loads((source / "manifest.json").read_text())
    for path, expected in inputs["files"].items():
        if sha(source / path) != expected:
            raise ValueError(f"{name}: {path} differs from the preparation receipt")
    stream = source / "stream.192"
    if sha(stream) != inputs["a1_encoder_stream_sha256"]:
        raise ValueError(f"{name}: A1 stream hash mismatch")
    modes = np.fromfile(source / "modes.u8", "u1")
    env = dict(os.environ, PULSE_MASK=str(source / "track-mask.u8"), PULSE_GAINS=str(dest / "oracle-gain.bin"),
               PULSE_VECTORS=str(dest / "oracle-vector.bin"))
    decode(stock, stream, dest / "native.pcm", os.environ)
    decode(traced, stream, dest / "stock.pcm", dict(env, PULSE_VARIANT="stock"))
    if sha(dest / "native.pcm") != sha(dest / "stock.pcm"):
        raise ValueError(f"{name}: passthrough trace changed PCM")
    reference = np.fromfile(dest / "native.pcm", "<i2").astype(np.float64)
    if len(reference) != 640 * len(modes):
        raise ValueError(f"{name}: unexpected PCM length")
    report = dict(source=name, stream_sha256=sha(stream), stock_pcm_sha256=sha(dest / "stock.pcm"),
                  trace_pcm_matches_stock=True, frames=len(modes), samples=len(reference),
                  **verify_trace(source, dest, modes), policy={})
    for number, variant in enumerate(("keep", "zero")):
        pcm = dest / (variant + ".pcm")
        decode(traced, stream, pcm, dict(env, PULSE_VARIANT=variant))
        test = np.fromfile(pcm, "<i2").astype(np.float64)
        if test.shape != reference.shape:
            raise ValueError(f"{name}/{variant}: unexpected PCM length")
        seed = 20261201 + 2 * ordinal + number
        # pystoi 0.4.1 uses the global RNG for numerical dithering in extended STOI.
        np.random.seed(seed)
        report["policy"][variant] = dict(extended_stoi_seed=seed,
                                         extended_stoi=float(stoi(reference, test, 32000, extended=True)),
                                         error_to_clean_signal_db=float(10 * np.log10(
                                             np.sum((test - reference)**2) / np.sum(reference**2))),
                                         pcm_sha256=sha(pcm))
    report["keep_minus_zero_estoi"] = report["policy"]["keep"]["extended_stoi"] - report["policy"]["zero"]["extended_stoi"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True, help="directory made by prepare.py")
    parser.add_argument("--out", type=Path, required=True, help="new output directory for PCM, trace and result")
    parser.add_argument("--evs-source", type=Path, default=ROOT / "work/ref/evs/src/c-code")
    parser.add_argument("--decoder", type=Path, default=ROOT / "work/evs_gcc_independent/EVS_dec")
    args = parser.parse_args()
    if sys.byteorder != "little" or not __debug__:
        parser.error("use a little-endian host and Python with assertions enabled")
    if sha(HERE / "protocol.md") != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("registered protocol hash mismatch")
    dest = args.out.resolve()
    dest.mkdir(parents=True)
    inputs = args.inputs.resolve()
    traced = build(args.evs_source.resolve(), dest / "build")
    stock = args.decoder.resolve(strict=True)
    result = dict(protocol_sha256=sha(HERE / "protocol.md"), scorer_sha256=sha(Path(__file__)),
                  hooks_sha256=sha(HERE / "pulse_hooks.c"), preparer_sha256=sha(HERE / "prepare.py"),
                  inputs_manifest_sha256=sha(inputs / "manifest.json"),
                  stock_decoder_sha256=sha(stock), trace_decoder_sha256=sha(traced),
                  sample_rate_hz=32000, samples_per_encoded_frame=640,
                  alignment="Stock normal delay compensation, from reset per clip, no alignment search.",
                  energy_denominator="Sum of squared stock unshaped pulse amplitudes in the eligible subframes.",
                  source_scope="Four locally encoded A1 development speech streams, perfect transport reception.",
                  oracle="Native LPC and pitch indices, four clean decoder gain scalars at intervention sites, "
                         "unaltered decoding paths for all other modes. Downstream state responds to altered excitation.",
                  sources=[])
    for ordinal, name in enumerate(NAMES):
        receipt = score(name, inputs / name, dest / name, stock, traced, ordinal)
        result["sources"].append(receipt)
        print(name, receipt["observed_energy_fraction"], receipt["keep_minus_zero_estoi"], flush=True)
    (dest / "result.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
