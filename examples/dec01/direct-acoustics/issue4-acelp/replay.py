"""Reproduce the four-source conditional speech-decoder control on a little-endian GCC host."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import numpy as np
from pystoi import stoi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SPEC = importlib.util.spec_from_file_location("source_preparation", HERE.parent / "score.py")
preparation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preparation)
sha = preparation.sha256


def build(folder, source):
    hooks = {
        "decoder.c": ("            /* run the main decoding routine */", "extern void control_frame(void); control_frame();"),
        "dec_gen_voic.c": ("        st->tilt_code = est_tilt(",
                           "extern void control_gains(Decoder_State*,int,float*,float*,float*);\n"
                           "        control_gains(st, i_subfr, &gain_pit, &gain_code, &norm_gain_code);"),
        "evs_dec.c": ("            /* Delay hb_synth */",
                      "extern void control_highband(Decoder_State*,float*,int);\n"
                      "            control_highband(st, hb_synth, output_frame);"),
    }
    files = sorted((source / "lib_dec").glob("*.c")) + sorted((source / "lib_com").glob("*.c"))
    for name, (anchor, new) in hooks.items():
        original = source / "lib_dec" / name
        text = original.read_text()
        if text.count(anchor) != 1:
            raise ValueError(f"unexpected stock code for {name}")
        newfile = folder / name
        newfile.write_text(text.replace(anchor, new + "\n" + anchor))
        files[files.index(original)] = newfile
    binary = folder / "EVS_dec_control"
    includes = ["-I" + str(source / d) for d in ("lib_com", "lib_dec", "lib_enc")]
    with (folder / "build.log").open("wb") as logs:
        subprocess.run(["gcc", "-O0", "-std=gnu99", "-fno-strict-aliasing", *includes, *files,
                        HERE / "control.c", "-lm", "-o", binary], check=True, stdout=logs, stderr=logs)
    return binary


def treatments(stream, out):
    rows = np.fromfile(stream, "<u2").reshape(-1, 266)
    if not (np.all(rows[:, 0] == 0x6b21) and np.all(rows[:, 1] == 264) and np.isin(rows[:, 2:], [0x7f, 0x81]).all()):
        raise ValueError("expected a stream of genuine 264-bit words")
    direct = np.packbits(rows[:, 2:10] == 0x81, axis=-1).ravel()
    role = np.arange(len(rows)) % 4
    partial = (role != 0) & np.isin(direct & 0xfc, [0x50, 0x58])
    missing_bits = np.repeat(np.isin(np.arange(33), np.arange(10, 33, 3)), 8)
    erase = np.array([0x6b20, 0], dtype="<u2").tobytes()
    (out / "partial.u8").write_bytes(partial.astype("u1").tobytes())
    with (out / "partial.192").open("wb") as altered, (out / "plc.192").open("wb") as plc:
        for i, row in enumerate(rows):
            original = row.tobytes()
            if role[i] == 0:
                altered.write(original)
                plc.write(original)
            else:
                plc.write(erase)
                if partial[i]:
                    modified = row.copy()
                    modified[2:][missing_bits] = 0x7f
                    altered.write(modified.tobytes())
                else:
                    altered.write(erase)
    return partial, role


def decode(binary, stream, name, env):
    path = stream.parent / (name + ".pcm")
    with path.with_suffix(".log").open("wb") as logs:
        subprocess.run([binary, "-q", "32", stream, path], check=True, env=env, stdout=logs, stderr=logs)
    return path


def audit(log, selected, adjust):
    gain_coords, high_coords = set(), set()
    caps = nonzero = 0
    for line in log.read_text().splitlines():
        item = line.split()
        if not item or item[0] not in ("GAIN", "HIGH"):
            continue
        slot = int(item[1])
        assert 0 <= slot < len(selected) and selected[slot]
        if item[0] == "GAIN":
            cell = slot, int(item[2])
            assert cell not in gain_coords
            gain_coords.add(cell)
            a, b, c, d = map(np.float32, item[3:])
            assert np.isfinite([a,b,c,d]).all()
            assert b == (min(a, np.float32(.90)) if adjust else a)
            assert d == (c * np.float32(.85) if adjust else c)
            caps += int(b < a)
        else:
            assert slot not in high_coords and int(item[2]) == 640 and int(item[4]) == int(adjust)
            high_coords.add(slot)
            nonzero += float(item[3]) > 0
    wanted = set(np.flatnonzero(selected).tolist())
    if gain_coords != {(i,s) for i in wanted for s in range(4)} or high_coords != wanted:
        raise ValueError(f"executed gain={len(gain_coords)} highband={len(high_coords)}, expected partial={len(wanted)}")
    return dict(gain_subframes=len(gain_coords), pitch_gain_reduced=caps, highband_frames=len(high_coords),
                nonzero_highband_frames=nonzero)


def metrics(path, reference):
    pcm = np.fromfile(path, "<i2")
    if pcm.shape != reference.shape:
        raise ValueError("PCM length mismatch")
    high = int((pcm == 32767).sum())
    low = int((pcm == -32768).sum())
    signal = pcm.astype(np.float64)
    np.random.seed(20261201)
    return dict(estoi=float(stoi(reference, signal, 32000, extended=True)),
                waveform_r=float(np.corrcoef(reference, signal)[0, 1]),
                abs_peak=int(np.abs(signal).max()), clips_positive=high, clips_negative=low,
                pcm_sha256=sha(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new working output directory")
    parser.add_argument("--baseline", type=Path, default=ROOT / "work/dec01-iq/a1-baseline")
    parser.add_argument("--source", type=Path, default=ROOT / "work/ref/evs/src/c-code")
    parser.add_argument("--binaries", type=Path, default=ROOT / "work/evs_gcc_independent")
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    instrument = build(args.out, args.source)
    encoder, stock = (args.binaries / name for name in ("EVS_cod", "EVS_dec"))
    reference_hashes = json.loads((HERE.parent / "synthesis/receipt.json").read_text())["folds"]
    result = dict(protocol_sha256=sha(HERE / "protocol.md"), scorer_sha256=sha(Path(__file__)),
                  hooks_sha256=sha(HERE / "control.c"), encoder_sha256=sha(encoder), decoder_sha256=sha(stock),
                  tool_sha256=sha(instrument), sources=[])
    for (name, filename, seconds), reference_record in zip(preparation.SOURCES, reference_hashes, strict=True):
        folder = args.out / name
        folder.mkdir()
        baseline = json.loads((args.baseline / (name + ".json")).read_text())
        src = args.baseline / "sources" / name / filename
        if baseline["input_sha256"] != sha(src) or reference_record["target"] != name:
            raise ValueError("development source mismatch")
        stream = preparation.create_stream(src, seconds, encoder, folder)
        if baseline["encoder_stream_sha256"] != sha(stream):
            raise ValueError("encoded stream differs from A1")
        partial, role = treatments(stream, folder)
        env = os.environ.copy()
        env.pop("ISSUE4_ADJUST", None)
        env["ISSUE4_MAP"] = str(folder / "partial.u8")
        ref = decode(stock, stream, "clean", env)
        if sha(ref) != reference_record["pcm_sha256"]:
            raise ValueError("reference PCM differs from prior independent A1 replay")
        clean = np.fromfile(ref, "<i2").astype(np.float64)
        if len(clean) != len(partial) * 640:
            raise ValueError("invalid timeline length")
        plc = decode(stock, folder / "plc.192", "plc", env)
        plain = decode(stock, folder / "partial.192", "plain", env)
        observe = decode(instrument, folder / "partial.192", "observe", env)
        if sha(plain) != sha(observe):
            raise ValueError("unadjusted trace changes PCM")
        patched = decode(instrument, folder / "partial.192", "adjust", dict(env, ISSUE4_ADJUST="1"))
        result["sources"].append(dict(name=name, frames=len(partial), samples=len(clean), partial=int(partial.sum()),
            anchor=int((role == 0).sum()), erased=int(((role != 0) & ~partial).sum()),
            clean_abs_peak=int(np.abs(clean).max()), clean_clips_positive=int((clean == 32767).sum()),
            clean_clips_negative=int((clean == -32768).sum()),
            clean_sha256=sha(ref), source_sha256=sha(src), stream_sha256=sha(stream), partial_stream_sha256=sha(folder / "partial.192"),
            observe_pcm_matches_plain=True, plain_trace=audit(observe.with_suffix(".log"), partial, False),
            adjusted_trace=audit(patched.with_suffix(".log"), partial, True),
            conditions={key:metrics(path, clean) for key,path in (("plc",plc),("partial_stock",plain),("partial_adjusted",patched))}))
        print(name, flush=True)
    (args.out / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
