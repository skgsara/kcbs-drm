"""Prepare the continuous archived excerpts and receive authored 22-octet controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

from fetch import HERE, SOURCES, WORK, media

ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "partial-speech-rf"))
from transmit import DIRECT_COLUMNS, FIRST_COUNTER, MODULATOR, pack
from render import read_test_projection

N = 4800
TRAIN = ("flats", "factory", "facilities")
TEST = ("address", "weather", "snow")
CODEC = ROOT / "work/evs_gcc_independent"
PROTO = "35863d2d05e73019dcc06ffc75f460d4f9383fb0bf8065ae577b442edbddae30"
METHOD = "80be5a72947c1b0fb994fcfdbc50a61ac6648dc41304da4f3d001306a38492ce"
FIELD = ROOT / "work/dec02-spectrum"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write(path, data):
    with path.open("x") as out:
        out.write(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")


def pipeline(name):
    d = WORK / "prepared" / name
    d.mkdir(parents=True, exist_ok=True)
    item, _, expected, onset = SOURCES[name]
    source = media(name)
    with source.open("rb") as f:
        assert file_digest(f, "sha1").hexdigest() == expected
    audio = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-i", source, "-ss", str(onset),
                                     "-t", "96", "-map", "0:a:0", "-ar", "32000", "-ac", "1", "-f", "f32le", "-"])
    raw = np.frombuffer(audio, "<f4").astype(float)
    assert len(raw) == N * 640 and np.isfinite(raw).all()
    gain = min(.1 / np.sqrt(np.mean(raw ** 2)), 10 ** (-1/20) / np.max(abs(raw)))
    pcm = np.rint(raw * gain * 32768).astype("<i2")
    pcm.tofile(d / "input.pcm")
    wavfile.write(d / "input.wav", 32000, pcm)
    subprocess.run([CODEC / "EVS_cod", "-q", "-max_band", "SWB", "13200", "32", d / "input.pcm", d / "speech.192"],
                   check=True, capture_output=True)
    symbols = np.fromfile(d / "speech.192", "<u2").reshape(N, 266)
    assert np.all(symbols[:, :2] == [0x6b21, 264])
    bits = symbols[:, 2:][:, np.repeat(DIRECT_COLUMNS, 8)]
    assert np.isin(bits, [0x7f, 0x81]).all()
    visible = np.packbits(bits == 0x81, axis=1)
    direct = np.zeros((N, 33), np.uint8)
    direct[:, DIRECT_COLUMNS] = visible
    record = dict(source=item, source_sha1=expected, source_sha256=digest(source), first_seconds=onset, seconds=96,
                  input_pcm_sha256=digest(d / "input.pcm"), input_gain=gain, stock_stream_sha256=digest(d / "speech.192"))
    if name in TEST:
        packets, filler = pack(visible, 26020310 + TEST.index(name))
        raw_rows = d / "rows.bin"
        raw_rows.write_bytes(packets)
        iq = d / "challenge.wav"
        with (d / "transmission.log").open("w") as log:
            subprocess.run([MODULATOR, raw_rows, iq], cwd=d, stdout=log, stderr=subprocess.STDOUT, check=True)
        with (d / "receiver.log").open("w") as log:
            subprocess.run([sys.executable, "-B", HERE.parent / "vowel-rf/receive.py", iq, d / "native"],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        ticks, received = read_test_projection(d / "native")
        np.testing.assert_array_equal(ticks, FIRST_COUNTER * 3 + np.arange(N // 20))
        np.testing.assert_array_equal(received, direct)
        direct = received
        record.update(iq_sha256=digest(iq), native_projection_sha256=digest(d / "native/direct-slots.npz"),
                      full_received_ticks=len(ticks), filler_sha256=sha256(filler.tobytes()).hexdigest())
    else:
        ticks = FIRST_COUNTER * 3 + np.arange(N // 20)
        subprocess.run([CODEC / "EVS_dec", "-q", "32", d / "speech.192", d / "stock.pcm"], check=True, capture_output=True)
        record["stock_pcm_sha256"] = digest(d / "stock.pcm")
    mask = np.broadcast_to(DIRECT_COLUMNS, (N // 20, 20, 33))
    np.savez_compressed(d / "trimmed.npz", ticks=ticks, direct_octets=direct.reshape(-1, 20, 33), direct_octet_mask=mask)
    np.save(d / "words.npy", direct)
    modes, counts = np.unique(direct[:, 0], return_counts=True)
    record.update(first_octet_hex={f"{m:02X}": int(c) for m, c in zip(modes, counts)},
                  words_sha256=digest(d / "words.npy"), trimmed_sha256=digest(d / "trimmed.npz"))
    write(d / "receipt.json", record)
    print(name, flush=True)
    return name, record


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    if (digest(HERE / "protocol.md"), digest(HERE / "methods.md")) != (PROTO, METHOD):
        raise ValueError("Source or estimator registration differs")
    assert digest(CODEC / "EVS_cod") == "3e266c30e60fb953a05e1ab66d814f725e750df136da65ce398ff55a0b4123f7"
    with ThreadPoolExecutor(a.workers) as pool:
        output = dict(pool.map(pipeline, SOURCES))
    write(WORK / "prepared.json", dict(protocol_sha256=PROTO, methods_sha256=METHOD, sources=output,
                                       encoder_sha256=digest(CODEC / "EVS_cod"), decoder_sha256=digest(CODEC / "EVS_dec"),
                                       modulator_sha256=digest(MODULATOR), prepare_sha256=digest(Path(__file__))))
