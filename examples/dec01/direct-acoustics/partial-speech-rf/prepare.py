"""Export frozen speech-model parameters using English donor recordings only."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.linalg import solve
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from common import ACOUSTICS, ROOT, causal, fusion, spectral


DONORS = tuple("librivox-en-spc160-" + name for name in ("duringmusic", "withaflower", "anticipation"))


def fit_model(output):
    cache = ROOT / "work/dec01-iq/issue4-acelp/run1"
    manifest = json.loads((ACOUSTICS / "speech-alignment/receipt.json").read_bytes())
    pins = {entry["source"]: entry["stock"] for entry in manifest["folds"] if entry["source"] in DONORS}
    pulse_pins = {entry["recording"]: entry for entry in json.loads(
        (ACOUSTICS / "voiced-pitch/trajectory/waveform/result.json").read_bytes())["folds"] if entry["recording"] in DONORS}
    x_band, y_band, x_lpc, y_lpc, sources = [], [], [], [], []
    for name in DONORS:
        path = cache / name
        stream, pcm = path/"speech.192", path/"clean.pcm"
        trace = ROOT / "work/dec01-iq/speech-endpoint-control" / name / "filters.bin"
        hashes = [causal.file_hash(p) for p in (stream, pcm, trace)]
        if hashes != [pins[name]["encoded_sha256"], pins[name]["normal_sha256"], pulse_pins[name]["trace_sha256"]]:
            raise ValueError("unexpected donor data for " + name)
        words = causal.direct_words(stream)
        mask = np.broadcast_to(causal.VISIBLE, words.shape)
        x_band.append(spectral.acoustic_features(words, mask))
        y_band.append(spectral.spectral_labels(np.fromfile(pcm, "<i2")))
        eligible = np.flatnonzero(np.isin(words[:,0] & 0xfc, (0x50, 0x98, 0x58)))
        rows = np.fromfile(trace, causal.TRACE)
        selected = rows[np.isin(rows["slot"], eligible)]
        np.testing.assert_array_equal(selected["slot"], eligible)
        x_lpc.append(causal.training_features(words)[eligible])
        y_lpc.append(np.arctanh(causal.step_down(selected["filter"][:,2:])).reshape(len(eligible),64))
        sources.append(dict(source=name, stream_sha256=hashes[0], pcm_sha256=hashes[1], trace_sha256=hashes[2],
                            band_frames=len(words), lpc_frames=len(eligible)))

    augmentation = fusion.alignment.augmentation
    extra_x, extra_y, info = augmentation.read_extra(augmentation.DEFAULT_MANIFEST)
    if info["manifest_sha256"] != manifest["training_manifest_sha256"]:
        raise ValueError("different spectral training corpus")
    design = sparse.vstack(x_band + [extra_x], format="csr")
    labels = np.concatenate(y_band + [extra_y])
    keep = np.bincount(design.indices, minlength=design.shape[1]) > 0
    reg = Ridge(alpha=50., solver="lsqr", tol=1e-5, max_iter=500).fit(design[:,keep], labels)

    x, y = np.concatenate(x_lpc).astype(float), np.concatenate(y_lpc)
    mean, scale = x.mean(axis=0), np.maximum(x.std(axis=0), .05)
    x = np.clip((x-mean)/scale, -8, 8)
    center = x.mean(axis=0)
    x -= center
    gram = x.T @ x
    gram.flat[::len(gram)+1] += 500
    coeff = solve(gram, x.T @ (y-y.mean(axis=0)), assume_a="pos")
    metadata = dict(format="partial-ef0201-speech-model-v1", donors=sources, augmentation=info,
                    band_training_rows=len(labels), lpc_training_rows=len(y))
    with output.open("xb") as out:
        np.savez_compressed(out, metadata=json.dumps(metadata,sort_keys=True), band_keep=keep, band_coef=reg.coef_,
                            band_intercept=reg.intercept_, band_low=labels.min(axis=0), band_high=labels.max(axis=0),
                            lpc_mean=mean, lpc_scale=scale, lpc_center=center, lpc_coeff=coeff,
                            lpc_intercept=y.mean(axis=0), lpc_low=y.min(axis=0), lpc_high=y.max(axis=0))
    print(json.dumps(dict(model_sha256=causal.file_hash(output), **metadata), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    with threadpool_limits(limits=1):
        fit_model(parser.parse_args().output)
