"""Fetch and characterize the frozen Korean Common Voice 17 donor set."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
from tempfile import TemporaryDirectory
import urllib.request

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REPO = "fsicoli/common_voice_17_0"
REVISION = "8262c16bf297c87a9cd88c51997c4758ed7a8ba2"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}"
PARTITIONS = ("train", "dev")
TAR_SIZES = {"train":14469120,"dev":10441728}
FILE_PATTERN = re.compile(r"common_voice_ko_[0-9]+\.mp3")
BANDS = ((100,4000), (4000,8000), (8000,15000))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fetch(path, limit):
    with urllib.request.urlopen(f"{BASE}/{path}",timeout=120) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"download exceeds expected size: {path}")
    return data


def table(data):
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t")


def audio_stats(path):
    pcm, rate = sf.read(path, always_2d=True, dtype="float64")
    size = round(0.032 * rate)
    if len(pcm) < size:
        raise ValueError(f"recording shorter than one spectral window: {path}")
    # Sum channel power independently so opposite polarities cannot cancel a recording.
    frames = np.lib.stride_tricks.sliding_window_view(pcm, size, axis=0)[::size//2]
    power = (np.abs(np.fft.rfft(frames * np.hanning(size), axis=-1))**2).sum(axis=(0,1))
    freq = np.fft.rfftfreq(size, 1/rate)
    bands = [float(power[(freq >= start) & (freq < stop)].sum()) for start,stop in BANDS]
    if min(bands) <= 0:
        raise ValueError(f"unmeasurable spectrum: {path}")
    return dict(sample_rate=rate, samples=len(pcm), channels=pcm.shape[1], seconds=len(pcm)/rate,
                band_power=bands, mid_to_low_db=float(10*np.log10(bands[1]/bands[0])),
                high_to_low_db=float(10*np.log10(bands[2]/bands[0])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True,help="new directory under the repository workspace")
    args = parser.parse_args()
    target = args.out.resolve()
    target.relative_to(ROOT)
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        parser.error("--out must be a new directory")
    protocol = HERE/"source-protocol.md"
    if sha(protocol.read_bytes()) != (HERE/"source-protocol.sha256").read_text().split()[0]:
        raise ValueError("source registration differs")
    duration_tsv = fetch("transcript/ko/clip_durations.tsv", 150000)
    durations = {r["clip"]:int(r["duration[ms]"]) for r in table(duration_tsv)}
    names,seen={},set()
    hashes={"transcript/ko/clip_durations.tsv":sha(duration_tsv)}
    for partition in PARTITIONS:
        name = f"transcript/ko/{partition}.tsv"
        data = fetch(name, 200000)
        hashes[name] = sha(data)
        for row in table(data):
            speaker, clip = row["client_id"], row["path"]
            if not FILE_PATTERN.fullmatch(clip) or row['locale'] != 'ko' or not speaker:
                raise ValueError("unrecognized metadata")
            if clip in seen:
                continue
            seen.add(clip)
            names.setdefault(speaker,[]).append((clip,partition))
    chosen = {}
    speakers = {}
    for client, inventory in sorted(names.items()):
        speaker = "cv17-" + sha(client.encode())[:12]
        if speaker in speakers:
            raise ValueError("speaker abbreviation collision")
        speakers[speaker] = []
        total = 0
        for clip,partition in sorted(inventory):
            chosen[clip] = (speaker,partition)
            total += durations[clip]
            if total >= 110000:
                break

    with TemporaryDirectory(dir=target.parent) as scratch:
        dest = Path(scratch)/"donors"
        dest.mkdir()
        for partition in PARTITIONS:
            name = f"audio/ko/{partition}/ko_{partition}_0.tar"
            data = fetch(name,TAR_SIZES[partition])
            if len(data) != TAR_SIZES[partition]:
                raise ValueError(f"short download: {name}")
            hashes[name] = sha(data)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                for member in archive:
                    clip = Path(member.name).name
                    selected = chosen.get(clip)
                    if selected is None or selected[1] != partition or not member.isfile():
                        continue
                    speaker = selected[0]
                    outfile = dest/speaker/clip
                    outfile.parent.mkdir(exist_ok=True)
                    with outfile.open("xb") as fp:
                        raw = archive.extractfile(member).read()
                        fp.write(raw)
                    path = str((target/speaker/clip).relative_to(ROOT))
                    speakers[speaker].append(dict(path=path,sha256=sha(raw),partition=partition,member=member.name,
                                                  duration_metadata_ms=durations[clip],**audio_stats(outfile)))
        if sum(map(len,speakers.values())) != len(chosen):
            raise ValueError("selected filenames missing from archive")
        summaries={}
        for speaker,rows in speakers.items():
            rows.sort(key=lambda r:r['path'])
            energy=np.sum([r['band_power'] for r in rows],axis=0)
            summaries[speaker]=dict(files=len(rows),seconds=sum(r['seconds'] for r in rows),
                                    sample_rates=sorted({r['sample_rate'] for r in rows}),
                                    median_mid_to_low_db=float(np.median([r['mid_to_low_db'] for r in rows])),
                                    median_high_to_low_db=float(np.median([r['high_to_low_db'] for r in rows])),
                                    overall_mid_to_low_db=float(10*np.log10(energy[1]/energy[0])),
                                    overall_high_to_low_db=float(10*np.log10(energy[2]/energy[0])))
        result=dict(dataset="Mozilla Common Voice 17.0, Korean",license="CC0-1.0",
                    publisher="Mozilla Common Voice contributors",mirror=REPO,revision=REVISION,
                    protocol_sha256=sha(protocol.read_bytes()), script_sha256=sha(Path(__file__).read_bytes()),
                    upstream_sha256=hashes, band_edges_hz=BANDS,speakers=speakers,summary=summaries)
        (dest/"sources.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        dest.rename(target)
        print(json.dumps(summaries,indent=1))


if __name__=="__main__":
    main()
