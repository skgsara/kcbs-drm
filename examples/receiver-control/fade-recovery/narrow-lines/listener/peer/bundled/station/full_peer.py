"""Apply station speech to two separately verified receptions on their full natural clocks."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from check_peer import OUT, peer
import kcbs_station_speech as station


def load_case(name, source, expected, present, outputs, variant=None):
    directory = OUT / ("member" if name == "member" else "stable-edogawa")
    report = peer.read(directory / "report.json")
    base, = report["speech"]["files"]
    rate, samples = wavfile.read(source, mmap=True)
    assert rate == 32000 and samples.dtype == np.int16 and peer.digest(source) == expected
    first = base["first_native_tick"] * 20 + base["first_slot"]
    mask = np.zeros(len(samples)//640, bool)
    for a, b in base["received_ranges"]:
        mask[a:a+b] = True
    assert mask.sum() == present
    if variant is not None:
        station.BLOCK = variant
    row = dict(base, samples=len(samples), file=str(source.resolve()), sha256=expected)
    station.apply_received(directory / "radio", outputs, [row])
    path = outputs / row["file"]
    _, audio = wavfile.read(path, mmap=True)
    assert audio.shape == samples.shape and not audio.reshape(-1,640)[~mask].any()
    assert peer.digest(path) == row["sha256"]
    signed_hash = sha256(memoryview(audio).cast('B')).hexdigest()
    meta = dict(source_wav=expected, station_wav=row["sha256"], signed_pcm=signed_hash,
                model=row["station_model_sha256"], gain=row["station_gain"], peak=row["station_peak"],
                samples=len(audio), missing_word_samples=int((~mask).sum())*640, received_words=int(mask.sum()),
                native_origin=first, projection=report["speech"]["projection_sha256"])
    return meta, audio.reshape(-1,640), np.flatnonzero(mask)+first


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("member_base", type=Path)
    parser.add_argument("member_flac", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    member_ref = peer.read(HERE.parent / "member-complete/speech-reference.json")
    edogawa_ref = peer.read(HERE / "results.json")
    baseline = peer.read(HERE.parent / "speech/results.json")["estimates"]["bundled_pitch"]
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        member, edogawa, alternate = (root / k for k in ("member", "edogawa", "alternate"))
        for p in (member, edogawa, alternate):
            p.mkdir()
        left, x, a = load_case("member", args.member_base, member_ref["speech_wav_sha256"], 67224, member)
        right_source = OUT / "stable-edogawa/speech-001.wav"
        right, y, b = load_case("edogawa", right_source, peer.read(OUT / "stable-edogawa/report.json")["speech"]["files"][0]["sha256"], 6557, edogawa)
        assert right["station_wav"] == edogawa_ref["speech_wav"] and right["signed_pcm"] == edogawa_ref["speech_pcm"]
        repeat, _, other = load_case("member", args.member_base, member_ref["speech_wav_sha256"], 67224, alternate, variant=191)
        assert left == repeat and np.array_equal(a, other)
        shared = np.intersect1d(a,b)
        inside = shared[peer.interior(shared,50)]
        after = np.intersect1d(inside+250, b[peer.interior(b,50)])
        fixed = after-250
        assert (len(shared),len(inside),len(fixed)) == (6478,3970,3101)
        checks = {}
        for label, idx, jdx in (("all",shared,shared),("interior",inside,inside),("matched",fixed,fixed),
                                ("five_seconds_later",fixed,after)):
            station_result = peer.metrics(x[idx-left["native_origin"]], y[jdx-right["native_origin"]])
            checks[label] = dict(station=station_result, pitch_correlation=baseline[label]["waveform_correlation"])
        if not args.member_flac.exists():
            sf.write(args.member_flac, x.reshape(-1), 32000, format="FLAC", subtype="PCM_16")
        h = sha256()
        for chunk in sf.blocks(args.member_flac, blocksize=131072, dtype="int16"):
            h.update(chunk.astype("<i2", copy=False).tobytes())
        assert h.hexdigest() == left["signed_pcm"]
        result = dict(member=left, edogawa=right, member_flac=peer.digest(args.member_flac),
                      independent_block_sizes=[256,191], clock_comparison=checks, code=peer.digest(Path(__file__)))
        args.result.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
