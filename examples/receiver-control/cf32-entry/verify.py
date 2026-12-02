"""Compare the five-minute public 6140 kHz CF32 with the previously received float WAV."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
FIELD = ROOT/"work/dec02-spectrum"
RAW_SHA = "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
WAV_SHA = "31cbb43ae9d6e196d32fb1a2ead8f5a82d8fbec1e0480540eba31b1133ffd6ff"
MATCHES = {
    "rf/signalling.bits":"c9492d88c2dbeb7f7c2b6ab9d36038645e044534207ad4a9d3ca2f43c2408fa1",
    "rf/msc.bin":"52553b8c36ba1471219d417da39d0eb7d360c534216f1d6e105c39d6eba98a93",
    "transport/packets.npz":"47f2ac51621cc748c937b872732273ae832606e1e524057fd0a9de5572d3c28b",
    "transport/data_units.npz":"758b8180907806d47bdac165a59c11ab52be455c57178bd2db91042646370a6e",
    "transport/groups.npz":"13e415828cccf7312e4ffc61c18e5e761ba096b1a88291be86af3044916f8fc8",
    "transport/direct-slots.npz":"a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e",
    "estimated-speech/estimate-001.wav":"b9ea54c7423a390d7a803ee7e3aeac2f595c9630ad0aa7b7b78dc6682efb00d4",
}


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify(native, wrapped):
    a,b = read(native/"report.json"),read(wrapped/"report.json")
    raw,reference = Path(a["source"]),Path(b["source"])
    if sha(raw)!=RAW_SHA or sha(reference)!=WAV_SHA:
        raise ValueError("Different original recording or archived wrapper")
    pairs=0
    with raw.open("rb") as source, sf.SoundFile(reference) as wav:
        if (wav.samplerate,wav.channels,wav.subtype)!=(12000,2,"FLOAT"):
            raise ValueError("Unexpected reference WAV")
        for block in wav.blocks(blocksize=262144,dtype="float32",always_2d=True):
            if block.astype("<f4",copy=False).tobytes()!=source.read(8*len(block)):
                raise ValueError("Wrapper samples differ from original CF32")
            pairs+=len(block)
        if source.read(1) or pairs!=3600000:raise ValueError("Unexpected raw extent")
    for key in ("sample_pairs","consumed_sample_pairs","sample_rate_hz","status","native_rows","services",
                "crc_valid_assigned_units","unique_complete_counters","coverage","direct_slots","audio","estimated_speech"):
        if a[key]!=b[key]:raise ValueError(f"Receiver ledgers differ at {key}")
    if (a["source_format"]!="CF32" or a["consumed_sample_pairs"]!=pairs or
            [s["service_id"] for s in a["services"]]!=["A00002"]):
        raise ValueError("Incorrect service, duration or format")
    for path, expected in MATCHES.items():
        if sha(native/path)!=expected or sha(wrapped/path)!=expected:
            raise ValueError(f"Receiver files disagree: {path}")
    return dict(raw_cf32_sha256=RAW_SHA,earlier_float_wav_sha256=WAV_SHA,complex_sample_pairs_checked=pairs,
                source_sample_rate_hz=12000,channels=["I","Q"],encoding="little-endian IEEE float32",
                service_id="A00002",native_rows=a["native_rows"],crc_valid_units=a["crc_valid_assigned_units"],
                complete_groups=a["unique_complete_counters"],direct_words=a["coverage"]["accepted_transport_slots"],
                verified_audio_words=a["audio"]["supplied_words"],estimated_speech_samples=a["estimated_speech"]["estimated_samples"],
                matched_sha256=MATCHES,implementation_sha256={f:sha(ROOT/"scripts"/f)
                    for f in ("receive_drm_iq.py","extract_iq_channel.py")})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("native",type=Path)
    p.add_argument("wrapped",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    result=verify(args.native,args.wrapped)
    with args.output.open("x") as out:
        out.write(json.dumps(result,indent=2)+"\n")
