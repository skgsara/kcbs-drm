"""Register and test a three-repeat receiver transfer on independent historical radio."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT/"scripts"))
from project_evs_group import DIRECT_COLUMNS
from match import assay, BINS, features, Scan


PROTOCOL = "50479440ce4397d4f9e40742651f2a7da9119e8424bf9271c4a6960ff54d2dfa"
LEDGER = "f06e03e3c265ffb8056a904813713898c753bddc64aa1184b88c9e1766da81ec"


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(name, info, folder):
    file = ROOT/info["file"]
    if sha(file) != info["sha256"]:
        raise ValueError("Source signature changed: " + name)
    pcm = folder/(name+".pcm")
    # The full long FM prefix is not needed. Encode from sample zero past every used frame.
    command = ["ffmpeg", "-nostdin", "-loglevel","error","-i",str(file),"-map","0:a:0"]
    if name != "reiff":
        end = info["first_slice_seconds"][1] + 2.0
        command.extend(["-t",str(end)])
    subprocess.run([*command,"-ar","32000","-ac","1","-f","s16le",str(pcm)],check=True)
    g192 = folder/(name+".192")
    encoder = ROOT/"work/evs_gcc_independent/EVS_cod"
    subprocess.run([encoder,"-q","-max_band","SWB","13200","32",pcm,g192],
                   check=True, stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    raw = np.fromfile(g192, "<u2").reshape(-1,266)
    if not np.all(raw[:,:2]==[0x6b21,264]):
        raise ValueError("Unexpected encoder-word format")
    n = min(len(raw),pcm.stat().st_size//(2*640))
    direct = raw[:n,2:][:,np.repeat(DIRECT_COLUMNS,8)]
    if not np.isin(direct,[0x7f,0x81]).all():
        raise ValueError("Invalid received symbol")
    words = np.zeros((len(direct),33),dtype=np.uint8)
    words[:,DIRECT_COLUMNS] = np.packbits(direct==0x81,axis=1)
    return words, dict(source_sha256=info["sha256"], decoded_pcm_sha256=sha(pcm), direct_word_count=n,
                       visible_octets_sha256=sha256(words[:,DIRECT_COLUMNS].tobytes()).hexdigest(),
                       distinct_visible_mode_octets=len(np.unique(words[:,0])))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_scratch",type=Path)
    p.add_argument("new_result",type=Path)
    a = p.parse_args()
    ledger = HERE.parent/"reference/working-controls.json"
    if sha(ledger)!=LEDGER or sha(HERE/"protocol.md")!=PROTOCOL:
        raise ValueError("Protocol or allowed sources changed")
    a.new_scratch.mkdir(parents=True,exist_ok=False)
    recordings = json.loads(ledger.read_bytes())["records"]
    physical,inputs = {},{}
    for name, record in recordings.items():
        words,inputs[name] = encode(name,record,a.new_scratch)
        physical[name] = words
    templates = {}
    for name in ("williams","pyongyang-fm-fahey","vok-sraa"):
        words = physical[name]
        data,valid,_ = features(np.arange(len(words)),words)
        start = int(np.floor(10*recordings[name]["first_slice_seconds"][0]+.5))
        if not valid[start:start+BINS].all():
            raise ValueError("Clean master has absent words")
        templates[name] = data[start:start+BINS]
    target = physical["reiff"]
    coords = np.arange(len(target))
    rng = np.random.default_rng(2026120715)
    mask = rng.random((len(target)+19)//20) >= .03
    keep = mask[coords//20]
    known = [57.4,72.05,89.,103.1,120.45]
    trials = {}
    for label,accepted in (("intact", np.ones(len(target),bool)), ("group_loss",keep)):
        measured,valid,origin = features(coords[accepted],target[accepted])
        if origin!=0:
            raise ValueError("No native file origin")
        res = assay(Scan(measured,valid),templates["williams"],templates["pyongyang-fm-fahey"],
                    templates["vok-sraa"] if label=="intact" else None)
        indexes = [int(np.argmin(abs(np.asarray(known)-t))) for t in res["starts_seconds"]]
        errors = [round(res["starts_seconds"][j]-known[k],3) for j,k in enumerate(indexes)]
        correct = len(set(indexes))==3 and all(abs(e)<=.700001 for e in errors)
        res.update(registered_starts_seconds=known,errors_seconds=errors,correct_distinct_repeats=bool(correct),
                   received_words=int(accepted.sum()),received_fraction=float(accepted.mean()),
                   passes=bool(res["passed_statistics"] and correct))
        trials[label]=res
    result=dict(protocol_sha256=PROTOCOL,reference_inventory_sha256=LEDGER,encoder_sha256=sha(ROOT/"work/evs_gcc_independent/EVS_cod"),
                inputs=inputs, scenarios=trials, may_score_march=all(s["passes"] for s in trials.values()))
    with a.new_result.open("x") as dest:
        json.dump(result,dest,indent=2,allow_nan=False)
        dest.write("\n")


if __name__=="__main__":
    main()
