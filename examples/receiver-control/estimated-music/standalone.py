"""Replay the 30 s November 27 3205 kHz IQ capture from a clean runtime directory."""
import argparse
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
IQ_SHA = "c3a47ab1cbe110e3cb428660273dc3204acad4dd489a1a2d0509b5c49fa7190c"
PROJECTION_SHA = "14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06"
PASSAGE_SHA = "cafb88b9e4a7463d250e6e86d8b36e5b9f187356c0379a53b5cd8dfea96ab62b"
FIRST_WORD = 2631293400
PASSAGE_WORDS = 600
SAMPLES_PER_WORD = 640


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def staged_library_paths(binary, env):
    links = subprocess.check_output(["ldd", binary], text=True, env=env)
    if "not found" in links:
        raise ValueError("Dream has unresolved shared libraries")
    return {fields[0]: Path(fields[2]) for line in links.splitlines()
            if len(fields := line.split()) >= 3 and fields[1] == "=>"}


def stage_runtime(stage, iq, dream, *, manifest=HERE / "runtime-files.json"):
    files = json.loads(manifest.read_bytes())
    for name, expected in files.items():
        dest = stage / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / name, dest)
        if digest(dest) != expected:
            raise ValueError(f"Receiver dependency differs: {name}")
    binary = stage / "build/dream-src/dream"
    binary.parent.mkdir(parents=True)
    shutil.copy2(dream, binary)
    shutil.copyfile(iq, stage / "input.wav")
    if digest(stage / "input.wav") != IQ_SHA:
        raise ValueError("Expected the original November 27 3205 kHz IQ recording")
    env = dict(PATH=os.defpath, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", LC_ALL="C")
    # Some Dream builds have an absolute link-time RUNPATH into the original
    # build tree. Copy these libraries and resolve them inside the fresh stage.
    libs = stage / "lib"
    libs.mkdir()
    copied = {}
    for soname, source in staged_library_paths(binary, env).items():
        if source.resolve().is_relative_to(ROOT):
            shutil.copyfile(source, libs / soname)
            copied[soname] = digest(libs / soname)
    env["LD_LIBRARY_PATH"] = str(libs)
    final = staged_library_paths(binary, env)
    if any(path.resolve().is_relative_to(ROOT) for path in final.values()) or any(
            final[name].resolve() != libs / name for name in copied):
        raise ValueError("A Dream shared library still refers to the original checkout")
    return env, dict(receiver_files=len(files), dream_sha256=digest(binary),
                     staged_dream_libraries_sha256=copied,
                     runtime_manifest_sha256=digest(manifest))


def verify(output):
    report = json.loads((output / "report.json").read_bytes())
    services = {service["service_id"] for service in report["services"]}
    if (services != {"A00002"} or report["consumed_sample_pairs"] != 360000 or
            report["sample_rate_hz"] != 12000 or report["audio"]["supplied_words"] != 0):
        raise ValueError("Unexpected native input extent, service identity or verified audio")
    projection = digest(output / report["direct_slots"]["file"])
    music = json.loads((output / report["estimated_music"]["report_file"]).read_bytes())
    if (projection != PROJECTION_SHA or music["projection_sha256"] != projection or
            music["received_slots"] != 1320 or music["silence_samples"] != 0 or
            music["estimated_samples"] != 1320 * SAMPLES_PER_WORD):
        raise ValueError("Music output and native transport timeline differ")
    entry, = music["files"]
    wav, = report["estimated_music"]["files"]
    first_word = entry["first_native_tick"] * 20 + entry["first_slot"]
    if (entry["received_ranges"] != [[0, 1320]] or entry["timeline_slots"] != 1320
            or not first_word <= FIRST_WORD <= first_word + 1320 - PASSAGE_WORDS
            or digest(output / wav) != entry["sha256"]):
        raise ValueError("Unexpected native range or stored waveform")
    with wave.open(str(output / wav)) as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()) != (
                32000, 1, 2, music["estimated_samples"]):
            raise ValueError("Unexpected PCM delivery format or size")
        all_pcm = sha256(audio.readframes(audio.getnframes())).hexdigest()
        audio.setpos((FIRST_WORD - first_word) * SAMPLES_PER_WORD)
        clip = audio.readframes(PASSAGE_WORDS * SAMPLES_PER_WORD)
    if len(clip) != PASSAGE_WORDS * SAMPLES_PER_WORD * 2 or sha256(clip).hexdigest() != PASSAGE_SHA:
        raise ValueError("The registered 12 s PCM slice differs from the published music estimate")
    return dict(iq_sha256=IQ_SHA, service_id="A00002", consumed_iq_pairs=report["consumed_sample_pairs"],
                native_projection_sha256=projection, model_sha256=music["model_sha256"],
                transition_tbe_sha256=digest(output / report["direct_transition_tbe"]["file"]),
                observed_transition_tbe_words=report["direct_transition_tbe"]["observed_transition_words"],
                verified_audio_words=report["audio"]["supplied_words"], estimated_slots=music["received_slots"],
                estimated_samples=music["estimated_samples"], silence_samples=music["silence_samples"],
                first_native_word=first_word, full_wav_sha256=entry["sha256"], full_pcm_s16le_sha256=all_pcm,
                comparison_first_native_word=FIRST_WORD, comparison_slots=PASSAGE_WORDS,
                comparison_pcm_s16le_sha256=PASSAGE_SHA)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path)
    parser.add_argument("dream", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="kcbs-music-", dir="/tmp") as temporary:
        stage = Path(temporary)
        env, receipt = stage_runtime(stage, args.iq, args.dream)
        proc = subprocess.run([sys.executable, "-B", "scripts/receive_drm_iq.py", "input.wav",
                               "output", "--estimate-music"], cwd=stage, env=env,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if proc.returncode:
            raise RuntimeError(proc.stdout[-4000:])
        receipt.update(verify(stage / "output"))
    with args.result.open("x") as dest:
        dest.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
