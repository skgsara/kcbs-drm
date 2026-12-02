"""Match a fixed public-codec trajectory across 0.1-second native time bins."""
import numpy as np
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import uniform_filter1d

from kcbs_music_repeat_rate import design


BINS = 105
GROUPS = (slice(0, 64), slice(64, 232), slice(232, 268))


def features(coords, words):
    if np.any(np.diff(coords) <= 0) or not len(coords):
        raise ValueError("Expected ordered, nonempty native coordinates")
    # Use direct bits and physical lag occupancy from the public receiver design.
    generated, _, _ = design(words)
    bit_columns = generated[:, 22+8:22+176]
    pitch_columns = generated[:, 22+176:22+176+36]
    mode = np.eye(64, dtype=np.float32)[words[:, 0] >> 2]
    rows = np.column_stack((mode, bit_columns, pitch_columns)).astype(np.float64)
    # Anchor each scan to its own first five-word boundary. No gap compaction.
    origin = (int(coords[0]) // 5) * 5
    bins = (coords - origin) // 5
    counts = np.bincount(bins)
    valid = counts >= 3
    packed = np.zeros((len(counts), rows.shape[1]))
    np.add.at(packed, bins, rows)
    packed /= np.maximum(counts, 1)[:, None]
    packed[~valid] = 0
    def local_mean(size):
        values = uniform_filter1d(packed, size, axis=0, mode="constant")
        total = uniform_filter1d(valid.astype(float), size, mode="constant")
        return values / np.maximum(total, 1/size)[:, None]
    result = local_mean(3) - local_mean(21)
    result[~valid] = 0
    return result, valid, origin


class Scan:
    def __init__(self, features, valid):
        self.length = len(features)
        self.size = next_fast_len(self.length + BINS - 1)
        self.n = max(self.length-BINS+1,0)
        if self.n < 1:
            raise ValueError("Source too short")
        self.support = (np.convolve(valid.astype(int), np.ones(BINS,dtype=int), mode="valid") >= 95)
        self.valid_fft = rfft(valid, n=self.size)
        self.frequency = rfft(features, n=self.size, axis=0)
        self.norm = []
        for columns in GROUPS:
            power = np.square(features[:, columns]).sum(axis=1)
            self.norm.append(np.convolve(power, np.ones(BINS), mode="valid"))

    def correlations(self, template):
        # Convolution with reversed temporal filters, then retain only full-overlap points.
        q_fft = rfft(template[::-1], n=self.size, axis=0)
        result = np.zeros(self.n)
        keep = slice(BINS-1, self.length)
        for columns, x_power in zip(GROUPS, self.norm):
            dot = np.einsum("ij,ij->i", self.frequency[:,columns], q_fft[:,columns])
            xy = irfft(dot, n=self.size)[keep]
            q_power = np.square(template[:, columns]).sum(axis=1)
            overlap_power = irfft(self.valid_fft * rfft(q_power[::-1], n=self.size), n=self.size)[keep]
            denom = np.sqrt(np.maximum(x_power * overlap_power, 0))
            result += np.divide(xy, denom, out=np.zeros_like(xy), where=denom>1.e-9) / len(GROUPS)
        result[~self.support] = -np.inf
        return result


def trailing_best(score, offsets):
    best = np.full_like(score, -np.inf)
    when = np.zeros(len(score), dtype=int)
    for k in offsets:
        if k >= len(score):
            continue
        newer = score[k:] > best[:-k]
        best[:-k][newer] = score[k:][newer]
        when[:-k][newer] = np.flatnonzero(newer) + k
    return best, when


def sequence(score):
    middle, im = trailing_best(score, range(139, 154))
    later_offsets = [x for base in (309,456,629) for x in range(base-8, base+9)]
    # 45.55 +/- 0.8 seconds on a 0.1-second grid allows 44.8 through 46.3.
    later_offsets = [x for x in later_offsets if any(abs(x/10-t)<.800001 for t in (30.90,45.55,62.90))]
    late, il = trailing_best(score, sorted(later_offsets))
    all_scores = np.minimum(score, np.minimum(middle, late))
    first = int(np.argmax(all_scores))
    if not np.isfinite(all_scores[first]):
        raise ValueError("No fully supported triple")
    indexes = [first, int(im[first]), int(il[first])]
    return float(all_scores[first]), indexes, [float(score[x]) for x in indexes]


def assay(scan, correct, wrong, other=None):
    scores = scan.correlations(correct)
    value, at, each = sequence(scores)
    competitor, rivals, _ = sequence(scan.correlations(wrong))
    rng = np.random.default_rng(2026120714)
    null = []
    blocks = correct.reshape(21,5,-1)
    for _ in range(199):
        scrambled = blocks[rng.permutation(21)].reshape(BINS,-1)
        null.append(sequence(scan.correlations(scrambled))[0])
    null = np.asarray(null)
    q = float((1 + np.count_nonzero(null>=value))/200)
    result = dict(score=value, starts_seconds=(np.array(at)/10).tolist(), phrase_scores=each,
                  single_best_seconds=int(np.argmax(scores))/10,
                  wrong_score=competitor, wrong_starts_seconds=(np.array(rivals)/10).tolist(),
                  null_n=len(null), null_median=float(np.median(null)), null_max=float(max(null)),
                  null_at_least_observed=int((null>=value).sum()), p=q,
                  supported_origins=int(scan.support.sum()), full_phrase_origins=scan.n,
                  passed_statistics=value>0 and value>competitor and q<=.01)
    if other is not None:
        extra_score,where,_ = sequence(scan.correlations(other))
        result["same_tune_different_service"] = dict(score=extra_score,starts_seconds=(np.array(where)/10).tolist())
    return result
