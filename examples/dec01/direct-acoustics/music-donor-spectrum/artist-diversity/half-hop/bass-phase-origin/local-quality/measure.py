"""Compare short intervals of the released solo with chronological stock PLC at 25% loss."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[4] / "music-pitch/period-trajectory/pcm-fingerprints/solo/quality"
sys.path.insert(0, str(QUALITY))
import quality

ROOT = HERE.parents[7]
STOCK = quality.stock


def read(path):
    return json.loads(path.read_bytes())


def spectral_rows(samples):
    blocks = samples.reshape(-1,640).astype("f4")
    window = np.hanning(640).astype("f4")
    return 20*np.log10(1 + abs(np.fft.rfft(blocks * window,axis=1)[:,1:160]))


def distances(samples, reference_levels):
    return np.sqrt(np.mean((spectral_rows(samples)-reference_levels)**2,axis=1))


def main():
    registered = read(QUALITY / "results.json")
    sealed = read(HERE.parent / "forecasts.json")["inputs"]["solo"]
    frozen = ROOT / "work/dec02-spectrum/music-artist-diversity/half-hop/bass-phase-origin/sealed/solo.npz"
    assert STOCK.digest(frozen) == sealed["file"]
    previous,received = quality.native()
    with np.load(frozen, allow_pickle=False) as archive:
        stable = archive["quadrature"]
        np.testing.assert_array_equal(archive["received"], received)
    assert stable.shape == (5500,640) and not stable[~received].any()
    master,meta = quality.master(previous,received)
    assert meta["master_pcm_sha256"] == registered["levels"]["master_pcm_sha256"]
    with TemporaryDirectory() as working:
        folder = Path(working)
        frames = STOCK.bits_from(master,folder)
        assert STOCK.digest(folder / "stock.192") == registered["stock_g192"]
    stock = STOCK.decode(b"".join(frames), len(frames))
    assert quality.digest_array(stock) == registered["stock_intact_pcm_sha256"]
    truth = quality.at_clock(stock)
    targets = spectral_rows(truth)
    observed = distances(stable,targets)
    shifted = distances(stable,spectral_rows(quality.at_clock(stock,quality.SHIFT)))
    mask = received & (np.mean(truth.astype("f4")**2,axis=1) > (32768*.001)**2)
    old_score = read(HERE.parent / "results.json")["panels"]["solo_stock_received"]["quadrature"]
    assert abs(observed[mask].mean()-old_score) < 1e-5
    prior = registered["panels"]["primary-received"]["calibration"]["25"]
    errors = []
    for draw,old in enumerate(prior["draws"]):
        drop = np.random.default_rng([2026120301,3,draw]).random(len(frames)) < .25
        drop[:10] = False
        impaired = STOCK.decode(b"".join(STOCK.LOST if lost else frame for lost,frame in zip(drop,frames,strict=True)), len(frames))
        error = distances(quality.at_clock(impaired),targets)
        assert abs(error[mask].mean()-old) < 1e-5
        errors.append(error)
    errors = np.asarray(errors)
    rows = []
    for start in range(0,5500,100):
        idx = np.flatnonzero(mask[start:start+100])+start
        row = dict(start=start/50, stop=(start+100)/50, received=int(received[start:start+100].sum()),
                   active_received=len(idx), qualified=len(idx)>=75)
        if len(idx):
            draws = errors[:,idx].mean(axis=1)
            score,control = float(observed[idx].mean()),float(shifted[idx].mean())
            row.update(distance_db=score, shifted_db=control, local_25_percent_db=float(draws.mean()),
                       draw_db=draws.tolist(), meets_local_limit=bool(score <= draws.mean()),
                       better_than_shifted=score < control)
        rows.append(row)
    result = dict(source=sealed, stock=registered["stock_intact_pcm_sha256"], code=STOCK.digest(Path(__file__)),
                  protocol=STOCK.digest(HERE/"protocol.md"), comparison_start=quality.START,
                  all_received_distance_db=float(observed[mask].mean()), mean_target_db=prior["mean"], windows=rows)
    (HERE/"results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
