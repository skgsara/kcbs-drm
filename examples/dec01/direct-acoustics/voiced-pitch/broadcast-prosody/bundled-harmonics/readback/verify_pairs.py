"""Independently bound every strict word by all possible receiver/AM pairs."""
from hashlib import file_digest
import json
from pathlib import Path
import re
import unicodedata

from decode import HERE, WINDOWS, raw
from compare import AM_SEAL, OUT
from verify_continuous import time_check


def read(path, digest=None):
    if digest:
        with path.open("rb") as f:
            if file_digest(f,"sha256").hexdigest()!=digest:
                raise ValueError(f"Changed file {path}")
    return json.loads(path.read_text())


def normalize(word):
    return "".join(re.findall("[가-힣]",unicodedata.normalize("NFC",word)))


def verify():
    out = read(HERE/"results.json")
    sealed = read(HERE/"hypotheses.json",out["hypotheses"])
    am = read(OUT/"am/hypotheses.json",AM_SEAL)
    pair_counts = {}
    for arm,record in sealed["arms"].items():
        pairs = {"ctc":0,"vosk":0}
        possible = 0
        for a,b in WINDOWS:
            entry = am["files"][f"am-{a}"]["trials"]["ko"]
            file = raw.checked(OUT/"am"/entry["file"],entry["sha256"])
            words = time_check.parsed(file,b-a)
            query = record["panels"][str(a)]["tokens"]
            for w,t in words:
                if len(w)<2:
                    continue
                witnesses = {}
                for method, seq in query.items():
                    hits = [u for start,end,token in seq if w==normalize(token)
                            and 0<=(u:=(start+end)/2)<b-a and abs(t-u)<=1]
                    witnesses[method] = hits
                    pairs[method] += bool(hits)
                possible += any(max(t,c,v)-min(t,c,v)<=1
                                for c in witnesses["ctc"] for v in witnesses["vosk"])
        summary = out["arm_counts"][arm]["total"]
        if any(summary[k+"_with_am"]["occurrences"]!=n for k,n in pairs.items()):
            raise ValueError("Independent enumeration gives different AM occurrences")
        if possible < summary["strict"]["occurrences"]:
            raise ValueError("Published count exceeds the independent upper bound")
        pair_counts[arm] = dict(am_word_occurrences_with_one_or_more_matches=pairs,
                                upper_bound_common_both_iq_and_one_am=possible)
    report = dict(code=raw.digest(Path(__file__)), results=raw.digest(HERE/"results.json"), counts=pair_counts)
    (HERE/"pair-audit.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    verify()
