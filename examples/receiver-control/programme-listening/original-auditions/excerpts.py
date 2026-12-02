"""Export verbatim excerpts from the user's two complete, single-IQ listening deliveries."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path

import numpy as np
import soundfile as sf

PINS = {"3205": ("39d8c862b82af3797531f4df53c374c220f89e6d95e8c1746000c445633959f0", "music"),
        "6140": ("b89fe1a2e518064c59fbd8fa4c97a8f297337ab8ac49044879d7d6d3c7c6718b", "speech")}


def digest(p):
    with p.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def checked(p, pin):
    if digest(p) != pin:
        raise ValueError(f"Changed original or listening evidence at {p}")
    return p


def export(input_root, name, dest):
    source, role = PINS[name]
    folder = input_root / name
    manifest = json.loads((folder / "report.json").read_bytes())
    if manifest["iq_sha256"] != source:
        raise ValueError("Unexpected original IQ identity")
    radio_path = checked(folder / manifest["receiver_report"], manifest["receiver_report_sha256"])
    radio = json.loads(radio_path.read_bytes())
    iq = checked(Path(radio["source"]), source)
    selected = radio["diversity"]["direct_slots"]["file"]
    projection = checked(radio_path.parent / selected, manifest[role]["projection_sha256"])
    with np.load(projection, allow_pickle=False) as data:
        r, s = np.nonzero(data["direct_octet_mask"].sum(axis=2) == 22)
        coords = 20 * data["ticks"][r] + s
        modes = data["direct_octets"][r, s, 0]
    # 0xf8..0xff includes the HQ and TCX transform families. The earlier mode
    # indices below 29 are the speech/audio families in the 13.2 kb/s signalling table.
    choose = modes >= 0xf8 if role == "music" else (modes >> 3) < 29
    candidates = coords[choose]
    runs = np.split(candidates, np.flatnonzero(np.diff(candidates) != 1) + 1)
    longest = max(runs, key=len)
    if not len(longest):
        raise ValueError("No eligible signal in this IQ")
    count = min(600, len(longest))
    first = int(longest[(len(longest) - count) // 2])
    for item in manifest[role]["files"]:
        origin = 20 * item["first_native_tick"] + item["first_slot"]
        length = item["samples"] // 640 if "samples" in item else item["timeline_slots"]
        if origin <= first and first + count <= origin + length:
            break
    else:
        raise ValueError("Native excerpt falls outside delivered audio")
    file = checked(folder / item["file"], item["sha256"])
    with sf.SoundFile(file) as stream:
        if stream.samplerate != 32000 or stream.subtype != "PCM_16" or stream.channels != 1:
            raise ValueError("Expected signed mono 32 kHz PCM")
        stream.seek((first - origin) * 640)
        samples = stream.read(count * 640, dtype="int16")
    out = dest / f"{name}-{role}.flac"
    sf.write(out, samples, 32000, subtype="PCM_16")
    reopened, rate = sf.read(out, dtype="int16")
    if rate != 32000 or len(samples) != count * 640 or not np.any(samples):
        raise ValueError("Excerpt has an unexpected duration or no programme estimate")
    np.testing.assert_array_equal(samples, reopened)
    group, phase_and_slot = divmod(first, 60)
    return dict(source_iq_sha256=source, source_iq_name=iq.name, role=role,
                whole_wav_sha256=item["sha256"], projection_sha256=digest(projection), qualifying_run_words=len(longest),
                first_native_word=first, first_group=group, phase=phase_and_slot//20, slot=phase_and_slot%20,
                seconds_into_listening_file=(first - origin) / 50, supported_words=count,
                seconds=count / 50, samples=len(samples), nonzero_samples=int(np.count_nonzero(samples)),
                pcm_sha256=sha256(samples.astype("<i2").tobytes()).hexdigest(), flac=out.name, flac_sha256=digest(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("deliveries", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    args.dest.mkdir(exist_ok=True, parents=True)
    result = {k: export(args.deliveries, k, args.dest) for k in PINS}
    (args.dest / "excerpts.json").write_text(json.dumps(result, indent=2) + "\n")
