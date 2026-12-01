"""Post-hoc vocoder control using true target bands, with the original phase seed."""
import argparse
import json
from pathlib import Path

import numpy as np
from pystoi import stoi

from score import BASELINE, HERE, ROOT, RATE, envelope, prepare, synthesize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--registered", type=Path, default=HERE / "receipt.json")
    parser.add_argument("--output", type=Path, default=HERE / "oracle_bands_receipt.json")
    args = parser.parse_args()
    registered = args.registered
    original = json.loads(registered.read_bytes())
    rows = []
    for i, fold in enumerate(original["folds"]):
        target = prepare(i, args.baseline, ROOT / "work/evs_gcc_independent")
        if target.name != fold["target"] or any(fold[k] != v for k, v in target.hashes.items()):
            raise ValueError("reference mismatch")
        output = synthesize(target.labels, i)
        if len(output) != fold["samples"]:
            raise ValueError("expected registered output duration")
        estoi = float(stoi(target.pcm.astype(np.float64), output, RATE, extended=True))
        prediction = fold["estoi"]["observed"]
        rows.append(dict(target=target.name, oracle_bands_estoi=estoi, predicted_bands_estoi=prediction,
                         oracle_minus_predicted=estoi - prediction, samples=len(output),
                         pcm_sha256=target.hashes["pcm_sha256"]))
    receipt = dict(scope="Post-hoc A1 development control with true target log-band magnitudes and fixed phase seed",
                   registered_receipt_sha256=envelope.sha256(registered),
                   scorer_sha256=envelope.sha256(Path(__file__)),
                   folds=rows, median_oracle=float(np.median([r["oracle_bands_estoi"] for r in rows])),
                   median_paired_difference=float(np.median([r["oracle_minus_predicted"] for r in rows])))
    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
