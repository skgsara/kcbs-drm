"""Describe the reference codes at the already scored winner in each duration."""
from pathlib import Path

import numpy as np

from queries import HERE, OUT, fp, read, save


def main():
    seal=read(HERE/"profile-seal.json")
    reference=np.load(fp.checked(OUT/"daily-codes.npy",seal["daily_codes"]),mmap_mode="r")
    silence=fp.fingerprint(samples=np.zeros(40*32000,dtype=np.int16))
    if len(np.unique(silence))!=1:
        raise ValueError("Expected the library's constant code on signed zero PCM")
    zero=int(silence[0])
    detail={}
    for length in (40,20,30):
        path=HERE/f"results-{length}s.json"
        scores=read(path)
        qlen=scores["bits_per_query"]//32
        panels={}
        for panel in scores["top10_separated"][0]["panels"]:
            index=panel["fixed"]["hop"]
            r=reference[index:index+qlen]
            panels[panel["key"]]=dict(codes=len(r),distinct=len(np.unique(r)),exact_signed_zero_codes=int((r==zero).sum()))
        detail[str(length)]=dict(score_sha256=fp.digest(path),panels=panels)
    save(HERE/"static-profile.json",dict(analysis="Descriptive after scoring",library=fp.clock(),
         synthetic_zero_code=zero,whole_day_codes=len(reference),whole_day_matching_zero=int((reference==zero).sum()),
         rank_winner=detail,code=fp.digest(Path(__file__))))


if __name__=="__main__":
    main()
