"""Enumerate the possible same-time cross-radio pairs with an independent time parser."""
import json
import re
import unicodedata
from pathlib import Path
import sys

from decode_station import HERE, PREVIOUS
sys.path.insert(0,str(PREVIOUS))
from compare import AM_SEAL, OUT, WINDOWS, raw, strong
from verify_continuous import time_check


def main():
    result=strong.read(HERE/"results.json")
    registration=strong.read(raw.checked(HERE/"hypotheses.json",result["hypotheses"]))
    am=strong.read(raw.checked(OUT/"am/hypotheses.json",AM_SEAL))
    sources={k:strong.read(raw.checked(HERE/f"{k}-hypotheses.json",digest))["panels"]
             for k,digest in registration["arms"].items()}
    baseline=strong.read(raw.checked(OUT/"voiced-recheck/selected-hypotheses.json",registration["baseline_sha256"]))
    sources["baseline"]=baseline["arms"]["received"]["panels"]
    counts={}
    for arm,panels in sources.items():
        rows={"ctc":0,"vosk":0}
        strict_upper=0
        for a,b in WINDOWS:
            item=am["files"][f"am-{a}"]["trials"]["ko"]
            reference=time_check.parsed(raw.checked(OUT/"am"/item["file"],item["sha256"]),b-a)
            for word,t in reference:
                if len(word)<2:
                    continue
                votes={}
                for method,tokens in panels[str(a)]["tokens"].items():
                    local=[]
                    for start,end,text in tokens:
                        clean="".join(re.findall("[가-힣]",unicodedata.normalize("NFC",text)))
                        center=(start+end)/2
                        if clean==word and 0<=center<b-a and abs(center-t)<=1:
                            local.append(center)
                    rows[method]+=bool(local)
                    votes[method]=local
                strict_upper+=any(max(t,c,v)-min(t,c,v)<=1 for c in votes["ctc"] for v in votes["vosk"])
        measured=result["arms"][arm]["total"]
        assert all(measured[m+"_with_am"]["occurrences"]==n for m,n in rows.items())
        assert strict_upper>=measured["strict"]["occurrences"]
        counts[arm]=dict(am_word_occurrences_matching_each_reader=rows,upper_bound_all_witnesses=strict_upper)
    strong.save(HERE/"verified-counts.json",dict(code=raw.digest(Path(__file__)),result=raw.digest(HERE/"results.json"),counts=counts))


if __name__=="__main__":
    main()
