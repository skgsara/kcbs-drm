"""Local physical field features for the fixed station speech-envelope model."""
import shutil
from zipfile import ZipFile

import numpy as np

from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_fec import generic_fec_class
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_gsc_envelope import gsc_envelope
from evs_direct_lsf import midpoint_lsf_weights
from evs_generic_pitch import generic_pitch_pairs
from evs_gsc_codebooks import LOW_SHAPE_1, LOW_SHAPE_2, MEAN_CODEBOOK
from evs_pitch_trajectory import estimate_trajectory
from evs_voiced_pitch_bounds import voiced_pitch_bounds


def map_arrays(archive, directory, names):
    """Stream only the requested receiver arrays to mmap-backed storage."""
    directory.mkdir()
    result = {}
    with ZipFile(archive) as source:
        for name in names:
            path = directory / (name + ".npy")
            with source.open(path.name) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=256 * 1024)
            result[name] = np.load(path, mmap_mode="r", allow_pickle=False)
    return result


def bounds(data, start, stop):
    ticks = data["ticks"]
    left = int(ticks.searchsorted(start // 20))
    right = int(ticks.searchsorted((stop - 1) // 20, side="right"))
    return slice(left, right)


def sparse_rows(data, start, stop):
    block = bounds(data, start, stop)
    coordinates = 20 * data["ticks"][block] + data["slots"][block]
    use = np.flatnonzero((coordinates >= start) & (coordinates < stop))
    return block.start + use, coordinates[use] - start


class NativeObservations:
    def __init__(self, raw, endpoints, voiced, directory):
        self.raw = map_arrays(raw, directory/"slots", ("ticks", "direct_octets", "direct_octet_mask"))
        self.endpoints = map_arrays(endpoints, directory/"endpoints", ("ticks", "slots", "origin", "lower_hz", "upper_hz"))
        self.voiced = map_arrays(voiced, directory/"pitch", ("ticks", "slots", "estimated_lag_samples",
                                "run_first_coordinate", "run_last_coordinate"))

    def words(self, start, stop):
        block = bounds(self.raw, start, stop)
        coords = (20*self.raw["ticks"][block, None] + np.arange(20)).ravel()
        use = (coords >= start) & (coords < stop)
        index = coords[use] - start
        words = np.zeros((stop-start, 33), dtype=np.uint8)
        mask = np.zeros_like(words, dtype=bool)
        words[index] = self.raw["direct_octets"][block].reshape(-1,33)[use]
        mask[index] = self.raw["direct_octet_mask"][block].reshape(-1,33)[use]
        words[~mask] = 0
        return words, mask

    def segment(self, first, stop):
        # The research fit began each WAV independently. Drop any endpoint
        # prediction at its leading edge that depended on a previous WAV.
        anchor = stop
        for start in range(first, stop, 1024):
            rows, local = sparse_rows(self.endpoints, start, min(start+1024, stop))
            origins = self.endpoints["origin"][rows]
            fresh = (origins == 1) | ((origins == 2) & (start+local > first))
            if fresh.any():
                anchor = int(start + local[np.flatnonzero(fresh)[0]])
                break
        # Interior contiguous fits are already present in the radio report.
        # Only a voiced run crossing a WAV boundary needs to be fitted again.
        cut_runs = {}
        for edge in (first, stop-1):
            rows, _ = sparse_rows(self.voiced, edge, edge+1)
            if len(rows):
                begin = int(self.voiced["run_first_coordinate"][rows[0]])
                end = int(self.voiced["run_last_coordinate"][rows[0]]) + 1
                if begin < first or end > stop:
                    a, b = max(first,begin), min(stop,end)
                    if a not in cut_runs:
                        w,m = self.words(a,b)
                        lo,hi,_ = voiced_pitch_bounds(w,m)
                        cut_runs[a] = estimate_trajectory(np.arange(a,b),lo,hi)[:,-1]
        return anchor, cut_runs

    def features(self, start, stop, anchor, cut_runs):
        words,mask = self.words(start,stop)
        rows, local = sparse_rows(self.endpoints,start,stop)
        keep = start+local >= anchor
        lower = np.full((len(words),16), np.nan, dtype=np.float32)
        upper = np.full_like(lower,np.nan)
        lower[local[keep]] = self.endpoints["lower_hz"][rows[keep]]
        upper[local[keep]] = self.endpoints["upper_hz"][rows[keep]]
        rows, local = sparse_rows(self.voiced,start,stop)
        period = np.full(len(words),np.nan)
        period[local] = self.voiced["estimated_lag_samples"][rows,-1]
        for a,values in cut_runs.items():
            lo,hi = max(start,a), min(stop,a+len(values))
            if lo < hi:
                period[lo-start:hi-start] = values[lo-a:hi-a]
        return local_features(words,mask,lower,upper,period),mask.any(axis=1)


def gain_features(words, masks):
    bits = np.unpackbits(words, axis=1)
    known = np.repeat(masks, 8, axis=1)
    family = words[:, 0] & 252
    b = words[:, 5]
    n = len(b)
    result = np.full((n, 9), np.nan)
    inactive = (family == 0x74) & masks[:, 0] & masks[:, 5]
    band = b & 15
    noisy = (family == 0x68) & masks[:, 0] & masks[:, 5] & ((b & 128) != 0)
    layouts = ((48, inactive & (band == 0)), (72, inactive & (band >= 1) & (band <= 10) & ((b & 16) == 0)),
               (156, noisy & (((b>>3) & 15) >= 1) & (((b>>3) & 15) <= 10)))
    for start, active in layouts:
        ii = np.flatnonzero(active)
        for offset, width, book, cols in ((0, 6, MEAN_CODEBOOK[:, None], slice(0, 1)),
                                          (6, 6, LOW_SHAPE_1, slice(1, 5)), (12, 5, LOW_SHAPE_2, slice(5, 9))):
            # Public 13.2 kbit/s SWB index order in lib_com/gs_gains.c.
            b0 = start+offset
            place = 1 << np.arange(width-1, -1, -1)
            val = bits[ii, b0:b0+width] @ place
            mask = known[ii, b0:b0+width] @ place
            for mk, v in np.unique(np.c_[mask, val & mask], axis=0):
                if mk:
                    keep = (mask == mk) & ((val & mask) == v)
                    rows = book[(np.arange(len(book)) & mk) == v]
                    result[ii[keep], cols] = rows.mean(axis=0)
    return result


def local_features(w, m, low, high, period):
    family = w[:, 0] & 252
    mode = w[:, 0] >> 3
    families = m[:, 0, None] & (mode[:, None] == np.arange(32))
    fec = generic_fec_class(w, m)
    _, energy = scaled_innovation_energy(w, m)
    _, lsf = midpoint_lsf_weights(w, m)
    g = joint_gain_bounds(w, m)
    relative, absolute = gsc_envelope(w, m)
    base = gain_features(w, m)
    pitched = np.isfinite(period)
    generic = generic_pitch_pairs(w, m)[:, :, -1]
    exact = np.isfinite(generic).all(1) & (generic[:, 0] == generic[:, 1])
    period[exact] = generic[exact, 0]
    support = m[:, 0] & m[:, 6] & m[:, 5] & (family == 0xfc)
    early = (w[:, 5] & 127).astype(float)
    late = 2*(w[:, 5] & 63) + (w[:, 6]>>7)
    tcx = np.where(support, .5*(early+late), np.nan)
    group = np.column_stack((energy, period, tcx, base, relative[:, :8], absolute[:, 8:12],
                             g.pitch_mean, g.correction_mean))
    mode_features = np.column_stack((families, fec[:, None] == np.arange(4), m.mean(1)))
    compact = np.column_stack((mode_features, placeholders(group)))
    # Current endpoint intervals are in Hz. Midpoint and width can differ
    # meaningfully even if the endpoints span several neighboring formants.
    fine = placeholders(np.column_stack((lsf, .5*(low+high), high-low, g.visible_bits)))
    return np.column_stack((compact, fine)), compact, pitched | exact


def placeholders(values):
    return np.column_stack((np.nan_to_num(values), np.isfinite(values)))
