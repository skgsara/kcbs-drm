"""Trace published TCX pitch and gain on the original complete November 27 timeline."""
import gzip
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SOURCE = ROOT / "work/ref/evs/src/c-code"
NOV = ROOT / "examples/nov27"
sys.path.insert(0, str(ROOT / "scripts"))
from compare_evs_group import read_words


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tracer(module_path, name, cached, work):
    if cached.is_file():
        return cached
    spec = importlib.util.spec_from_file_location("nov27_" + name, module_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    scratch = work / name
    scratch.mkdir(exist_ok=True)
    if name == "pitch":
        return mod.build(scratch, SOURCE)
    return mod.build_trace(SOURCE, scratch)


def decode(binary, stream, scratch, tag, expected):
    raw = scratch / (tag + ".pcm")
    log = scratch / (tag + ".log")
    with log.open("wb") as output:
        subprocess.run([binary, "-q", "-no_delay_cmp", "16", stream, raw],
                       stdout=output, stderr=output, check=True)
    if digest(raw) != expected:
        raise ValueError(f"{tag} decode differs from the published 16 kHz PCM")
    return raw, log


def tagged(log, tag):
    for line in log.read_text(errors="replace").splitlines():
        if tag + " " in line:
            yield line.split(tag + " ", 1)[1].split()


def read_rows(pitch_log, header_log, expected_frames):
    rows = {}
    for row in tagged(pitch_log, "TCLTP"):
        frame, start, sr, enabled, index, gidx, pitch, frac, den = map(int, row[:9])
        gain = float(row[9])
        if (frame in rows or start not in (41, 42) or sr != 12800 or den != 4 or enabled not in (0, 1)
                or enabled and not (0 <= index <= 511 and 0 <= gidx <= 3 and gain == (gidx+1)*.625/4)
                or not enabled and not (index == -1 and gidx == -1 and gain == 0)):
            raise ValueError(f"unexpected pitch trace at frame {frame}")
        lag = pitch + frac/den if enabled else None
        rows[frame] = dict(layout={41:"short", 42:"long"}[start], gain_start_bit=start,
                           core_rate_hz=sr, ltp_enabled=bool(enabled), pitch_index=index if enabled else None,
                           gain_index=gidx if enabled else None, gain=gain,
                           lag_samples=lag, hz=sr/lag if enabled else None)
    seen = set()
    for row in tagged(header_log, "TCXHDR"):
        frame, start, global_index, noise, allowed, enabled = map(int, row)
        if (frame in seen or frame not in rows or rows[frame]["gain_start_bit"] != start
                or rows[frame]["ltp_enabled"] != bool(enabled) or allowed != 1 or not 0 <= global_index < 128):
            raise ValueError(f"pitch and header traces disagree at frame {frame}")
        rows[frame]["global_gain_index"] = global_index
        seen.add(frame)
    if set(rows) != expected_frames or seen != expected_frames:
        raise ValueError("TCX parser events do not cover the expected historical supplied words")
    return rows


def load_trace(work):
    """Return (stock TCX row dict keyed by frame index, 16 kHz int16 PCM, provenance)."""
    work = Path(work)
    work.mkdir(exist_ok=True, parents=True)
    compressed = NOV / "programme.192.gz"
    release = json.loads((NOV / "replay.json").read_bytes())
    ref = release["streams"]["programme"]
    if digest(compressed) != ref["compressed_sha256"]:
        raise ValueError("published source hash differs")
    paths = {
        "pitch": (HERE.parent/"stock_trace.py", ROOT/"work/dec01-iq/tcx-ltp-pitch/stock/EVS_dec_trace"),
        "header": (HERE.parent.parent/"tcx-observed/verify.py", ROOT/"work/dec01-iq/tcx-observed/EVS_dec_trace"),
    }
    binaries = {key:tracer(module, key, cached, work) for key,(module,cached) in paths.items()}
    stock = ROOT / "work/evs_gcc_independent/EVS_dec"
    with tempfile.TemporaryDirectory(dir=work) as d:
        scratch = Path(d)
        stream = scratch / "programme.192"
        stream.write_bytes(gzip.decompress(compressed.read_bytes()))
        if digest(stream) != ref["g192_sha256"]:
            raise ValueError("decompressed reference hash differs")
        # The original stream, including bad frames, goes unchanged to each decoder.
        words = list(read_words(compressed))
        if len(words) != release["frame_slots"] or sum(not w for w in words) != ref["erased_frames"]:
            raise ValueError("release erasure pattern or frame count is inconsistent")
        expected_frames = {i for i,w in enumerate(words) if w and w[0] >= 0xfc}
        pcm_file, _ = decode(stock, stream, scratch, "stock", ref["pcm_sha256"])
        pdata = np.fromfile(pcm_file, "<i2")
        if len(pdata) != release["samples"]:
            raise ValueError("wrong historical sample count")
        logs = {}
        for key,binary in binaries.items():
            _, logs[key] = decode(binary, stream, scratch, key, ref["pcm_sha256"])
        rows = read_rows(logs["pitch"], logs["header"], expected_frames)
    provenance = dict(source_compressed_sha256=ref["compressed_sha256"], g192_sha256=ref["g192_sha256"],
                      stock_and_traces_pcm_sha256=ref["pcm_sha256"], pcm_sample_rate_hz=16000,
                      no_delay_cmp=True, pcm_sample_count=len(pdata), timeline_frames=len(words),
                      erased_frames=ref["erased_frames"], stock_tcx_rows=len(rows),
                      trace_layout_counts={layout:sum(r["layout"] == layout for r in rows.values())
                                           for layout in ("short","long")}, unmodified_decoder_sha256=digest(stock),
                      tracer_source_sha256={key:digest(module) for key,(module,_) in paths.items()},
                      trace_loader_sha256=digest(Path(__file__)))
    return rows, pdata, provenance
