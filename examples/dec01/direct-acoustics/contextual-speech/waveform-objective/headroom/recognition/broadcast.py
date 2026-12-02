"""Freeze three blind November 28 recognitions, then score after the combined hypothesis seal."""
import argparse
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import soundfile as sf

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parents[3]
ROOT = ACOUSTICS.parents[2]
WORK = ROOT/"work/dec02-spectrum"
FORECAST = WORK/"contextual-speech/waveform-objective/headroom/forecasts.json"
PRIOR = ACOUSTICS/"neural-vocoder/recognition/broadcast.py"
RECOGNITION_PROTOCOL = "2f3114ab22390b78bc1a2d0463aeee3d652244d932972a921f9d9235213bc0c9"
ACOUSTIC_PROTOCOL = "5e704ad8930a060ba48ba7cd45bc01c1d3f4d0a1417e38f1b1c65b45e5338f67"
PRIOR_CODE = "eaa1582aa81aa8a951df57196711c8d2c29c402b1870a1c6bf1289c861d9d6d8"
PRIOR_RESULT = "6297c7a00b8830ae5f40561b7e6077b73efada8dbf07dc71954a34bb4bbc2701"
MODEL = "eea36124087fed26c59996a4761519458e3bd185e8ea9d9865ad8760c4a1d989"
RECOGNIZER = "f03e2a8166953c25ba274ce6481a762cfa33007ec1c70a68888f0f9f21697d68"
ARMS = ("source","prior","candidate")


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    with path.open("x") as f:
        f.write(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def registration():
    for path, pin in [(HERE/"protocol.md",RECOGNITION_PROTOCOL),(HERE.parent/"protocol.md",ACOUSTIC_PROTOCOL),
                      (PRIOR,PRIOR_CODE),(ACOUSTICS/"open-korean-recognition/recognize.py",RECOGNIZER)]:
        if digest(path)!=pin:raise ValueError(f"Unregistered code or protocol at {path}")
    delivered=read(FORECAST)
    if delivered["protocol_sha256"]!=ACOUSTIC_PROTOCOL or len(delivered["sources"])!=19 or any(set(r)!={"source","prior","level","prior_limited","candidate","shifted"}
            for r in delivered["sources"].values()):
        raise ValueError("Incomplete headroom forecast seal")
    return delivered["sources"]["nov28"]


def prior_module():
    # Called only in isolated worker processes, including the scoring worker:
    # the earlier recognizer uses bare names such as 'lexical' and 'score'.
    sys.path.insert(0,str(WORK/"open-speech/python"))
    spec=spec_from_file_location("frozen_neural_vocoder_broadcast_reader",PRIOR)
    module=module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fresh(*args):
    subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),*map(str,args)],check=True)


def freeze(jobs, tokenfile):
    """Run one new interpreter/model per arm; each passage gets its own Kaldi recognizer."""
    known=registration()
    tokenfile=Path(tokenfile)
    if set(jobs)!=set(ARMS):raise ValueError("Missing or extra broadcast arms")
    if tokenfile.exists():raise FileExistsError(tokenfile)
    checked={}
    for arm in ARMS:
        job=jobs[arm]
        path=Path(job["path"]).resolve(strict=True)
        if job["sha256"]!=known[arm]["sha256"] or digest(path)!=job["sha256"]:
            raise ValueError(f"Sealed November 28 source differs: {arm}")
        info=sf.info(path)
        if (info.frames,info.samplerate,info.channels,info.subtype)!=(9497600,32000,1,"PCM_16"):
            raise ValueError("Missing complete 32 kHz broadcast PCM")
        checked[arm]=(path,job["sha256"])
    records={}
    with TemporaryDirectory() as tmp:
        for name,(path,pin) in checked.items():
            local=Path(tmp)/(name+".json")
            fresh("listen",name,path,pin,local)
            records[name]=read(local)
    save(tokenfile,dict(protocol_sha256=RECOGNITION_PROTOCOL,acoustic_protocol_sha256=ACOUSTIC_PROTOCOL,
                        code_sha256=digest(Path(__file__)),forecast_sha256=digest(FORECAST),
                        model_sha256=MODEL,recognizer_sha256=RECOGNIZER,arms=records))
    return digest(tokenfile)


def listen(arm,path,pin,out):
    known=registration()
    if arm not in ARMS or known[arm]["sha256"]!=pin:raise ValueError("Unknown forecast")
    prior=prior_module()
    prior.model_check(prior.readback.MODEL)
    _,result=prior.listen((arm,path,pin))
    save(out,result)


def combined_seal(tokenfile):
    combined=tokenfile.with_name("combined-seal.json")
    ledger=read(combined)
    if (ledger["protocol_sha256"]!=RECOGNITION_PROTOCOL or ledger["broadcast_token_sha256"]!=digest(tokenfile)
            or ledger["authored_token_sha256"]!=digest(tokenfile.with_name("authored-tokens.json"))
            or ledger["broadcast_code_sha256"]!=digest(Path(__file__)) or ledger["forecasts_sha256"]!=digest(FORECAST)):
        raise ValueError("Combined hypothesis seal differs")
    return combined


def scored(tokenfile):
    combined=combined_seal(tokenfile)
    known=registration()
    prior=prior_module()
    doc=read(tokenfile)
    if (doc["model_sha256"]!=MODEL or doc["recognizer_sha256"]!=RECOGNIZER or
            doc["protocol_sha256"]!=RECOGNITION_PROTOCOL or doc["code_sha256"]!=digest(Path(__file__)) or
            doc["forecast_sha256"]!=digest(FORECAST) or set(doc["arms"])!=set(ARMS)):
        raise ValueError("Wrong recognition or forecast provenance")
    for name,r in doc["arms"].items():
        if r["wav_sha256"]!=known[name]["sha256"] or set(r["passages"])!={"57","95"}:
            raise ValueError("Incomplete sealed hypothesis")
        for v in r["passages"].values():
            if v["token_count"]!=len(v["tokens"]) or v["timed_tokens_sha256"]!=prior.readback.hashed_json(v["tokens"]):
                raise ValueError("Recognition token checksum mismatch")

    reference,_,timing=prior.reference_controls()
    from score import distance,hangul
    previous=prior.load_pinned(PRIOR.parent/"broadcast-result.json",PRIOR_RESULT)
    rows={}
    for name,item in doc["arms"].items():
        results={}
        for start, other in zip(prior.STARTS,reversed(prior.STARTS),strict=True):
            key=str(start);r=item["passages"][key]
            words=prior.ordered_words(r["tokens"],hangul)
            shifted=prior.ordered_words(r["tokens"],hangul,half_shift=True)
            results[key]=dict(
                correct=prior.readback.compare(reference[key],words,distance),
                swapped_am=prior.readback.compare(reference[str(other)],words,distance),
                half_shifted_drm=prior.readback.compare(reference[key],shifted,distance),
                timed_tokens_sha256=r["timed_tokens_sha256"],hangul_sha256=prior.text_digest(words),
                half_shifted_hangul_sha256=prior.text_digest(shifted),am_hangul_sha256=prior.text_digest(reference[key]))
        rows[name]=dict(wav_sha256=item["wav_sha256"],passages=results)
    if rows["source"]!=previous["arms"]["source"]:
        raise ValueError("Previous released recognition or its AM controls differ")
    gates={}
    for start in prior.STARTS:
        key=str(start);trial=rows["candidate"]["passages"][key]
        checks={arm:prior.better(trial["correct"],rows[arm]["passages"][key]["correct"]) for arm in ("source","prior")}
        checks.update({arm:prior.better(trial["correct"],trial[arm]) for arm in ("swapped_am","half_shifted_drm")})
        gates[key]=checks
    return dict(protocol_sha256=RECOGNITION_PROTOCOL,code_sha256=doc["code_sha256"],
                forecast_sha256=doc["forecast_sha256"],token_sha256=digest(tokenfile),combined_seal_sha256=digest(combined),
                model_sha256=MODEL,recognizer_sha256=RECOGNIZER,prior_result_sha256=PRIOR_RESULT,
                am_wav_sha256=timing["am_sha256"],broadcast_iq_sha256=timing["programme_iq_sha256"],
                arms=rows,gates=gates,matched_released=True,passes=all(all(v.values()) for v in gates.values()))


def score(tokenfile):
    """Check the combined hypothesis seal; return counts and hashes without any recognized text."""
    tokenfile=Path(tokenfile).resolve(strict=True)
    combined_seal(tokenfile)
    with TemporaryDirectory() as tmp:
        result=Path(tmp)/"result.json"
        fresh("measure",tokenfile,result)
        return read(result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="task",required=True)
    worker=sub.add_parser("listen")
    worker.add_argument("arm",choices=ARMS);worker.add_argument("path",type=Path)
    worker.add_argument("pin");worker.add_argument("out",type=Path)
    measure=sub.add_parser("measure")
    measure.add_argument("tokens",type=Path);measure.add_argument("out",type=Path)
    args=parser.parse_args()
    if args.task=="listen":listen(args.arm,args.path,args.pin,args.out)
    else:save(args.out,scored(args.tokens))
