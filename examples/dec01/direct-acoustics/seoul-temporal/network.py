"""NumPy temporal convolution model for 32 acoustic bands from directly observed fields."""
import hashlib

import numpy as np


CONTINUOUS = 315
OCTETS = 6
EMBED = 8
HIDDEN = 48
BANDS = 32
DILATIONS = (1, 2, 4, 8)


def _taps(hidden, dilation):
    """At center t use [h(t-d), h(t), h(t+d)], with zero beyond each sequence."""
    batch, steps, width = hidden.shape
    tap = np.zeros((batch, steps, 3, width), dtype=hidden.dtype)
    tap[:, :, 1] = hidden
    if steps > dilation:
        tap[:, dilation:, 0] = hidden[:, :-dilation]
        tap[:, :-dilation, 2] = hidden[:, dilation:]
    return tap.reshape(batch * steps, 3 * width)


class TemporalModel:
    """Input octet columns are 0, 2, 3, 5, 6, 8, in that order. Context radius is 15 frames."""

    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        input_width = CONTINUOUS + OCTETS * EMBED

        def normal(shape, scale):
            return rng.standard_normal(shape, dtype=np.float32) * np.float32(scale)

        self.parameters = {
            "embedding": normal((OCTETS, 256, EMBED), 0.1),
            "input_weight": normal((input_width, HIDDEN), (2 / input_width)**0.5),
            "input_bias": np.zeros(HIDDEN, dtype=np.float32),
        }
        for d in DILATIONS:
            self.parameters[f"conv{d}_weight"] = normal((3 * HIDDEN, HIDDEN), (2 / (3 * HIDDEN))**0.5)
            self.parameters[f"conv{d}_bias"] = np.zeros(HIDDEN, dtype=np.float32)
        self.parameters["output_weight"] = normal((HIDDEN, BANDS), HIDDEN**-0.5)
        self.parameters["output_bias"] = np.zeros(BANDS, dtype=np.float32)
        self._reset_adam()

    def _reset_adam(self):
        self._step = 0
        self._first = {key: np.zeros_like(p) for key, p in self.parameters.items()}
        self._second = {key: np.zeros_like(p) for key, p in self.parameters.items()}

    def copy_for_adaptation(self):
        copied = type(self).__new__(type(self))
        copied.parameters = {key: value.copy() for key, value in self.parameters.items()}
        copied._reset_adam()
        return copied

    def fingerprint(self):
        """SHA-256 of named parameters in fixed sorted order, excluding optimizer state."""
        h = hashlib.sha256()
        for name, value in sorted(self.parameters.items()):
            h.update(name.encode("ascii") + b"\0")
            h.update(np.asarray(value.shape, dtype="<u4").tobytes())
            h.update(np.ascontiguousarray(value, dtype="<f4").tobytes())
        return h.hexdigest()

    def _forward(self, x, octets, save):
        p = self.parameters
        x = np.asarray(x, dtype=p["input_weight"].dtype)
        octets = np.asarray(octets)
        if (x.ndim != 3 or x.shape[2] != CONTINUOUS or octets.dtype != np.uint8
                or octets.shape != (*x.shape[:2], OCTETS)):
            raise ValueError("expected continuous [batch,time,315] and uint8 octets [batch,time,6]")
        batch, steps = x.shape[:2]
        emb = p["embedding"][np.arange(OCTETS), octets].reshape(batch, steps, OCTETS * EMBED)
        joined = np.concatenate((x, emb), axis=-1).reshape(batch * steps, CONTINUOUS + OCTETS * EMBED)
        initial = np.maximum(0, joined @ p["input_weight"] + p["input_bias"])
        hidden = initial.reshape(batch, steps, HIDDEN)
        layers = []
        for d in DILATIONS:
            tap = _taps(hidden, d)
            pre = tap @ p[f"conv{d}_weight"] + p[f"conv{d}_bias"]
            if save:
                layers.append((tap, pre > 0))
            hidden = hidden + 0.5 * np.maximum(0, pre).reshape(batch, steps, HIDDEN)
        last = hidden.reshape(batch * steps, HIDDEN)
        prediction = (last @ p["output_weight"] + p["output_bias"]).reshape(batch, steps, BANDS)
        cache = (joined, initial > 0, layers, last) if save else None
        return prediction, cache

    def predict(self, x, octets):
        return self._forward(x, octets, save=False)[0]

    def _loss_and_gradients(self, x, octets, target, valid):
        prediction, (joined, input_active, layers, last) = self._forward(x, octets, save=True)
        target = np.asarray(target, dtype=prediction.dtype)
        valid = np.asarray(valid)
        if (target.shape != prediction.shape or valid.shape != prediction.shape[:2]
                or valid.dtype != np.bool_ or not valid.any()):
            raise ValueError("expected target [batch,time,32] and a nonempty boolean supervision mask")
        error = prediction[valid] - target[valid]
        loss = float(np.mean(error * error, dtype=np.float64))
        derivative = np.zeros_like(prediction)
        derivative[valid] = error * (2.0 / error.size)
        dy = derivative.reshape(-1, BANDS)
        p = self.parameters
        gradients = {"output_weight": last.T @ dy, "output_bias": dy.sum(axis=0)}
        batch, steps = valid.shape
        upstream = (dy @ p["output_weight"].T).reshape(batch, steps, HIDDEN)
        for d, (tap, active) in zip(reversed(DILATIONS), reversed(layers), strict=True):
            local = 0.5 * upstream.reshape(batch * steps, HIDDEN) * active
            gradients[f"conv{d}_weight"] = tap.T @ local
            gradients[f"conv{d}_bias"] = local.sum(axis=0)
            d_tap = (local @ p[f"conv{d}_weight"].T).reshape(batch, steps, 3, HIDDEN)
            upstream = upstream + d_tap[:, :, 1]
            if steps > d:
                upstream[:, :-d] += d_tap[:, d:, 0]
                upstream[:, d:] += d_tap[:, :-d, 2]
        dz = upstream.reshape(batch * steps, HIDDEN) * input_active
        gradients["input_weight"] = joined.T @ dz
        gradients["input_bias"] = dz.sum(axis=0)
        d_emb = (dz @ p["input_weight"][CONTINUOUS:].T).reshape(-1, EMBED)
        d_table = np.zeros_like(p["embedding"])
        ids = np.asarray(octets).reshape(-1, OCTETS).astype(np.int64) + 256 * np.arange(OCTETS)
        np.add.at(d_table.reshape(-1, EMBED), ids.ravel(), d_emb)
        gradients["embedding"] = d_table
        return loss, gradients

    def train_batch(self, x, octets, target, valid, learning_rate):
        """Take one clipped Adam step. Return MSE before the update."""
        if not np.isfinite(learning_rate) or learning_rate < 0:
            raise ValueError("learning rate must be finite and nonnegative")
        loss, gradients = self._loss_and_gradients(x, octets, target, valid)
        norm_sq = 0.0
        for grad in gradients.values():
            wide = grad.ravel().astype(np.float64, copy=False)
            norm_sq += float(wide @ wide)
        if not np.isfinite(norm_sq) or not np.isfinite(loss):
            raise FloatingPointError("nonfinite training loss or gradient")
        clip = min(1.0, 5.0 / max(norm_sq**0.5, 1e-30))
        self._step += 1
        first_correction = 1.0 - 0.9**self._step
        second_correction = 1.0 - 0.999**self._step
        for name, param in self.parameters.items():
            g = gradients[name] * clip
            m, v = self._first[name], self._second[name]
            m *= 0.9
            m += 0.1 * g
            v *= 0.999
            v += 0.001 * g * g
            param -= learning_rate * (m / first_correction) / (np.sqrt(v / second_correction) + 1e-8)
        return loss
