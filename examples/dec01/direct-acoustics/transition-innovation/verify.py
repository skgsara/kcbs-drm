"""Replay the physically observed transition innovation and check a separate stock trace."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

from observer import HERE, ROOT, STOCK, build
sys.path[:0] = [str(ROOT / "scripts"), str(HERE.parent / "transition-glottal/waveform")]
import sources
from evs_transition_innovation import transition_innovation, _MODE_CLASSES, _LAYOUTS
from impulses import first_subframe


def count(words, mask, samples, exact, bounds):
    rows = mask[:, 0] & np.isin(words[:, 0], list(_MODE_CLASSES))
    if np.any(exact[~rows]) or np.any(samples[~exact]):
        raise ValueError("invalid missing-sample sentinel")
    nonzero = samples != 0
    mode_counts = {}
    for mode in _MODE_CLASSES:
        selected = mask[:, 0] & (words[:, 0] == mode)
        values = nonzero[selected]
        mode_counts[f"{mode:02x}"] = dict(words=int(selected.sum()),
            words_with_nonzero=int(values.any(axis=(1,2)).sum()),
            nonzero_by_subframe=values.sum(axis=(0,2)).tolist())
    return dict(transition_words=int(rows.sum()), words_with_nonzero=int(nonzero.any(axis=(1,2)).sum()),
                known=int(exact.sum()), zero=int((exact & ~nonzero).sum()), nonzero=int(nonzero.sum()),
                by_mode=mode_counts, frames_61_with_bounded_center=len(bounds["source_row_61"]),
                frames_61_with_unique_center=int((bounds["center_mask"].sum(axis=1) == 1).sum()),
                frames_61_exact_sign=int((bounds["sign_bit"] >= 0).sum()),
                frames_61_exact_gain=int((bounds["gain_index"] >= 0).sum()),
                frames_00_prototype=len(bounds["source_row_00"]),
                frames_00_entire_adaptive_subframe_certified=int(bounds["post_exact"].all(axis=1).sum()),
                certified_00_post_adaptation_samples=int(bounds["post_exact"].sum()))


def check_source(name, executable, work):
    source = sources.INPUTS[name]
    stream = (sources.A1_DATA if name in sources.A1 else sources.SEOUL_DATA) / name / "speech.192"
    stream_hash, pcm_hash = sources.REFERENCE_HASHES[name]
    sources.verify(stream, stream_hash)
    # Only direct bit columns from A1 or the native Seoul radio projection go into inference.
    words = sources._words(name, source)
    mask = np.broadcast_to(sources.DIRECT, words.shape)
    samples, exact = transition_innovation(words, mask)
    bounds = first_subframe(words, mask)
    rows_00 = {r:i for i, r in enumerate(bounds["source_row_00"])}
    rows_61 = {r:i for i, r in enumerate(bounds["source_row_61"])}
    report = count(words, mask, samples, exact, bounds)
    trace = work / (name + ".trace")
    pcm = work / "observed.pcm"
    with trace.open("wb") as f:
        subprocess.run([executable, "-q", "32", stream, pcm], stdout=subprocess.DEVNULL,
                       stderr=f, check=True)
    sources.verify(pcm, pcm_hash)
    fcb_seen, impulse_seen = set(), set()
    tc_seen = Counter()
    trace_hash = sha256()
    for line in trace.open("rb"):
        tokens = line.split()
        if not tokens or tokens[0] not in (b"FCB", b"IMP"):
            continue
        f, tc, start_sample, start_bit = map(int, tokens[1:5])
        if f >= len(words):
            continue  # Full original stock decoder history, first minute of each Seoul source evaluated.
        mode = int(words[f, 0])
        if mode not in _MODE_CLASSES:
            continue
        if tc not in _MODE_CLASSES[mode]:
            raise ValueError("stock classified outside receiver layout group")
        trace_hash.update(line)
        if tokens[0] == b"FCB":
            sf = start_sample // 64
            width = int(tokens[5])
            if (f,sf) in fcb_seen or start_sample % 64 or _LAYOUTS[tc][sf] != (start_bit,width):
                raise ValueError("unexpected or duplicate algebraic index boundary")
            vector = np.asarray(tokens[6:], dtype=np.int8)
            if vector.shape != (64,):
                raise ValueError("wrong stock subframe length")
            np.testing.assert_array_equal(vector[exact[f,sf]], samples[f,sf,exact[f,sf]])
            fcb_seen.add((f,sf))
            continue
        lag, frac, shape, pos, sign, gain = map(int, tokens[5:11])
        expected_impulse_start = {1:64, 2:61, 3:61, 4:60, 64:91, 128:128, 192:171}
        if (f in impulse_seen or start_bit != expected_impulse_start[tc]
                or start_sample != (tc if tc >= 64 else 0)):
            raise ValueError("unexpected or duplicate glottal event")
        impulse_seen.add(f)
        tc_seen[tc] += 1
        if mode == 0x61:
            i = rows_61[f]
            if (not bounds["center_mask"][i,pos] or bounds["sign_bit"][i] not in (-1,sign)
                    or bounds["gain_index"][i] not in (-1,gain) or (lag,frac) != (64,0)):
                raise ValueError("position/gain/sign/lag outside direct 0x61 bounds")
        if mode in (0x62,0x63):
            j = rows_00[f]
            post = np.array([float.fromhex(x.decode()) for x in tokens[11:]], dtype=np.float32)
            valid = bounds["post_exact"][j]
            np.testing.assert_array_equal(post[valid].view(np.uint32), bounds["prototype"][j,valid].view(np.uint32))
    frames = set(np.flatnonzero(np.isin(words[:, 0], list(_MODE_CLASSES))))
    if impulse_seen != frames or len(fcb_seen) != 4*len(frames) or {f for f,s in fcb_seen} != frames:
        raise ValueError("incomplete stock trace")
    report.update(frames=len(words), stock_layout_counts={str(k):v for k,v in sorted(tc_seen.items())},
                  stock_subframes=len(fcb_seen), source_sha256=source.word_file_sha256,
                  full_stock_stream_sha256=stream_hash, full_stock_pcm_sha256=pcm_hash,
                  matched_stock_trace_sha256=trace_hash.hexdigest())
    return report


def coverage():
    release = json.loads((ROOT / "examples/receiver-control/estimated-speech/replays.json").read_text())
    base = ROOT / "work/dec02-spectrum"
    output = {}
    for name in ("3205", "6140", "nov19", "nov28"):
        run = (base / "simulcast-validation/receiver-estimated" if name == "nov28"
               else base / "receiver" / (name+"-estimated") / "diversity")
        path = run / "transport/direct-slots.npz"
        receipt = release[name]
        sources.verify(path, receipt["projection_sha256"])
        with np.load(path, allow_pickle=False) as data:
            mask = data["direct_octet_mask"].reshape(-1,33)
            words = np.where(mask, data["direct_octets"].reshape(-1,33), np.uint8(0))
        if np.any(mask[:,~sources.DIRECT]):
            raise ValueError("native projection contains unexpected octet")
        samples, known = transition_innovation(words, mask)
        report = count(words, mask, samples, known, first_subframe(words, mask))
        complete = mask[:,sources.DIRECT].all(axis=1)
        report.update(grid_slots=len(words), mode_observed=int(mask[:,0].sum()),
                      all_22_observed=int(complete.sum()), complete_transition_words=int(
                          (complete & np.isin(words[:,0], list(_MODE_CLASSES))).sum()),
                      source_sha256=receipt["source_sha256"], projection_sha256=receipt["projection_sha256"])
        output[name] = report
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    executable = build(args.work)
    controls = {name:check_source(name, executable, args.work) for name in sources.SOURCES}
    paths = [Path(__file__).resolve(), HERE/"impulses.py", HERE/"observer.py", HERE/"observe.c",
             ROOT/"scripts/evs_transition_innovation.py", ROOT/"scripts/evs_direct_partial_pulses.py",
             ROOT/"scripts/evs_direct_pulses.py", ROOT/"scripts/evs_transition_glottal.py",
             ROOT/"scripts/evs_direct_acoustics.py", Path(sources.__file__),
             *(STOCK/p for p in ("lib_dec/transition_dec.c", "lib_dec/dec_tran.c", "lib_dec/lp_exc_d.c",
                                 "lib_dec/inov_dec.c", "lib_dec/dec4t64.c", "lib_com/pred_lt4.c",
                                 "lib_com/cnst.h", "lib_com/rom_com.c"))]
    result = dict(quantity="Unshaped algebraic innovation sample in codec pulse units, 12.8 kHz",
                  stock_unit="3GPP TS 26.443 float", controls=controls, received=coverage(),
                  sha256={str(x.relative_to(ROOT)):sources.file_hash(x) for x in paths})
    args.result.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
