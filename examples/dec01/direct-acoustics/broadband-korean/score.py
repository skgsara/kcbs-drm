"""Score the four sealed broadband estimates on the established Korean and AM clocks."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("broadband_trajectory_comparator", HERE.parent/"spectrum-trajectory/evaluate.py")
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
base = previous.prev
ROOT, FIELD = base.ROOT, base.FIELD
OUT = FIELD/"broadband-korean/out"
ARMS = ("source", "candidate", "static", "shuffled")
SOURCES = ("kss", "fleurs", *base.HOLD, "nov28")
PROTOCOL = "b0560ea8df68c22dd3b3963df3bbad87bfc0a09b7098f94a0e05102c02b08e60"
PRIOR_SCORES = "ff5bcf574c8737f82fabe78b9a8cde3b731fa4d7f673417cc9c44edffb06d472"
KSS_SEAL = "288547af2ec4ce8b2689a83cca59fd742bd9a76676802c831bf95d9db313527d"


def inventory(seal_path):
    """Verify all 44 forecasts before the scorer can open an independent reference."""
    record = base.read(seal_path)
    if set(record["sources"]) != set(SOURCES):
        raise ValueError("Incomplete 11-source forecast")
    base.checked(HERE/"protocol.md", PROTOCOL)
    protocol = PROTOCOL
    if record.get("protocol_sha256", protocol) != protocol:
        raise ValueError("Wrong registration")
    old = base.read(base.checked(base.OLD/"sealed.json",base.BASELINE))["sources"]
    forced = base.read(base.checked(previous.FLEURS/"frozen.json",previous.FORCED))
    files, levels = {}, {}
    for name in SOURCES:
        rows = record["sources"][name]["arms"]
        if set(rows) != set(ARMS):
            raise ValueError(f"Expected all four arms at {name}")
        former = forced["files"]["waveform"] if name == "fleurs" else old[name]["files"]["source"]
        folder = previous.FLEURS if name == "fleurs" else ROOT
        original = base.load_wave(base.checked(folder/former["path"],former["sha256"]))
        entries, profile = {}, {}
        for arm in ARMS:
            path = base.checked(seal_path.parent/name/(arm+".wav"), rows[arm]["sha256"])
            pcm = base.load_wave(path)
            if len(pcm) != len(original):
                raise ValueError(f"Forecast length mismatch at {name}/{arm}")
            if arm == "source":
                np.testing.assert_array_equal(original,pcm)
            rails = int(np.count_nonzero((pcm == -32768)|(pcm == 32767)|(pcm == -32767)))
            saturated = rows[arm]["saturated_samples"]
            if isinstance(saturated,bool) or not isinstance(saturated,int) or not 0 <= saturated <= rails:
                raise ValueError(f"Inconsistent saturation at {name}/{arm}")
            power = np.mean((pcm.astype(float)/32768.)**2)
            if not np.isfinite(power) or power <= 0:
                raise ValueError("Unexpected silent or nonfinite complete forecast")
            profile[arm] = dict(samples=len(pcm), sha256=rows[arm]["sha256"],
                                signed_pcm_sha256=sha256(pcm.astype("<i2",copy=False).tobytes()).hexdigest(),
                                saturated_samples=saturated, saturated_fraction=saturated/len(pcm),
                                at_or_beyond_symmetric_rails=rails,rms_dbfs=float(10*np.log10(power)))
            entries[arm] = {"path":str(path.resolve()), "sha256":rows[arm]["sha256"]}
        profile["source"]["archived_wav_sha256"] = former["sha256"]
        files[name], levels[name] = entries, profile
    return files, levels, forced


def summary(rows):
    result = {"observations":len(rows)}
    result["medians"] = {k:float(np.median([r[k]["estoi"] for r in rows])) for k in ARMS}
    result["candidate_minus"] = {k:float(np.median([r["candidate"]["estoi"]-r[k]["estoi"] for r in rows]))
                                 for k in ARMS if k!="candidate"}
    result["at_or_above_060"] = {k:int(sum(r[k]["estoi"]>=.60 for r in rows)) for k in ARMS}
    return result


def assert_previous(found, archived):
    if set(found)!=set(archived):
        raise ValueError("Comparison source set changed")
    for name,row in found.items():
        for key, expected in archived[name]["source"].items():
            if abs(row["source"][key]-expected)>1e-10:
                raise ValueError(f"Published source result changed at {name}/{key}")


def run(seal_path):
    base.checked(Path(previous.__file__),"2727a97dde549a79142ed4133e6a841c1d6cfdd5823f4942408b2b36435e1670")
    base.checked(Path(base.__file__),previous.CHECK_EVALUATE)
    seal_sha = base.digest(seal_path)
    files, levels, forced = inventory(seal_path)
    # Only the fixed scoring routines are needed; the Vocos inference engine is independent.
    from pystoi import stoi
    path = base.checked(HERE.parent/"simulcast-validation/extended/check_pcm.py",
                        "b275400682f42d773c079a1458ddc77db6d11440e0061a06a70206fb04126de5")
    spec = spec_from_file_location("broadband_fixed_am", path)
    am_metric = module_from_spec(spec)
    spec.loader.exec_module(am_metric)
    def quality(ref, estimate, seed):
        np.random.seed(seed)
        x,y = ref.astype(float),estimate.astype(float)
        return dict(estoi=float(stoi(x,y,32000,extended=True)),
                    level_db=float(10*np.log10(np.mean(y*y)/np.mean(x*x))),
                    rail_fraction=float(np.mean((estimate==32767)|(estimate==-32768))))
    metric = SimpleNamespace(quality=quality, waveform_quality=am_metric.waveform_quality)
    earlier = base.read(base.checked(HERE.parent/"spectrum-trajectory/acoustic.json",PRIOR_SCORES))
    grouped = {}
    kss = base.read(base.checked(previous.KSS/"frozen.json",KSS_SEAL))
    for name, dirpath, meta, n in (("kss",previous.KSS,kss,32),("fleurs",previous.FLEURS,forced,24)):
        def reference(arm):
            ref=meta["files"][arm]
            return base.load_wave(base.checked(dirpath/ref["path"],ref["sha256"]))
        ledger=[(r["filename"],r["start_sample"],r["end_sample"],20261202+i) for i,r in enumerate(meta["utterances"])]
        if (len(ledger)!=n or len({r[0] for r in ledger})!=n
                or any(not 0<=a<b<=levels[name]["source"]["samples"] for _,a,b,_ in ledger)):
            raise ValueError("Invalid utterance bounds")
        grouped[name]=previous.authored(files[name],ledger,reference("stock"),reference("clean"),metric,None)
    fresh=base.read(base.checked(HERE.parent/"waveform-speech-objective/level-calibration/fresh-eight.json",
                                 "e68fc3087233acac3928ea90a538a969c98328057c833d4a3ea442c674a83249"))
    decoder=base.checked(ROOT/"work/evs_gcc_independent/EVS_dec",fresh["decoder_sha256"])
    seoul={}
    with TemporaryDirectory() as tmp:
        for r in fresh["sources"]:
            who=r["source"]
            stream=base.checked(FIELD/"speaker-diversity/holdouts"/who/"speech.192",r["reference_stream_sha256"])
            out=Path(tmp)/(who+".pcm")
            subprocess.run([decoder,"-q","32",stream,out],check=True,capture_output=True)
            ref=np.fromfile(base.checked(out,r["reference_pcm_s16le_sha256"]),"<i2")
            seoul.update(previous.authored(files[who],[(who,0,len(ref),r["estoi_seed"])],ref,None,metric,None))
    grouped["seoul"]=seoul
    for k,rows in grouped.items():
        assert_previous(rows,earlier["sources"][k])
    prior=base.read(base.checked(ROOT/"examples/receiver-control/estimated-speech/waveform-scores.json",
                                 "1218b4054f60ef0aa36ae3848dde5c5412f448597b24e2207c0542aa6defc4d1"))
    am,rate=sf.read(base.checked(FIELD/"simulcast-validation/comparison/6100.wav",prior["am_sha256"]))
    if rate!=12000 or am.ndim!=1:raise ValueError("Wrong AM reference")
    waves={arm:base.load_wave(Path(r["path"])) for arm,r in files["nov28"].items()}
    radio={}
    for a,b in ((57,76),(95,114)):
        radio[f"{a}-{b}"]={k:metric.waveform_quality(y[32000*a:32000*b],am,a*50,0,-326) for k,y in waves.items()}
    assert_previous(radio,earlier["radio"])
    measures={k:summary(list(v.values())) for k,v in grouped.items()}
    radio_diff={k:r["candidate"]["fixed"]-r["source"]["fixed"] for k,r in radio.items()}
    quality_gates={
        "kss":measures["kss"]["candidate_minus"]["source"]>=.010,
        "seoul":measures["seoul"]["candidate_minus"]["source"]>=.010,
        "fleurs":measures["fleurs"]["candidate_minus"]["source"]>=0.,
        **{k+"_better_than_controls":all(measures[k]["candidate_minus"][a]>0 for a in ("static","shuffled")) for k in ("kss","seoul")},
        **{k+"_am":v>=.005 for k,v in radio_diff.items()},
        "seoul_level":all(abs(r["candidate"]["level_db"])<=6. or abs(r["candidate"]["level_db"])<abs(r["source"]["level_db"]) for r in seoul.values()),
        "clipping":all(r["candidate"]["saturated_fraction"]<.01 for r in levels.values()),
    }
    if base.digest(seal_path)!=seal_sha:
        raise ValueError("Forecast seal changed during scoring")
    return dict(protocol_sha256=base.digest(HERE/"protocol.md"), seal_sha256=seal_sha, scorer_sha256=base.digest(Path(__file__)),
                prior_comparison_sha256=PRIOR_SCORES, sources=grouped, summary=measures, radio=radio,
                temporal_control_seconds=5, fixed_reference_start_seconds=-5.26-326/12800,
                radio_candidate_minus_source=radio_diff,
                am_at_or_above_060={k:int(sum(r[k]["fixed"]>=.60 for r in radio.values())) for k in ARMS},
                levels=levels, gates=quality_gates, passes=all(quality_gates.values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seal",type=Path,default=OUT/"seal.json")
    parser.add_argument("--out",type=Path,default=HERE/"acoustic.json")
    args=parser.parse_args()
    with threadpool_limits(limits=1):
        result=run(args.seal)
    with args.out.open("x") as handle:
        handle.write(json.dumps(result,indent=2,allow_nan=False)+"\n")
