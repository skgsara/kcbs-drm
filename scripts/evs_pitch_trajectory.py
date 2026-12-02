"""Fixed, bounded pitch-period smoothing for contiguous VOICED words."""
import numpy as np
from scipy.optimize import lsq_linear


_DENSE_LIMIT = 128


def estimate_trajectory(frames, low, high):
    """Return four continuous period estimates per word, in samples at 12.8 kHz."""
    frames, low, high = np.asarray(frames), np.asarray(low), np.asarray(high)
    if (frames.ndim != 1 or low.shape != (len(frames), 4) or high.shape != low.shape
            or not np.all(np.isfinite(low) & np.isfinite(high) & (low > 0) & (high >= low))
            or np.any(np.diff(frames) <= 0)):
        raise ValueError("expected ordered frame coordinates and four finite positive period intervals")
    center = (low + high) / 2
    estimates = center.copy()
    edges = np.r_[0, np.flatnonzero(np.diff(frames) != 1) + 1, len(frames)]
    for begin, end in zip(edges[:-1], edges[1:], strict=True):
        if end - begin > 1:
            part = slice(begin, end)
            estimates[part] = _fit_run(center[part], high[part] - low[part])
    return estimates


def _fit_run(center, width):
    # A separate fit per contiguous word run also isolates the numerical stopping criteria.
    radius = width.min(axis=1) / 2
    movable = radius > 0
    if not movable.any():
        return center
    prior_scale = np.maximum(1., width.mean(axis=1))
    prev, nex = center[:-1, -1], center[1:, 0]
    boundary_scale = np.sqrt(prev * nex) * np.expm1(np.log(2) * 1.5 / 12)
    if len(center) >= _DENSE_LIMIT:
        offsets = _fit_long_run(radius, prior_scale, boundary_scale, prev - nex)
        return center + offsets[:, None]
    # Diagonal prior and first differences give one weighted least-squares system.
    identity = np.eye(len(center))
    design = np.vstack((identity / prior_scale[:, None], np.diff(identity, axis=0) / boundary_scale[:, None]))
    target = np.r_[np.zeros(len(center)), (prev - nex) / boundary_scale]
    limits = radius[movable]
    fit = lsq_linear(design[:, movable], target, bounds=(-limits, limits), method="bvls", tol=1e-13)
    if not fit.success:
        raise ValueError(f"bounded pitch fit failed: {fit.message}")
    offsets = np.zeros(len(center))
    offsets[movable] = fit.x
    return center + offsets[:, None]


def _fit_long_run(radius, prior_scale, boundary_scale, boundary_target):
    """Solve the same box-constrained normal equations with linear storage."""
    prior = 1 / np.square(prior_scale, dtype=np.float64)
    weight = 1 / np.square(boundary_scale, dtype=np.float64)
    diagonal = prior.copy()
    diagonal[:-1] += weight
    diagonal[1:] += weight
    edge_target = weight * boundary_target
    rhs = np.zeros_like(diagonal)
    rhs[:-1] -= edge_target
    rhs[1:] += edge_target

    # The projected Jacobi update is a contraction in infinity norm: its
    # row sum is (diagonal - prior) / diagonal, or zero for a fixed row.
    # A residual <= (1 - q) * tolerance certifies the distance to the
    # unique optimum in core samples, with q the maximum such row sum.
    movable = radius > 0
    residual_limit = 1e-8 * np.min(prior[movable] / diagonal[movable])
    offsets = np.zeros_like(radius)
    for _ in range(100_000):
        candidate = rhs.copy()
        candidate[:-1] += weight * offsets[1:]
        candidate[1:] += weight * offsets[:-1]
        np.clip(candidate / diagonal, -radius, radius, out=candidate)
        if np.max(np.abs(candidate - offsets)) <= residual_limit:
            return candidate
        offsets = candidate
    raise ValueError("bounded long-run pitch fit did not reach its residual tolerance")
