"""Differential rank-set checks with synthetic inputs and the stock TS 26.443 decoder."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ranks import candidates


HERE = Path(__file__).resolve().parent
SRC = HERE.parents[5] / "work/ref/evs/src/c-code"
FIRST = 268435455


def compile_stock(dest):
    units = ["lib_com/" + n for n in ("bitstream", "tools", "pvq_com", "index_pvq_opt", "rom_com",
                                        "basop_util", "basop32", "basop_mpy", "range_com", "enh1632")]
    units += ["lib_dec/range_dec", "lib_dec/pvq_decode"]
    subprocess.run(["cc", "-std=gnu99", "-O1", "-ffunction-sections", "-fdata-sections",
                    *["-I" + str(SRC / d) for d in ("lib_com", "lib_enc", "lib_dec")],
                    HERE / "stock_rank.c", *[SRC / (u + ".c") for u in units if (SRC / (u + ".c")).is_file()],
                    "-Wl,--gc-sections", "-Wl,--wrap=mpvq_decode_vec", "-lm", "-o", dest], check=True)


def stock(binary, start, code, trailer, fifth):
    records = np.zeros((len(code), 6), np.uint8)
    records[:, :4] = ((code[:, None] >> np.array([24, 16, 8, 0])) & 255)
    records[:, 4] = trailer
    records[:, 5] = fifth
    raw = subprocess.run([binary, str(start)], input=records.tobytes(), stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, ">u2")


def control(binary, start, step, size, rng):
    nraw = 4 if start == 74 else 0
    ranks = np.arange((FIRST-1)//step+1)
    low = (np.arange(16)[:, None] * FIRST + ranks * step).ravel()
    codes = np.unique(np.clip(np.concatenate([low-1, low, low+1, [16*FIRST-1, 16*FIRST, 2**32-1]]), 0, 2**32-1))
    suffix = rng.integers(256, size=len(codes), dtype=np.uint8)
    forward_byte = rng.integers(256, size=len(codes), dtype=np.uint8)
    clear = stock(binary, start, codes, suffix, forward_byte)
    assert np.array_equal(clear, stock(binary, start, codes, suffix, 255-forward_byte))
    # Every arithmetic cell boundary and its two neighbours are explicitly tested
    # under a fully clear mask. Each candidate call should produce exactly one rank.
    word = np.zeros((len(codes), 33), np.uint8)
    bits = np.unpackbits(word, axis=1)
    bits[:, start:start+32] = (codes[:, None] >> np.arange(31, -1, -1)) & 1
    word = np.packbits(bits, axis=1)
    word[:, 28] = suffix
    actual = candidates(word, np.ones_like(word, dtype=bool), start)
    assert all(len(a) == 1 and a[0] == t for a, t in zip(actual, clear))

    # Enumerate the full finite set of stock outcomes for synthetic partial receipts,
    # including the two disconnected unobserved runs of the ordinary direct mask.
    count = 0
    all_cases = 0
    erasure_cases = 0
    for i in range(34):
        w = rng.integers(256, size=(1, 33), dtype=np.uint8)
        k = np.array([np.arange(33) % 3 != 1])
        if i == 0:
            w.fill(0)
        if i == 1:
            w.fill(255)
        if i >= 30:
            # Clear auxiliary control masks with a different isolated erased octet.
            k.fill(True)
            k[0, start//8 + (i-30)] = False
            erasure_cases += 1
        b = np.unpackbits(w)[start:start+32]
        mask = np.repeat(k[0], 8)[start:start+32]
        base = np.sum((b & mask).astype(np.int64) << np.arange(31, -1, -1))
        missing = 31 - np.flatnonzero(~mask)
        states = np.full(1 << len(missing), base, dtype=np.int64)
        counter = np.arange(len(states))
        for bit, shift in enumerate(missing):
            states |= ((counter >> bit) & 1) << shift
        tr = [int(w[0, 28])] if k[0, 28] else (np.arange(1 << nraw) << 1)
        states = np.repeat(states, len(tr))
        trailers = np.tile(tr, len(states)//len(tr))
        oracle = np.unique(stock(binary, start, states, trailers, rng.integers(256, size=len(states))))
        got = candidates(w, k, start)[0]
        assert np.array_equal(got, oracle)
        w[~k] ^= 255
        assert np.array_equal(candidates(w, k, start)[0], got)
        count += len(states)
        all_cases += 1
    blank = np.zeros((1, 33), np.uint8)
    assert np.array_equal(candidates(blank, np.zeros_like(blank, dtype=bool), start)[0], np.arange(size))
    return dict(fully_observed_boundary_codes=len(codes), boundary_fifth_byte_flips=len(codes),
                exhaustive_masks=all_cases, alternate_erasure_masks=erasure_cases,
                stock_completions_across_masks=count, absent_byte_corruptions=all_cases,
                all_erased_candidate_count=size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rng = np.random.default_rng(261443)
    with TemporaryDirectory() as d:
        binary = Path(d) / "stock-rank"
        compile_stock(binary)
        report = {str(start): control(binary, start, step, size, rng)
                  for start, step, size in ((74, 1560671, 2736), (98, 1048575, 256))}
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
