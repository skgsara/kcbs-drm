"""Conservative stock first-IGF-scale interval on received TCX20 frames."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

import numpy as np

from measure import AC, FIELD, HERE, ROOT, checked, digest, read

PRIOR = AC / "tcx-igf-controls"
sys.path.insert(0, str(PRIOR))
from fields import possibilities, previous_core

ROM = ROOT / "work/ref/evs/src/c-code/lib_com/rom_com.c"
table = re.search(r"cf_se00_tab\[IGF_SYMBOLS_IN_TABLE \+ 1\] =\s*\{([^}]+)",ROM.read_text()).group(1)
CDF = np.array([int(s) for s in table.split(",")])
assert len(CDF) == 28 and CDF[0] == 16384 and CDF[-1] == 0
WEIGHTS = 2 ** np.arange(15,-1,-1)


def interval(word, mask, previous):
    bits = np.unpackbits(word)
    seen = np.repeat(mask,8)
    lo, hi = 91, 0
    for _, pos, _, zero in set(possibilities(word,mask,previous)):
        if zero:
            lo = 0
            continue
        take = slice(pos+1,pos+17)
        first = int((bits[take] & seen[take]) @ WEIGHTS)
        last = first + int((~seen[take]) @ WEIGHTS)
        symbols = np.flatnonzero((4*CDF[:-1]-1 >= first) & (4*CDF[1:] <= last))
        lo = min(lo, min(91,4*int(symbols[0])))
        hi = max(hi, min(91,4*int(symbols[-1])+3))
    assert 0 <= lo <= hi <= 91
    return lo, hi


def main():
    archived = read(PRIOR / "results.json")["radio"]
    cases = {"3205": ("production-repeat-rate/tone",2631293400,2631294000),
             "nov28": ("acoustic-unit-sequence/receive/native",0,2**63-1)}
    records = {}
    for name,(directory,start,stop) in cases.items():
        path = checked(FIELD / directory / "transport/direct-slots.npz", archived[name]["projection_sha256"])
        with np.load(path,allow_pickle=False) as data:
            coords = (20*data["ticks"][:,None].astype(np.int64) + np.arange(20)).ravel()
            masked = data["direct_octet_mask"].reshape(-1,33)
            words = np.where(masked,data["direct_octets"].reshape(-1,33),0)
        values = []
        for i in np.flatnonzero((coords>=start) & (coords<stop) & masked[:,0] & (words[:,0]>=0xfc)):
            prev = None
            if i and coords[i-1] + 1 == coords[i] and masked[i-1,0]:
                prev = previous_core(int(words[i-1,0]))
            values.append(interval(words[i],masked[i],prev))
        assert len(values) == archived[name]["tcx"]
        width = np.array([b-a for a,b in values])
        records[name] = dict(projection=digest(path), tcx=len(width), median_width=float(np.median(width)),
                             min_width=int(width.min()), max_width=int(width.max()),
                             width_at_most={k:int((width<=k).sum()) for k in (0,3,7,15,31,90)},
                             intervals=dict(sorted(Counter(f"{a}-{b}" for a,b in values).items())))
    receipt = dict(code=digest(Path(__file__)),syntax=digest(PRIOR/"fields.py"),cdf=digest(ROM),sources=records)
    (HERE/"igf.json").write_text(json.dumps(receipt,indent=2)+"\n")


if __name__ == "__main__":
    main()
