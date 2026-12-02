"""Count actually received EVS mode changes on the prespecified native intervals."""

from collections import Counter
import csv
import numpy as np

from analysis import BASE,HERE,LISTEN,WORK,digest,read,save


def main():
    receipt=read(HERE/"reception.json")
    native=read(LISTEN/"radio/report.json")
    proj=LISTEN/"radio"/native["diversity"]["direct_slots"]["file"]
    field=LISTEN/"radio"/native["diversity"]["direct_acoustics"]["file"]
    if receipt["projection_sha256"]!=digest(proj):
        raise ValueError("changed input")
    with np.load(proj,allow_pickle=False) as z:
        r,s=np.nonzero(z["direct_octet_mask"][:,:,0])
        loc=z["ticks"][r]*20+s-BASE
        mode=z["direct_octets"][r,s,0].astype(np.int64)
    if int(loc[0])!=0 or np.any(np.diff(loc)<=0):
        raise ValueError("native coordinates changed")
    n=int(loc[-1]+1)
    modes=np.full(n,-1,int)
    modes[loc]=mode
    branch=np.full(n,"",dtype="U40")
    with field.open() as f:
        for row in csv.DictReader(f):
            i=60*int(row["counter"])+20*int(row["phase"])+4*int(row["cycle"])+int(row["position"])-1-BASE
            if int(row["mode_hex"],16)!=modes[i]:
                raise ValueError("CSV mode differs from received byte")
            branch[i]=row["branch"]
    with np.load(WORK/"frozen.npz",allow_pickle=False) as z:
        x=z["features"]
        valid=z["valid"]
        if len(x)!=n or int(z["native_origin"])!=BASE:
            raise ValueError("timeline mismatch")
    spans=[(20,80),(100,220),(220,n/50)]+[k["relative_seconds"] for k in receipt["post_tone_exposure"]]
    rows=[]
    for lo,hi in spans:
        a,b=round(lo*50),round(hi*50)
        m=modes[a:b]
        pair=(m[:-1]!=-1)&(m[1:]!=-1)
        values,counts=np.unique(m[m!=-1],return_counts=True)
        v=valid[a:b]
        energy=x[a:b][v]
        rows.append(dict(seconds=[lo,hi],timeline_slots=b-a,received_mode_words=int(np.sum(m!=-1)),
                         unique_mode_octets=len(values),mode_histogram={f"{k:02X}":int(c) for k,c in zip(values,counts)},
                         contiguous_mode_pairs=int(pair.sum()),changed_contiguous_modes=int(np.sum((m[1:]!=m[:-1])&pair)),
                         emitted_branches=dict(sorted(Counter(branch[a:b][branch[a:b]!=""].tolist()).items())),
                         acoustic_three_word_windows=int(v.sum()),
                         estimated_logband_sd_db=np.round(energy.std(axis=0),3).tolist()))
    target=np.arange(n)>=220*50
    branch_starts={k:float(np.flatnonzero((branch==k)&target)[0]/50)
                   for k in sorted(set(branch[target])) if k}
    save(HERE/"field-census.json",dict(projection_sha256=digest(proj),field_csv_sha256=digest(field),
                                      first_exported_branch_after_220_s=branch_starts,
                                      features_sha256=receipt["frozen_sha256"],native_origin=BASE,intervals=rows))


if __name__=="__main__":
    main()
