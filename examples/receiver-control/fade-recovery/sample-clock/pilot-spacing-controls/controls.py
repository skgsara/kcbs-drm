"""Author independently clocked RF fixtures and check a fixed three-pilot decision."""
from hashlib import file_digest
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
sys.path[:0]=[str(HERE.parent/"wide"),str(ROOT/"scripts")]
from measure_wide import analyze, captured
import drm_sample_clock_measure as production

PIN="f0430b2faceae26e6547384145056c7b54ed8ad57d46aa922cc4e46118b05b1b"
PILOTS=(750,2250,3000)
SIGNED={"positive":450.,"negative":-450.}


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def decision(report):
    pairs=report["pilot_pairs"]
    early=pairs["early"]["750-3000"]["median"]
    late=pairs["late"]["750-3000"]["median"]
    all_pairs=[v for h in ("early","late") for v in pairs[h].values()]
    def agrees(v,absolute,relative):
        return v is not None and early is not None and v*early>0 and abs(v-early)<=max(absolute,relative*abs(early))
    passed=dict(mode_support=report["guard_support"]>=.6,
                support=all(v["n"]>=4 for v in all_pairs),
                large=early is not None and 200<=abs(early)<=1000,
                all_six=all(agrees(v["median"],25,.10) for v in all_pairs),
                same_wide=agrees(late,10,.05))
    path=None
    scale=None
    if report["qualified"]:
        path="guard_and_pilots"
        scale=report["guard"]["early"]["ppm"]
    elif all(passed.values()):
        path="pilot_spacing"
        scale=early
    return dict(path=path,ppm=scale,spacing_gates=passed,mode=report["mode"],mode_support=report["guard_support"],pairs=pairs)


def write_rf(path,rate,mode,scales,common,jumps,biased):
    grid=48000
    symbol=1280
    useful={"A":1152,"B":1024}[mode]
    guard=symbol-useful
    # Deterministically change the guard every 121–173 symbols (3.2–4.6 s).
    n_symbols=8200
    extensions=np.zeros(n_symbols,dtype=np.int64)
    if jumps:
        n=77
        cycle=(121,149,173,137)
        k=0
        while n<n_symbols:
            extensions[n]=256
            n+=cycle[k%len(cycle)]
            k+=1
    starts=np.r_[0,np.cumsum(symbol+extensions)]
    carriers=np.r_[np.arange(-useful//10,0),np.arange(1,useful//10)]
    pilot_idx=np.rint(np.asarray(PILOTS)*useful/grid).astype(int)
    rng_noise=np.random.default_rng(200327)
    cumulative=49.0
    seconds=192
    cells=0
    radio_peak=0.
    with sf.SoundFile(path,"w",rate,2,subtype="PCM_16") as file:
        for block in range(seconds//16):
            ppm=scales[block>=seconds//32]
            step=grid*(1+ppm/1e6)/rate
            input_times=cumulative+step*np.arange(16*rate)
            first,last=np.searchsorted(starts,input_times[[0,-1]],side="right")-1
            ids=np.arange(first,last+2)
            spectra=np.zeros((len(ids),useful),dtype=np.complex128)
            for k,i in enumerate(ids):
                rng=np.random.default_rng(315131+int(i))
                symbols=rng.integers(0,4,len(carriers))
                spectra[k,carriers]=np.exp(.5j*np.pi*symbols)
            for j,idx in enumerate(pilot_idx):
                extra=.28 if j==1 and biased else 0.
                phase=2*np.pi*extra*starts[ids]/grid
                spectra[:,idx]=2.1*np.exp(1j*(.42+j*.8+phase))
            wave=np.fft.ifft(spectra,axis=1)*np.sqrt(useful)
            pieces=[]
            for k,i in enumerate(ids):
                length=guard+int(extensions[i])
                pieces.extend([wave[k,-length:],wave[k]])
            source=np.concatenate(pieces)
            received=np.interp(input_times-starts[first],np.arange(len(source)),source)
            time=16*block+np.arange(len(received))/rate
            received*=np.exp(2j*np.pi*common*time)
            received+=.065*(rng_noise.normal(size=len(time))+1j*rng_noise.normal(size=len(time)))
            v=np.column_stack((received.real,received.imag))*.19
            radio_peak=max(radio_peak,float(abs(v).max()))
            assert np.max(abs(v))<1
            file.write(np.rint(v*32767).astype(np.int16))
            cumulative+=16*rate*step
            cells=int(np.searchsorted(starts,cumulative)-1)
    return dict(adc_rate=rate,source_grid_hz=grid,ofdm_mode=mode,frequency_scale_ppm=scales,common_hz=common,
                middle_pilot_bias_hz=.28 if biased else 0.,variable_guards=int(np.count_nonzero(extensions[:cells])),
                signed_frames=seconds*rate,peak_fraction=radio_peak,physical_sha256=sha(path))


def fixture_suite():
    cases=(("positive",22050,"B",(450,450),13,True,False),("negative",48000,"A",(-450,-450),-19,True,False),
           ("common_only",22050,"B",(0,0),21,False,False),("biased_middle",48000,"B",(-450,-450),7,True,True),
           ("changed_sign",44100,"A",(450,-450),-11,True,False),("variable_guard_only",22050,"B",(0,0),18,True,False))
    out={}
    with TemporaryDirectory(dir="/dev/shm",prefix="kcbs-pilot-spacing-") as temp:
        for name,rate,mode,scale,tune,jump,bias in cases:
            path=Path(temp)/(name+".wav")
            truth=write_rf(path,rate,mode,scale,tune,jump,bias)
            report=analyze(captured(path))
            chosen=decision(report)
            comparison=production.survey(path)
            check=check_implementation(chosen,comparison)
            assert chosen["mode"]==mode and not report["qualified"]
            expected=SIGNED.get(name)
            assert (chosen["path"]=="pilot_spacing")==bool(expected), (name,chosen)
            if expected is not None:
                assert abs(chosen["ppm"]-expected)<=12, (name,chosen)
            else:
                assert chosen["path"] is None
            out[name]=dict(injection=truth,decision=chosen,conventional_gates=report["gates"],guard=report["guard"],
                           signed_calibration_error_ppm=chosen["ppm"]-expected if expected else None,production=check)
            print(name,chosen["path"],chosen["ppm"],flush=True)
            path.unlink()
    return out


def check_implementation(chosen,production_report):
    actual=production_report["qualification"]
    if actual is None:
        assert chosen["path"] is None
    else:
        assert chosen["path"] is not None
        assert actual==chosen["path"],(actual,chosen)
        assert abs(production_report["discovery_ppm"]-chosen["ppm"])<1e-8
    return dict(qualification=actual,ppm=production_report["discovery_ppm"],same_decision=True)


def screening():
    directory=HERE.parent
    def read(s):
        return json.loads((directory/s).read_bytes())
    nine=read("transfer/results.json")
    assert sha(directory/"transfer/results.json")=="51045ff3e2bd39466f7c103444efab6cb5d25aff809d3e7cf6167f48756ee8f2"
    first=read("wide/results.json")
    rows={}
    for group,reports in (("original_pair",{k:v["result"] for k,v in first["inputs"].items()}),("independent_transfer",nine["results"])):
        selected={}
        for name,report in reports.items():
            chosen=decision(report)
            released=production._qualify(report["guard_support"],report["guard"],report["pilot_pairs"])
            selected[name]=dict(decision=chosen,production=check_implementation(chosen,released))
        rows[group]=selected
    return rows


if __name__=="__main__":
    assert sha(HERE/"protocol.md")==PIN
    tests=fixture_suite()
    scans=screening()
    payload=dict(protocol=PIN,code=sha(Path(__file__)),production=sha(Path(production.__file__)),fixtures=tests,screens=scans)
    (HERE/"results.json").write_text(json.dumps(payload,indent=2,allow_nan=False)+"\n")
