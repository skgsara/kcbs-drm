"""Independent attributed UN floor speech on a true authored RF with the frozen northern model."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import subprocess
import sys
from urllib.request import Request, urlopen

import numpy as np
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits
from vosk import Model, SetLogLevel

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fetch import WORK
import prepare

# The older RF instrument loads its own module named score.
sys.path.insert(0, str(HERE.parent))
import baseline
import model
import screen
spec = spec_from_file_location("narration_score", HERE.parent / "score.py")
score = module_from_spec(spec)
spec.loader.exec_module(score)

AC = HERE.parents[1]
sys.path.insert(0, str(AC / "korean-readback"))
from transmission import transmit

NAME = "un-floor"
DIR = WORK / "independent-address"
FILE = WORK / "media/72_KP_FL.mp3"
URL = "https://s3.amazonaws.com/downloads.unmultimedia.org/radio/library/ltd/mp3/ga/2017/72_KP_FL.mp3"
PIN = "7d03763b460114b7dbc030ffb0a77aa99e4e6e1a576de58aef570a1ab8cd423a"
PROTOCOL = "66a2f5782d9cb1a378cb10853913ecf3d212a313e5275e7b745bf02fdbc82556"


def make():
    if not FILE.exists():
        with urlopen(Request(URL, headers={"User-Agent":"kcbs-drm-audio-research/1"}), timeout=90) as r:
            FILE.write_bytes(r.read())
    assert model.digest(FILE) == PIN
    d = WORK / "prepared" / NAME
    d.mkdir(exist_ok=False)
    raw = np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",FILE,"-ss","150","-t","96",
                         "-map","0:a:0","-ar","32000","-ac","1","-f","f32le","-"]), "<f4").astype(float)
    assert len(raw) == 4800*640
    gain = min(.1/np.sqrt(np.mean(raw**2)), 10**(-1/20)/np.max(abs(raw)))
    pcm = np.rint(raw*gain*32768).astype("<i2")
    transmit(d, [], pcm, PROTOCOL, 26020391, dict(source_url=URL, source_sha256=PIN, seconds=[150,246], input_gain=gain))
    meta = score.read(d/"sender.json")
    subprocess.run([sys.executable,"-B",AC/"vowel-rf/receive.py",d/"challenge.wav", d/"native"], check=True, capture_output=True)
    ticks, words = prepare.read_test_projection(d/"native")
    assert np.array_equal(ticks,prepare.FIRST_COUNTER * 3 + np.arange(240)) and words.shape == (4800,33)
    assert sha256(words[:, prepare.DIRECT_COLUMNS].tobytes()).hexdigest() == meta["visible_sha256"]
    np.save(d/"words.npy",words)
    np.savez_compressed(d/"trimmed.npz",ticks=ticks,direct_octets=words.reshape(-1,20,33),
                        direct_octet_mask=np.broadcast_to(prepare.DIRECT_COLUMNS,(240,20,33)))
    rec = dict(input_pcm_sha256=model.digest(d/"input.pcm"),stock_stream_sha256=meta["stream_sha256"],
               iq_sha256=meta["iq_sha256"],native_projection_sha256=model.digest(d/"native/direct-slots.npz"),
               trimmed_sha256=model.digest(d/"trimmed.npz"),native_ticks=len(ticks),source_sha256=PIN)
    prepare.write(d/"receipt.json",rec)
    return rec


def original(name):
    pcm = np.fromfile(WORK / "prepared" / name / "input.pcm", "<i2")
    return np.clip(np.rint(resample_poly(pcm.astype(float),1,2)), -32768,32767).astype("<i2")


def selection():
    prior = score.read(WORK/"screen.json")
    vad, speaker = screen.session("silero"), screen.session("speaker")
    SetLogLevel(-1)
    recognizer = Model(str(WORK.parent/"open-speech/vosk-model-small-ko-0.22"))
    p = original(NAME)
    v = screen.speech_fraction(p,vad)
    tokens = screen.accepted_tokens(p, recognizer)
    donor = []
    older = []
    for n in (*prior["donor_programmes"],"address"):
        source = original(n)
        for row in prior["sources"][n]:
            if row["admitted"]:
                k = row["block"]
                vec = screen.speaker_embedding(source[k*128000:(k+1)*128000],speaker)
                (older if n == "address" else donor).append(vec)
    rows = []
    for i, (fraction,t) in enumerate(zip(v,tokens)):
        eligible = bool(fraction>=.6 and t>=3)
        r = dict(block=i,speech_fraction=float(fraction),korean_tokens=int(t),speech_eligible=eligible,admitted=False)
        if eligible:
            vec = screen.speaker_embedding(p[i*128000:(i+1)*128000],speaker)
            r["maximum_training_cosine"] = max(float(vec @ e) for e in donor)
            r["maximum_previous_address_cosine"] = max(float(vec @ e) for e in older)
            r["admitted"] = r["maximum_training_cosine"] < .4
        rows.append(r)
    return rows


def forecast(rec):
    mod, state = baseline.listen.prepare_speech(baseline.listen.GRAPH)
    baseline.one(NAME,mod,state,{"sources":{NAME:rec}})
    weights = WORK/"weights.npz"
    expected = "83a44109ed599f18726c40f78bbf82cfd34649d49beceb587be53650acae8bea"
    assert model.digest(weights) == expected
    with np.load(weights,allow_pickle=False) as z:
        coeff={k:z[k] for k in z.files}
    arms = model.forecasts(coeff,NAME)
    return dict(arms=arms,weights_sha256=expected,protocol_sha256=PROTOCOL,receiver=rec)


def run():
    assert model.digest(HERE/"protocol.md") == PROTOCOL
    DIR.mkdir(exist_ok=False)
    rec = make()
    rows = selection()
    prepare.write(DIR/"screen.json",dict(rows=rows))
    seal = forecast(rec)
    prepare.write(DIR/"forecasts.json",seal)
    for a,meta in seal["arms"].items():
        assert model.digest(WORK/meta["path"]) == meta["sha256"]
    result = score.cohort(NAME,seal["arms"],rows)
    admitted = result["admitted_blocks"]
    ns = result["stock"]
    gates = dict(four_voice_qualified_blocks=len(admitted)>=4,
                 gain_above_baseline_point01=bool(admitted) and ns["candidate"]["whole_estoi"]-ns["baseline"]["whole_estoi"]>=.01,
                 beats_static=bool(admitted) and ns["candidate"]["whole_estoi"]>ns["static"]["whole_estoi"],
                 beats_shuffled=bool(admitted) and ns["candidate"]["whole_estoi"]>ns["shuffled"]["whole_estoi"])
    prepare.write(DIR/"results.json",dict(source=rec,voice_blocks=rows,result=result,
                  forecast_sha256=model.digest(DIR/"forecasts.json"),gates=gates,passed=all(gates.values())))


if __name__=="__main__":
    with threadpool_limits(1):
        run()
