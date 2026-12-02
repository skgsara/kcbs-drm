"""Seven-donor coarse spectral correction on the continuous native music word clock."""
from hashlib import file_digest
from numbers import Integral

import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_limits

import kcbs_music_waveform as baseline
from evs_direct_acoustics import scaled_innovation_energy
from evs_direct_gains import joint_gains
from evs_direct_gsc_envelope import gsc_envelope
from evs_direct_subframe_pitch import subframe_pitch
from evs_direct_tbe import superhighband_first_lsf, superhighband_gains
from evs_direct_tcx import tcx_envelope_fields
from evs_generic_pitch import generic_pitch_pairs
from evs_voiced_pitch_bounds import voiced_pitch_bounds

MODEL = baseline.DEFAULT_MODEL.with_name("kcbs-music-refinement-v1.npz")
MODEL_SHA256 = "abe3aedd90a4cfdfe9d762ead3e5c6ff744df6bff23ccd40b9d7eb5009e74fd9"
VISIBLE = baseline.VISIBLE
N_CATEGORIES, N_FIELDS = 37, 26
FEATURE_BLOCK = 1024


def load_model(path=MODEL):
    with path.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != MODEL_SHA256:
            raise ValueError("Incorrect music refinement model checksum")
        handle.seek(0)
        with np.load(handle, allow_pickle=False) as data:
            model = {name: data[name] for name in data.files}
    for value in model.values():
        value.setflags(write=False)
    return model


def ratio(numerator, denominator, fill=0.):
    return np.divide(numerator, denominator, out=np.full(numerator.shape, fill, dtype=float), where=denominator > 0)


def average(x):
    present = np.isfinite(x)
    return ratio(np.where(present, x, 0.).sum(axis=1), present.sum(axis=1), np.nan)


def frames(words):
    """Return the registered 37 mode/history indicators and 26 received acoustic fields."""
    words = np.where(VISIBLE, words, np.uint8(0))
    known = np.broadcast_to(VISIBLE, words.shape)
    mode = words[:, 0]
    family = mode >> 3
    flags = [np.eye(32)[family], ((mode >= 0xf8) & (mode < 0xfc))[:, None], (mode >= 0xfc)[:, None]]
    for lag in (1, 5, 15):
        equal = np.full(len(words), np.nan)
        equal[lag:] = family[lag:] == family[:-lag]
        flags.append(equal[:, None])

    _, energy = scaled_innovation_energy(words, known)
    _, pitch_gain, correction = joint_gains(words, known)
    _, _, hz = subframe_pitch(words, known)
    generic = generic_pitch_pairs(words, known)[:, :, 0]
    lo, hi, change = voiced_pitch_bounds(words, known)
    _, _, sub, frame = superhighband_gains(words, known)
    _, lsf = superhighband_first_lsf(words, known)
    with np.errstate(divide="ignore", invalid="ignore"):
        exact = np.log2(hz)
        generic_hz = np.log2(12800 / generic)
        voiced_lo = np.log2(12800 / hi[:, 0])
        voiced_hi = np.log2(12800 / lo[:, 0])
        sub = np.log10(sub)
        tbe = np.log10(frame)
    sub_mean = average(sub)
    acoustic = [
        energy, average(pitch_gain), average(correction), np.isfinite(hz).mean(axis=1), average(exact),
        .5 * (generic_hz[:, 0] + generic_hz[:, 1]), np.abs(generic_hz[:, 1] - generic_hz[:, 0]),
        .5 * (voiced_lo + voiced_hi), voiced_hi - voiced_lo, average(np.abs(change)), tbe,
        np.sqrt(average((sub - sub_mean[:, None]) ** 2)), lsf,
    ]
    for gains in gsc_envelope(words, known):
        acoustic.extend(average(gains[:, i:i+4]) for i in range(0, 16, 4))
    tcx = np.full((len(words), 5), np.nan)
    for i in np.flatnonzero(mode >= 0xfc):
        fields = tcx_envelope_fields(words[i], VISIBLE)
        for offset, stem in ((0, "gain_index"), (2, "noise_index")):
            low, high = fields[stem + "_low"], fields[stem + "_high"]
            tcx[i, offset:offset+2] = [(low + high) / 2, high - low]
        tcx[i, 4] = fields.get("ltp_enabled", np.nan)
    return np.column_stack(flags), np.column_stack((*acoustic, tcx))


def categorical(words, rows):
    columns = [words[:, 0].astype(np.int32)]
    width = 256
    for col in np.flatnonzero(VISIBLE)[1:]:
        for vals in (words[:, col] >> 4, words[:, col] & 15):
            columns.append(width + vals.astype(np.int32))
            width += 16
    ids = np.column_stack(columns)
    hot = sparse.csr_matrix((np.ones(ids.size), ids.ravel(), np.arange(len(words)+1)*len(columns)),
                            shape=(len(words), width))
    around = .5 * (hot[np.maximum(rows - 1, 0)] + hot[np.minimum(rows + 1, len(words) - 1)])
    return sparse.hstack((hot[rows], around), format="csr")


def feature_blocks(words, block_size=FEATURE_BLOCK):
    """Yield bounded direct features with the same cumulative sums as a whole-run fit."""
    widths = [N_CATEGORIES, N_CATEGORIES] + [N_FIELDS] * 5
    carry = np.zeros(sum(widths))
    for start in range(0, len(words), block_size):
        stop = min(start + block_size, len(words))
        lo, hi = max(0, start - 40), min(len(words), stop + 40)
        history = max(0, lo - 15)
        category, field = frames(words[history:hi])
        category, field = category[lo-history:], field[lo-history:]
        seen, valid = np.isfinite(category), np.isfinite(field)
        value = np.where(valid, field, 0.)
        both = valid[1:] & valid[:-1]
        change = np.where(both, np.abs(np.diff(value, axis=0)), 0.)
        total = np.column_stack((np.where(seen, category, 0.), seen, valid, value, value**2,
                                 np.pad(change, ((0, 1), (0, 0))), np.pad(both, ((0, 1), (0, 0)))))
        prefix = np.cumsum(np.vstack((carry, total)), axis=0, dtype=float)
        # Pass the exact whole-run prefix at the next block's first halo row.
        carry = prefix[max(0, stop - 40) - lo].copy()
        sums = np.split(prefix, np.cumsum(widths)[:-1], axis=1)
        rows = np.arange(start, stop) - lo
        output = []
        for radius in (10, 40, 2):
            left, right = np.maximum(0, rows - radius), np.minimum(hi - lo, rows + radius + 1)
            length = (right - left)[:, None]
            count = sums[2][right] - sums[2][left]
            mean = ratio(sums[3][right] - sums[3][left], count)
            if radius == 2:
                output.extend((value[rows], valid[rows], mean, count / length))
                continue
            variance = ratio(sums[4][right] - sums[4][left], count) - mean**2
            output.extend((ratio(sums[0][right] - sums[0][left], sums[1][right] - sums[1][left]),
                           count / length, mean, np.sqrt(np.maximum(0., variance)),
                           ratio(sums[5][right-1] - sums[5][left], sums[6][right-1] - sums[6][left])))
        yield categorical(words[lo:hi], rows), np.column_stack(output)


def predict_run(words, model):
    """Store only 26 float64 coefficients per native word between the two passes."""
    result = np.empty((len(words), N_FIELDS))
    cursor = 0
    for cats, dense in feature_blocks(words):
        z = np.clip((dense - model["mean"]) / model["scale"], -5., 5.)
        hidden = np.tanh(z @ model["random_coeff"] + model["random_bias"])
        width = cats.shape[1]
        result[cursor:cursor+len(dense)] = (cats @ model["coeff"][:width] +
            np.column_stack((z, hidden)) @ model["coeff"][width:] + model["intercept"])
        cursor += len(dense)
    return result


def render_block(words, coords, model, refinement, projected):
    _, bands = baseline._predict_bands(words, model)
    spectrum = baseline._analysis(baseline._prior_wave(bands, coords))
    magnitude, phase = np.abs(spectrum), baseline._phase(spectrum)
    coarse = np.log1p(magnitude[:, 1:160]) @ model["projector"]
    predicted = projected @ refinement["basis"].T
    coarse[1::2] += .65 * (np.clip(predicted - coarse[1::2], -np.log(4.), np.log(4.)) @ model["projector"])
    coarse[2:-1:2] = (coarse[1:-2:2] + coarse[3::2]) * .5
    magnitude[:, 1:160] = np.maximum(0., np.expm1(coarse))
    step, w2 = baseline.STEP, baseline.SCORE_WINDOW**2
    norm = np.zeros((len(spectrum) + 1) * step)
    norm[:-step] = np.tile(w2[:step], len(spectrum))
    norm[step:] += np.tile(w2[step:], len(spectrum))
    for _ in range(baseline.GL_ITERATIONS):
        phase = baseline._phase(baseline._analysis(baseline._inverse(magnitude * phase, norm)))
    wave = baseline._inverse(magnitude * phase, norm)
    return np.clip(np.rint(wave), -32768, 32767).astype("<i2").reshape(-1, baseline.HOP)


def iter_run(words, coords, models, *, max_block_frames=512):
    """Render complete direct words on one contiguous, nonnegative int64 native timeline."""
    words, coords = np.asarray(words), np.asarray(coords)
    if (words.ndim != 2 or words.shape[1] != 33 or words.dtype != np.uint8 or coords.shape != (len(words),)
            or coords.dtype != np.int64 or np.any(coords < 0) or np.any(np.diff(coords) != 1)):
        raise ValueError("Expected uint8[N,33] words and contiguous nonnegative int64 native coordinates")
    if isinstance(max_block_frames, bool) or not isinstance(max_block_frames, Integral) or max_block_frames < 1:
        raise ValueError("max_block_frames must be a positive integer")
    base, refinement = models
    with threadpool_limits(limits=1, user_api="blas"):
        projected = predict_run(words, refinement)
    for start in range(0, len(words), max_block_frames):
        stop = min(start + max_block_frames, len(words))
        lo, hi = max(0, start - baseline.HALO_FRAMES), min(len(words), stop + baseline.HALO_FRAMES)
        with threadpool_limits(limits=1, user_api="blas"):
            pcm = render_block(words[lo:hi], coords[lo:hi], base, refinement, projected[lo:hi])
        yield pcm[start-lo:stop-lo].copy()
