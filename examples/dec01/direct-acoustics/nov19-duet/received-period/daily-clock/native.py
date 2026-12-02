"""Locate held native-IQ music fingerprints directly against both independent archive files."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from prepare import HERE,OUT,STUDY,fp,read
from search import codes,scanner,STEP


def main():
    primary=read(HERE/"results.json")
    inp=primary["archive_inputs"]
    heard={k:codes(np.load(OUT/(k+".npy"),allow_pickle=False)) for k in inp["sources"]}
    for name,v in heard.items():
        if sha256(v.tobytes()).hexdigest()!=inp["sources"][name]["fingerprint_sha256"]:
            raise ValueError("Archive features changed")
    matches={}
    for name,rec in primary["results"].items():
        for target,v in rec["targets"].items():
            if v["qualified"]:
                if len(v["qualified"])!=1 or target in matches:
                    raise ValueError("Ambiguous prior performance match")
                matches[target]=(name,v["qualified"][0]["song_zero_s"])
    duet=read(STUDY/"queries.json")
    solo=read(STUDY/"solo/queries.json")
    solo_locations=read(STUDY/"solo/results.json")["panels"]
    specs=[("nov19-duet","170940",3.96,fp.OUT,duet["fingerprint_archive"],duet["panels"]["nov19-duet"])]
    for k,v in solo["panels"].items():
        specs.append((k,"173139",solo_locations[k]["target_seconds"],fp.OUT/"solo",solo["all_queries"],v))
    results={}
    with TemporaryDirectory() as temp:
        scan=scanner(Path(temp))
        for k,target,offset,folder,pin,meta in specs:
            archive,zero=matches[target]
            predicted=zero+offset
            with np.load(fp.checked(folder/"queries.npz",pin),allow_pickle=False) as store:
                query=codes(store[k])
                if sha256(query.tobytes()).hexdigest()!=meta["fingerprint_sha256"]:
                    raise ValueError("Changed signed receiver query")
            n=32*len(query)
            files={}
            for file,codeset in heard.items():
                d=scan(codeset,query)
                j=int(np.argmin(d))
                files[file]=dict(legal_placements=len(d),best_time_s=j*STEP,best_errors=int(d[j]),best_bit_error=float(d[j]/n))
                if file!=archive:
                    continue
                at=round(predicted/STEP)
                times=np.arange(len(d))*STEP
                near=np.flatnonzero(abs(times-predicted)<=.5)
                jj=int(near[np.argmin(d[near])])
                distant=np.flatnonzero(abs(times-predicted)>5)
                far=int(distant[np.argmin(d[distant])])
                reverse=scan(codeset,codes(query[::-1]))
                rev=int(near[np.argmin(reverse[near])])
                near_errors=int(d[jj])
                nearest=dict(exact_prediction_s=predicted,expected_errors=int(d[at]),nearest_s=jj*STEP,
                    near_errors=near_errors,near_bit_error=near_errors/n,all_placements_strictly_better_in_file=int((d<near_errors).sum()),
                    lowest_distant_errors=int(d[far]),distant_time_s=far*STEP,distant_margin_bits=(int(d[far])-near_errors)/n,
                    time_reversed_best_in_neighborhood=int(reverse[rev]),nominal_offset_error_s=jj*STEP-predicted)
            global_min=min(f["best_errors"] for f in files.values())
            agrees=(abs(files[archive]["best_time_s"]-predicted)<=.5 and near_errors==global_min and
                    all(v["best_errors"]>global_min for f,v in files.items() if f!=archive) and
                    nearest["lowest_distant_errors"]>global_min and nearest["time_reversed_best_in_neighborhood"]>global_min)
            results[k]=dict(target=target,radio_samples=meta["samples"],sample_rate_hz=32000,archive_file=archive,
               reference_seconds=offset,query_codes=len(query),query_sha256=meta["fingerprint_sha256"],archive_files=files,
               predicted=nearest,whole_day_and_clock_located=bool(agrees))
    fp.write(HERE/"native.json",dict(protocol=fp.digest(HERE/"native-protocol.md"),code=fp.digest(Path(__file__)),
            prior=fp.digest(HERE/"results.json"),duet_queries=fp.digest(STUDY/"queries.json"),
            solo_queries=fp.digest(STUDY/"solo/queries.json"),solo_clocks=fp.digest(STUDY/"solo/results.json"),panels=results))


if __name__=="__main__":
    main()
