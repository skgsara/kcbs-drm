"""Relate the four speech synthesis scores to A1's measured independent-erasure curves."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np


def compare(baseline):
    here = Path(__file__).resolve().parent
    predicted = json.loads((here / "synthesis/receipt.json").read_text())["folds"]
    oracle = json.loads((here / "synthesis/oracle_bands_receipt.json").read_text())["folds"]
    ablation = json.loads((here / "pulse-ablation/result.json").read_text())["sources"]
    partial = json.loads((here / "issue4-acelp/result.json").read_text())["sources"]
    receipts = []
    for fold, control, pulses, speech in zip(predicted, oracle, ablation, partial, strict=True):
        name = fold["target"]
        source = json.loads((baseline / (name + ".json")).read_text())
        if (name != control["target"] or name != pulses["source"] or name != speech["name"]
                or fold["pcm_sha256"] != pulses["stock_pcm_sha256"]
                or fold["pcm_sha256"] != speech["clean_sha256"]
                or fold["stream_sha256"] != source["encoder_stream_sha256"]):
            raise ValueError(f"source identity mismatch for {name}")
        rows = json.loads((baseline / (name + ".curves.json")).read_text())["rows"]
        draws = defaultdict(list)
        for row in rows:
            if row["source"] != name:
                raise ValueError(f"wrong source in calibration for {name}")
            if row["strategy"].startswith("erasure_"):
                draws[int(row["strategy"].removeprefix("erasure_"))].append(row["estoi"])
        rates = sorted(draws)
        means = np.array([np.mean(draws[p]) for p in rates])
        if rates != [0, 2, 5, 10, 25, 50, 75] or any(len(d) != 3 for d in draws.values()) or not (np.diff(means) < 0).all():
            raise ValueError(f"incomplete or nonmonotone calibration for {name}")
        receipt = dict(target=name, percent_erased=rates, mean_estoi=means.tolist())
        for method, score in (("predicted", fold["estoi"]["observed"]),
                              ("reference_bands", control["oracle_bands_estoi"]),
                              ("reference_decoder_direct_tracks", pulses["policy"]["keep"]["extended_stoi"]),
                              ("reference_decoder_zero_tracks", pulses["policy"]["zero"]["extended_stoi"]),
                              ("known_early_octets_adjusted", speech["conditions"]["partial_adjusted"]["estoi"])):
            equivalent = ">75" if score < means[-1] else float(np.interp(-score, -means, rates))
            receipt[method] = dict(estoi=score, equivalent_erasure_percent=equivalent)
        receipts.append(receipt)
    return receipts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="replayed A1 per-source receipts and calibration curves")
    print(json.dumps(compare(parser.parse_args().baseline), indent=2))
