"""Independently verify the FFT scores and ordered recurrence on synthetic public arrays."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]/"scripts"))
from match import Scan, sequence


def verify():
    rng = np.random.default_rng(14233)
    source = rng.normal(0, 1, (1300, 268))
    template = rng.normal(0, 1, (105, 268))
    valid = rng.random(len(source)) >= .035
    valid[810:840] = False
    source[~valid] = 0
    scan = Scan(source, valid)
    candidates = scan.correlations(template)
    independent = np.full(len(source) - 104, -np.inf)
    bounds = [0,64,232,268]
    for start in range(len(independent)):
        keep = valid[start:start+105]
        if sum(keep) < 95:
            continue
        reference = template[keep]
        subject = source[start:start+105][keep]
        cosine = []
        for left, right in zip(bounds,bounds[1:]):
            a = reference[:,left:right]
            b = subject[:,left:right]
            cosine.append(np.sum(a*b)/(np.linalg.norm(a)*np.linalg.norm(b)))
        independent[start] = np.mean(cosine)
    if not np.array_equal(np.isfinite(candidates),np.isfinite(independent)):
        raise ValueError("Eligibility mismatch")
    keep = np.isfinite(candidates)
    error = float(np.max(np.abs(candidates[keep]-independent[keep])))
    if error > 1.e-10:
        raise ValueError("Numeric mismatch")
    winning = sequence(candidates)
    best, positions = -np.inf,None
    for first in range(len(independent)):
        a = [j for j in range(first+139,min(len(independent),first+154))]
        b = [j for offset in [30.9,45.55,62.90]
             for j in range(first+300,min(len(independent),first+641)) if abs((j-first)/10-offset)<.800001]
        if a and b:
            mid = max(a, key=independent.__getitem__)
            last = max(b,key=independent.__getitem__)
            value = min(independent[first],independent[mid],independent[last])
            if value>best:
                best,positions = value,[first,mid,last]
    if positions!=winning[1] or abs(winning[0]-best)>1.e-10:
        raise ValueError("Different triple")
    return dict(seed=14233,eligible_positions=int(keep.sum()),ineligible_positions=int((~keep).sum()),
                max_independent_absolute_error=error,winning_three_tenths=positions,
                winning_score=winning[0],brute_winning_score=best)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_output",type=Path)
    args=p.parse_args()
    with args.new_output.open("x") as file:
        json.dump(verify(),file,indent=2,allow_nan=False)
        file.write("\n")
