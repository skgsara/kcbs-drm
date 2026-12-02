"""Acoustic log-band correction from received TCX20 lattice-limb fragments."""
import numpy as np
from scipy import sparse
from sklearn.linear_model import Ridge


def _limb_tokens():
    received = set(range(16, 32)) | {40}
    tokens = set()
    for start in (10, 11):
        for trained_width in (0, 4):
            lattice = start + 1 + trained_width
            for low, high in ((lattice, lattice + 15), (lattice + 15, start + 31)):
                positions = sorted(received.intersection(range(low, high)))
                if not positions:
                    continue
                tokens.add(tuple(positions[:8]))
                tokens.add(tuple(positions[-8:]))
                if np.any(np.diff(positions) != 1):
                    order = [j for pair in zip(positions, reversed(positions)) for j in pair]
                    ends = list(dict.fromkeys(order))[:8]
                    tokens.add(tuple(sorted(ends)))
    return tuple(sorted(tokens))


TOKENS = _limb_tokens()


def design(words):
    """Categorical observations in one contiguous run, in physical frame order."""
    tcx = words[:, 0] >= 0xfc
    column, row, start = [], [], 0
    positions = np.arange(len(words))
    for delay in range(-2, 3):
        neighbor = positions + delay
        valid = tcx & (neighbor >= 0) & (neighbor < len(words))
        target = np.flatnonzero(valid)
        target = target[tcx[neighbor[target]]]
        context = words[neighbor[target]]
        for bits in TOKENS:
            group = np.zeros(len(target), np.int32)
            for bit in bits:
                byte, offset = divmod(bit, 8)
                group = 2 * group + ((context[:, byte] >> (7 - offset)) & 1)
            row.append(target)
            column.append(start + group)
            start += 2 ** len(bits)
    coord = (np.concatenate(row), np.concatenate(column))
    return sparse.csr_matrix((np.ones(len(coord[0]), np.float32), coord), shape=(len(words), start))


def fit_correction(donors, base_predictions, labels, low_bands):
    matrices, residuals = [], []
    for donor, initial, target in zip(donors, base_predictions, labels, strict=True):
        eligible = donor.words[:, 0] >= 0xfc
        residual = (target - initial)[eligible][:, low_bands]
        residual -= residual.mean(axis=1, keepdims=True)
        residuals.append(residual)
        matrices.append(design(donor.words)[eligible])
    x = sparse.vstack(matrices, format="csr")
    fit = Ridge(alpha=50., fit_intercept=False, solver="lsqr", max_iter=500, tol=1e-5)
    return fit.fit(x, np.concatenate(residuals))


def corrections(fit, words, runs):
    n = fit.coef_.shape[0]
    result = np.zeros((len(words), n), np.float32)
    for run in runs:
        result[run] = fit.predict(design(words[run]))
    result -= result.mean(axis=1, keepdims=True)
    np.clip(result, -np.log(2), np.log(2), out=result)
    result -= result.mean(axis=1, keepdims=True)
    return result


def shift_within_mode(values, mode):
    result = values.copy()
    for kind in range(0xfc, 0x100):
        rows = np.flatnonzero(mode == kind)
        if len(rows) > 1:
            result[rows] = values[np.roll(rows, len(rows) // 2)]
    return result
