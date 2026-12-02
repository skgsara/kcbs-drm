"""Compare identical sets of individually measurable native and signed pitch observations."""
from pathlib import Path
import numpy as np
from forecast import HERE, PANELS, WORK, checked, read, save, sha

PIN = "4c709b563c67cbc484acc8f36119cb27c5e9ad5578593187851db5343a10a1b0"


def hits(x, y):
    return np.abs(1200 * np.log2(x / y)) <= 100


def score(x, y):
    pos = np.flatnonzero(np.isfinite(x) & np.isfinite(y))
    x, y = x[pos], y[pos]
    right = hits(x, y)
    correct = int(right.sum())
    shifts = []
    for off in range(1, len(x)):
        if np.min(np.abs(pos - np.roll(pos, off))) >= 50:
            shifts.append((off, int(hits(x, np.roll(y, off)).sum())))
    wrong = np.array([count for _, count in shifts])
    tail = (1 + int((wrong >= correct).sum())) / (1 + len(wrong))
    percentile = float(np.quantile(wrong / len(pos), .95)) if len(wrong) else None
    local_n = local_correct = local_wrong = 0
    for group in np.unique(pos // 200):
        use = pos // 200 == group
        n = int(use.sum())
        if n >= 4:
            local_n += n
            local_correct += int(right[use].sum())
            local_wrong += int(hits(x[use], np.roll(y[use], n // 2)).sum())
    match = pos[right]
    runs = np.split(match, np.flatnonzero(np.diff(match) != 1) + 1) if len(match) else []
    return dict(n=len(pos), correct=correct, eligible_shifts=len(wrong), displaced_fraction_95=percentile,
                all_shift_counts=shifts, exact_upper_tail=tail, local=dict(n=local_n, correct=local_correct, wrong=local_wrong),
                longest_match_words=max(map(len,runs), default=0), match_runs=[[int(r[0]),len(r)] for r in runs],
                passed=len(pos) >= 75 and len(wrong) >= 19 and correct / len(pos) > .40
                and correct / len(pos) >= percentile + .10 and tail < .05)


def main():
    checked(HERE / "conditional-control.md", PIN)
    result = read(WORK/"result.json")
    rows = {}
    with np.load(checked(WORK/"measurements.npz", result["measurements"]), allow_pickle=False) as tracks:
        for a,b in PANELS:
            key = f"{a}-{b}"
            rows[key] = {v: score(tracks[f"{key}_{v}"],tracks[f"{key}_reference"]) for v in ("native","tone")}
    overall = {v: all(rows[key][v]["passed"] for key in ("57-76","95-114","38-51","76-95")) for v in ("native","tone")}
    save(WORK/"conditional.json",dict(protocol=PIN,scorer=sha(Path(__file__)),measurements=result["measurements"],panels=rows,replicated=overall))


if __name__ == "__main__":
    main()
