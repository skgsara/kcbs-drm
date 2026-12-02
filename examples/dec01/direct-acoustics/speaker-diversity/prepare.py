"""Prepare the two registered Seoul training cohorts from recording 2 of each interviewee."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "work/dec02-spectrum/speaker-diversity/donors"
CORPUS = ROOT / "work/dec01-iq/seoul-speech"
ARCHIVE = CORPUS / "sound-flac.zip"
ZIP_SHA = "2ef8f19ee60c0710d97c36c0ee616c265097f670c495d36afccc26b6412eb4d4"
FAMILIAR = ("s01", "s06", "s12", "s16", "s21", "s26", "s31", "s37")
FRESH = ("s03", "s08", "s13", "s18", "s23", "s28", "s33", "s38")
ROSTER = (*FAMILIAR, *FRESH)
OLD_PATH = HERE.parent / "speech-donor-duration/prepare.py"
SPEC = importlib.util.spec_from_file_location("duration_registered_features", OLD_PATH)
old = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(old)
SAMPLES = 240 * 22050


def preflight():
    old.check(ARCHIVE, ZIP_SHA)
    old.check(OLD_PATH, "2cec1a6c40d8d7edb53e95e238a3872cd34c213fd7d3f60acf97a1d5770ce01e")
    for path, pin in old.FILE_PINS.items():
        old.check(path, pin)
    sources = {}
    with ZipFile(ARCHIVE) as z:
        for speaker in ROSTER:
            members = [name for name in z.namelist() if re.fullmatch(speaker + r"[mf]\d{2}[mf]2\.flac", name)]
            if len(members) != 1:
                raise ValueError(f"Expected one recording-2 member for {speaker}")
            name = members[0]
            with z.open(name) as member:
                header = member.read(42)
            if header[:4] != b"fLaC" or header[4]&127 != 0 or int.from_bytes(header[5:8], "big") != 34:
                raise ValueError("Expected a FLAC STREAMINFO block")
            bits = int.from_bytes(header[18:26], "big")
            frames, rate, channels, depth = bits & (2**36-1), bits >> 44, 1+((bits>>41)&7), 1+((bits>>36)&31)
            if (rate, channels, depth) != (22050, 1, 16) or frames < 2*SAMPLES:
                raise ValueError(f"{name} lacks 480 seconds of the required source format")
            match = re.fullmatch(r"s\d{2}([mf])(\d{2})[mf]2\.flac", name)
            sources[speaker] = dict(member=name, frames=frames, seconds=frames/rate, rate=rate,
                                    interviewee_sex=match[1], interviewee_age=int(match[2]),
                                    flac_crc32=f"{z.getinfo(name).CRC:08x}")
    for familiar, fresh in zip(FAMILIAR, FRESH, strict=True):
        a,b = sources[familiar],sources[fresh]
        if (a["interviewee_sex"], a["interviewee_age"]//10) != (b["interviewee_sex"], b["interviewee_age"]//10):
            raise ValueError("Unmatched age/sex stratum")
    return sources


def first_crop(audio):
    audio.seek(0)
    calibration = resample_poly(audio.read(SAMPLES, dtype="float64"), 640, 441)
    rms, peak, gain = old.level_and_input(calibration)
    pcm, clipped = old.quantize(calibration, gain)
    if len(pcm) != 240*32000 or clipped:
        raise ValueError("Invalid calibration PCM")
    return rms, peak, gain, old.sha256(pcm.tobytes()).hexdigest()


def prepare(task):
    root, speaker, source, familiar_pin, protocol_sha = task
    dest = root / speaker
    if dest.exists():
        row = json.loads((dest/"manifest.json").read_bytes())
        if (row["speaker"] != speaker or row["recording"] != Path(source["member"]).stem
                or row["protocol_sha256"] != protocol_sha or row["prepare_sha256"] != old.digest(Path(__file__))):
            raise ValueError("Incompatible existing donor")
        for name,pin in row["files"].items():
            old.check(dest/name, pin)
        return row
    with TemporaryDirectory(dir=root,prefix=f".{speaker}-") as tmp:
        stage = Path(tmp)/"prepared"
        stage.mkdir()
        flac = stage/source["member"]
        with ZipFile(ARCHIVE) as z:
            flac.write_bytes(z.read(source["member"]))  # zipfile checks the member CRC
        validation = None
        if familiar_pin is not None:
            # Recording 1 validates the old preprocessing independently. Its gain is never used for recording 2.
            control = CORPUS/"source"/(familiar_pin["recording"]+".flac")
            old.check(control, familiar_pin["source_sha256"])
            with sf.SoundFile(control) as original:
                validation = first_crop(original)[3]
            if validation != familiar_pin["input_sha256"]:
                raise ValueError(f"Original calibration check failed for {speaker}")
        with sf.SoundFile(flac) as input_file:
            if (len(input_file), input_file.samplerate, input_file.channels, input_file.subtype) != (source["frames"],22050,1,"PCM_16"):
                raise ValueError("Archive member differs from preflight")
            rms, peak, gain, first_hash = first_crop(input_file)
            input_file.seek(SAMPLES)
            segment = resample_poly(input_file.read(SAMPLES,dtype="float64"),640,441)
            pcm, clipped = old.quantize(segment,gain)
        if pcm.shape != (240*32000,):
            raise ValueError("Incomplete encoder input")
        raw, encoded, stock, feature = (stage/n for n in ("input.pcm","speech.192","stock.pcm","features.npz"))
        pcm.tofile(raw)
        subprocess.run([old.BINARY/"EVS_cod","-q","-max_band","SWB","13200","32",raw,encoded],capture_output=True,check=True)
        subprocess.run([old.BINARY/"EVS_dec","-q","32",encoded,stock],capture_output=True,check=True)
        props = old.features(encoded,stock,feature)
        # The prior feature extractor's coords are recording-relative [12000,24000). Store
        # unambiguous local and recording indices for independently reset streams as well.
        with np.load(feature,allow_pickle=False) as arrays:
            expected_coords = np.arange(12000,24000,dtype="<i8")
            np.testing.assert_array_equal(arrays["coords"],expected_coords)
        with ZipFile(feature,"a",compression=ZIP_DEFLATED) as z:
            for k,v in (("local_coords",np.arange(12000,dtype="<i8")),("recording_coords",expected_coords)):
                with z.open(k+".npy","w") as out:
                    np.lib.format.write_array(out,v,allow_pickle=False)
        files = {p.name:old.digest(p) for p in (flac,raw,encoded,stock,feature)}
        row = dict(speaker=speaker,cohort="familiar" if familiar_pin is not None else "fresh",
                   recording=flac.stem,recording_number=2,source_sha256=files[flac.name],
                   source_metadata=source,frames=12000,source_seconds=[240,480],gain_source_seconds=[0,240],
                   local_frame_indices=[0,12000],recording_frame_indices=[12000,24000],
                   sample_rate=32000,first_crop_rms=rms,first_crop_peak=peak,frozen_gain=gain,
                   first_crop_pcm_sha256=first_hash,recording1_validation_only_input_sha256=validation,
                   input_clipped_samples=clipped,protocol_sha256=protocol_sha,prepare_sha256=old.digest(Path(__file__)),
                   files=files, **props)
        old.dump(stage/"manifest.json",row)
        stage.rename(dest)
    print(f"{speaker}, recording 2, 12000 words, {clipped} clipped source samples", flush=True)
    return row


def run(output, workers, summary):
    sources = preflight()
    previous = {r["speaker"]:r for r in json.loads(old.PINNED.read_bytes())["speakers"] if r["speaker"] in FAMILIAR}
    if set(previous)!=set(FAMILIAR):
        raise ValueError("Missing familiar calibration control")
    protocol = old.digest(HERE/"protocol.md")
    output.mkdir(parents=True,exist_ok=True)
    tasks=[(output,n,sources[n],previous.get(n),protocol) for n in ROSTER]
    with threadpool_limits(limits=1), ProcessPoolExecutor(max_workers=workers) as pool:
        donors=list(pool.map(prepare,tasks))
    receipt=dict(corpus="OpenSLR 113 Seoul Corpus, CC BY-NC 2.0",url="https://www.openslr.org/113/",
                 familiar=list(FAMILIAR),fresh=list(FRESH),rejected_recording1_interval_seconds=[480,720],
                 recording=2,source_seconds=[240,480],gain_source_seconds=[0,240],frames_per_source=12000,
                 raw_member_samples_half_open=[SAMPLES,2*SAMPLES],zip_sha256=ZIP_SHA,
                 encoder_sha256=old.ENCODER_SHA,decoder_sha256=old.DECODER_SHA,encoder_options=["-q","-max_band","SWB","13200","32"],
                 decoder_options=["-q","32"],protocol_sha256=protocol,prepare_sha256=old.digest(Path(__file__)),
                 shared_feature_generator_sha256=old.digest(OLD_PATH),donors=donors,
                 total_frames=sum(row["frames"] for row in donors), source_manifests={n:old.digest(output/n/"manifest.json") for n in ROSTER})
    old.dump(output/"manifest.json",receipt)
    old.dump(summary,receipt)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=OUT)
    p.add_argument("--receipt",type=Path,default=HERE/"training-sources.json")
    p.add_argument("--workers",type=int,choices=(1,2,3),default=3)
    a=p.parse_args();run(a.output.resolve(),a.workers,a.receipt.resolve())
