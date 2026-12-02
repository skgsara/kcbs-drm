"""Conservative bounds for the Euclidean norm of eight pre-prediction TCX LSF lattice residuals (Hz)."""
from ast import literal_eval
from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np


@dataclass(frozen=True)
class Shells:
    width: int
    divisor: int
    starts: np.ndarray
    lower: np.ndarray
    upper: np.ndarray


def public_lattice(rom):
    """Parse only public tables in TS 26.443. No frame data enter these tables."""
    data = re.sub(r"/\*.*?\*/", "", Path(rom).read_text(), flags=re.S)
    def table(name):
        array = re.search(r"\b" + name + r"\s*\[[^=;]+?=\s*(\{.*?\})\s*;", data, re.S)
        if array is None:
            raise ValueError(name)
        return literal_eval(array[1].replace("{", "[").replace("}", "]").replace("f", ""))
    count = table("table_no_cv")
    vals, copies = table("vals"), table("no_vals_ind")
    result = {}
    for safe, bits, suffix in ((True, 26, ""), (False, 30, "_p")):
        branch = "SN" if safe else "pred"
        n = table("offset_lvq_modes_" + branch)[11]
        n += table("offset_in_lvq_mode_" + branch)[11][bits - table("min_lat_bits_" + branch)[11]]
        leaders = table("no_lead" + suffix)[n]
        scales = table("scales" + suffix)[n]
        std = np.sort(np.float32(table("sigma_MSLVQ" if safe else "sigma_p")[11][:8]))
        starts, lower, upper = [0], [0.0], [0.0]
        position = 1
        for nlead, scale in zip(leaders[:3], scales[:3], strict=True):
            for lead in range(nlead):
                coordinates = np.sort(np.repeat(np.float32(vals[lead][:len(copies[lead])]), copies[lead]))
                assert len(coordinates) == 8
                scaled = coordinates * np.float32(scale)
                # Match the two successive float32 products in deindex_lvq.
                smallest = np.linalg.norm((scaled * std[::-1]).astype(np.float64))
                largest = np.linalg.norm((scaled * std).astype(np.float64))
                starts.append(position)
                position += count[lead + 1] - count[lead]
                # Conservative margins for the float operation and norm rounding.
                lower.append(smallest * (1 - 1e-6))
                upper.append(largest * (1 + 1e-6))
        # Invalid quotient causes the decoder to set the residual vector to zero.
        starts.append(position)
        lower.append(0.0)
        upper.append(0.0)
        divisor = 1 + sum(count[l] for l in leaders[3:])
        result[safe] = Shells(bits, divisor, np.array(starts), np.array(lower), np.array(upper))
    return result


def norm_bounds(words, masks, tables):
    """Return four conditional intervals, trailing axes [short/long, AR/SN, low/high].

    Only FC..FF (13.2 kb/s SWB TCX20) with a received mode octet are eligible.
    Taking the smallest low and largest high over these four possibilities
    gives a guaranteed interval independently of both unavailable selectors.
    """
    words, masks = np.asarray(words), np.asarray(masks)
    if words.dtype != np.uint8 or words.shape != masks.shape or masks.dtype != np.bool_ or words.shape[-1] != 33:
        raise ValueError("need matching uint8 words and boolean masks with trailing size 33")
    shape = words.shape[:-1]
    w, m = words.reshape(-1, 33), masks.reshape(-1, 33)
    eligible = m[:, 0] & (w[:, 0] >= 0xfc)
    result = np.full((len(w), 2, 2, 2), np.nan)
    w = np.where(m[eligible], w[eligible], np.uint8(0))
    m = m[eligible]
    for window, lpc_start in enumerate((10, 11)):
        for safe, shell in tables.items():
            start = lpc_start + 1 + (4 if safe else 0)
            low = np.zeros(len(w), dtype=np.int64)
            unknown = np.zeros_like(low)
            for limb in (0, 15):
                size = min(15, shell.width - limb)
                for j in range(size):
                    octet, bit = divmod(start + limb + j, 8)
                    shift = limb + size - 1 - j
                    low |= (((w[:, octet] >> (7 - bit)) & 1).astype(np.int64) << shift)
                    unknown |= ((~m[:, octet]).astype(np.int64) << shift)
            a = np.searchsorted(shell.starts, low // shell.divisor, side="right") - 1
            b = np.searchsorted(shell.starts, (low | unknown) // shell.divisor, side="right") - 1
            lower = np.full(len(w), np.inf)
            upper = np.zeros(len(w))
            for region, (lo, hi) in enumerate(zip(shell.lower, shell.upper, strict=True)):
                hit = (a <= region) & (region <= b)
                lower = np.where(hit, np.minimum(lower, lo), lower)
                upper = np.where(hit, np.maximum(upper, hi), upper)
            result[eligible, window, int(safe), 0] = lower
            result[eligible, window, int(safe), 1] = upper
    return result.reshape(*shape, 2, 2, 2)
