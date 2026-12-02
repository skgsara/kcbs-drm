"""Fit and check a single donor-trained, excitation-driven 1–2 kHz speech gain."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt

from measure import HERE, ROOT, WORD, RATE, center, digest, levels, scaled_innovation_energy
sys.path.insert(0,str(HERE.parent))
from freeze_transfer import STATION, PINS, adjusted, native, prep, read, station_baseline
from pystoi import stoi

ARMS = ("baseline","field","rotated")


def signed_hash(pcm):
    return sha256(np.asarray(pcm,dtype="<i2").tobytes()).hexdigest()


def native_energy(path, first, count):
    with np.load(path,allow_pickle=False) as f:
        coords=(20*f["ticks"].astype("i8")[:,None]+np.arange(20)-first).ravel()
        words=f["direct_octets"].reshape(-1,33)
        _, energy=scaled_innovation_energy(words,f["direct_octet_mask"].reshape(-1,33))
    eligible=(coords>=0)&(coords<count)&np.isfinite(energy)
    e=np.full(count,np.nan); mode=np.full(count,-1)
    e[coords[eligible]]=energy[eligible]; mode[coords[eligible]]=words[eligible,0]>>2
    return e,mode


def rows(base, field, mode, edge=0):
    p=levels(base.astype(float))
    ok=np.flatnonzero(np.isfinite(field)&np.any(base.reshape(-1,WORD),axis=1))
    ok=ok[(ok>=edge)&(ok<len(field)-edge)]
    x=np.column_stack([p[np.clip(ok+d,0,len(p)-1)] for d in (-2,-1,0,1,2)]+
                      [uniform_filter1d(p,11,axis=0)[ok]])
    return ok,center(x,mode[ok]),center(field[ok],mode[ok]),p[:,3]


def station_case(row):
    with TemporaryDirectory() as work:
        folder=Path(work)
        record,identity=prep.prepare(row,folder,station_baseline())
        base,_=adjusted(record["x"],record["active"],record["pitch"],record["carrier"],"received")
        e,mode=native_energy(folder/"direct.npz",0,len(base)//WORD)
        return base,e,mode,record["stock"],identity


def train(donors):
    training=[]; audits={}
    for row in donors:
        base,e,mode,true,meta=station_case(row)
        ix,x,field,lv=rows(base,e,mode,edge=10)
        assert meta["source"]==row["pcm"]
        audits[str(row["t"])]=dict(source=row["pcm"],station=signed_hash(base),target=signed_hash(true),eligible=len(ix))
        if not len(ix):
            continue
        residual=center((levels(true.astype(float))[:,3]-lv)[ix],mode[ix])
        training.append((x,field,residual))
    assert len(audits)==7 and training
    x,e,y=(np.concatenate([row[k] for row in training]) for k in range(3))
    weight=np.concatenate([np.full(len(row[0]),1/len(row[0])/len(training)) for row in training])
    scale=np.sqrt(weight @ (x**2))
    scale[scale<1e-8]=1
    z=x/scale
    coef=np.linalg.solve((z.T*weight)@z+.01*np.eye(x.shape[1]),(z.T*weight)@np.column_stack((e,y)))
    conditional_e=e-z@coef[:,0]; conditional_y=y-z@coef[:,1]
    slope=float(np.dot(weight*conditional_e,conditional_y)/np.dot(weight,conditional_e**2))
    return dict(scale=scale.tolist(),coef=coef[:,0].tolist(),slope=slope,donors=audits,
                code=digest(Path(__file__)),protocol=digest(HERE/"correction.md"))


def synthesize(base,e,mode,model):
    ix,x,field,_=rows(base,e,mode)
    delta=field-(x/np.array(model["scale"]))@np.array(model["coef"])
    gain=np.clip(model["slope"]*delta,-6,6)
    shuffled=gain.copy()
    for c in np.unique(mode[ix]):
        hit=mode[ix]==c
        shuffled[hit]=np.roll(gain[hit],hit.sum()//2)
    band=sosfiltfilt(butter(5,(1000,2000),fs=RATE,btype="bandpass",output="sos"),base.astype(float))
    chunks=np.split(np.arange(len(ix)),np.flatnonzero(np.diff(ix)!=1)+1)
    edge=np.sin(np.linspace(0,np.pi/2,80))**2
    output={"baseline":base}
    for name,curve in (("field",gain),("rotated",shuffled)):
        wave=base.copy()
        for group in chunks:
            if not len(group):continue
            words=ix[group]; start=words[0]*WORD; stop=(words[-1]+1)*WORD
            db=np.interp(np.arange(stop-start),WORD*(words-words[0])+(WORD-1)/2,curve[group])
            difference=band[start:stop]*np.expm1(db*np.log(10)/20)
            difference[:80]*=edge; difference[-80:]*=edge[::-1]
            treated=np.rint(base[start:stop].astype(float)+difference)
            if np.any(abs(treated)>=32767):
                raise ValueError("Excitation correction exceeded signed PCM headroom")
            wave[start:stop]=treated.astype(np.int16)
        unsupported=np.ones(len(e),bool); unsupported[ix]=False
        assert np.array_equal(wave.reshape(-1,WORD)[unsupported],base.reshape(-1,WORD)[unsupported])
        output[name]=wave
    return output


def score(waves,true,mode,field,start,end,seed,reference_scale=1):
    ix=np.arange((start+WORD-1)//WORD,end//WORD)
    ix=ix[np.isfinite(field[ix])&np.any(waves["baseline"].reshape(-1,WORD)[ix],axis=1)]
    truth=center(levels(true.astype(float))[:,3][ix],mode[ix])
    target=true[start:end].astype(float)/reference_scale
    output={}
    for name,wave in waves.items():
        label=center(levels(wave.astype(float))[:,3][ix],mode[ix])
        np.random.seed(seed)
        value=float(stoi(target,wave[start:end].astype(float),RATE,extended=True))
        output[name]=dict(level_mse=float(np.mean((label-truth)**2)) if len(ix)>=2 else None,
                          estoi=value,pcm=signed_hash(wave[start:end]))
    return dict(eligible=len(ix),arms=output)


def reading_cases(name,model,baseline_records):
    registry=read(HERE.parent/"broadcast-fit/fixture-protocol.json",
                  "a3f13f568a5ef2b322d1cb047f715f6b492c89abe0c8ee75bf0b0275c5da588e")["readings"][name]
    path=ROOT/registry["cohort"]; cohort=read(path,registry["cohort_sha256"])
    target_path=path.parent/cohort["files"]["stock"]["path"]
    assert digest(target_path)==registry["stock"]["sha256"]
    target,rate=sf.read(target_path,dtype="int16")
    x,active,pitch,carrier,meta=native(name)
    assert meta["direct"]==registry["direct"] and meta["first"]==registry["first"]
    base,_=adjusted(x,active,pitch,carrier,"received")
    assert len(base)==len(target) and rate==RATE and signed_hash(base)==registry["baseline_pcm"]
    e,mode=native_energy(ROOT/meta["direct"]["path"],meta["first"],len(base)//WORD)
    out={}
    for i,row in enumerate(cohort["utterances"]):
        start,end=row["start_sample"],row["end_sample"]
        lo,hi=start//WORD,(end+WORD-1)//WORD
        subset=slice(lo*WORD,hi*WORD)
        label=row["filename"]
        assert {k:row[k] for k in ("filename","start_sample","end_sample")}==registry["utterances"][i]
        waves=synthesize(base[subset],e[lo:hi],mode[lo:hi],model)
        out[label]=score(waves,target[subset],mode[lo:hi],e[lo:hi],
                         start-lo*WORD,end-lo*WORD,20261202+i,reference_scale=32768)
        assert abs(out[label]["arms"]["baseline"]["estoi"]-
                   baseline_records["cohorts"][name]["estoi"][label]["received"])<1e-9
    return out


def summarize(cases):
    scores=[r["arms"] for r in cases.values()]
    valid=[w for w in scores if w["field"]["level_mse"] is not None]
    changes={arm:float(np.median([w["field"]["level_mse"]-w[arm]["level_mse"] for w in valid]))
             for arm in ("baseline","rotated")}
    estoi=float(np.median([w["field"]["estoi"]-w["baseline"]["estoi"] for w in scores]))
    return dict(cases=len(scores),cases_with_relative_level=len(valid),median_change_db_squared=changes,median_estoi_change=estoi,
                improved_estoi=sum(w["field"]["estoi"]>w["baseline"]["estoi"] for w in scores),
                passed=bool(max(changes.values())<0 and estoi>=0))


def main():
    train_record=read(STATION/"training.json",PINS["training.json"])
    screening=read(STATION/"screen.json",train_record["screen"])
    trained={row["source"] for row in train_record["examples"]}
    donors=[s for s in screening["selected"] if s["role"]=="train" and s["pcm"] in trained]
    assert len(donors)==len(trained)==7
    model=train(donors)
    model_path=HERE/"donor-model.json"
    model_path.write_text(json.dumps(model,indent=2,allow_nan=False)+"\n")
    print("Frozen donor-trained gain",model["slope"],flush=True)
    old=read(HERE.parent/"results.json")
    cases={"archive":{}}
    forecasts=read(HERE.parent/"forecasts.json")
    for row in screening["selected"]:
        if row["role"]=="train":continue
        name=f'nov{row["day"]}-{row["t"]}'
        base,e,mode,true,identity=station_case(row)
        assert identity==forecasts["station_holdouts"][name]["identity"]
        assert signed_hash(base)==forecasts["station_holdouts"][name]["arms"]["received"]["pcm"]
        waves=synthesize(base,e,mode,model)
        cases["archive"][name]=score(waves,true,mode,e,0,len(base),20261202)
        assert abs(cases["archive"][name]["arms"]["baseline"]["estoi"]-old["station"][name]["estoi"]["received"])<1e-9
    for name in ("kss","fleurs"):
        cases[name]=reading_cases(name,model,old)
    summary={source:summarize(v) for source,v in cases.items()}
    receipt=dict(model=digest(model_path),protocol=digest(HERE/"correction.md"),code=digest(Path(__file__)),
                 cases=cases,summary=summary,held_gate=all(s["passed"] for s in summary.values()))
    (HERE/"donor-results.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
    print(summary,flush=True)


if __name__=="__main__":
    main()
