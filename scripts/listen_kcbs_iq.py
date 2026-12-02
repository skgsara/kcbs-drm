"""Listen to speech and music estimates produced from one complete KCBS IQ recording."""
import argparse
from hashlib import file_digest
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "examples/dec01/direct-acoustics"
SPEECH = STUDIES / "contextual-speech/waveform-objective/headroom"
MUSIC = STUDIES / "music-donor-spectrum/artist-diversity"
GRAPH = ROOT / "models/kcbs-korean-acoustic-layer9.onnx"


def digest(path):
    with path.open("rb") as data:
        return file_digest(data, "sha256").hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def playback_module(name, path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = spec_from_file_location(name, path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


def setup_message():
    return ("Prepare the fixed speech graph with\n"
            "  python examples/dec01/direct-acoustics/contextual-speech/waveform-objective/headroom/prepare_model.py "
            "--output models/kcbs-korean-acoustic-layer9.onnx\n"
            "The optional speech packages are onnx==1.18.0, onnxruntime==1.23.2 and protobuf==5.29.5.\n"
            "Use --graph PATH for an installed copy or --released-speech for the bundled speech estimator.")


def prepare_speech(graph):
    if not graph.is_file():
        raise ValueError(f"Missing protected speech graph at {graph}. {setup_message()}")
    try:
        module = playback_module("kcbs_protected_speech", SPEECH / "replay_iq.py")
    except ModuleNotFoundError as exc:
        raise ValueError(f"Missing Python package {exc.name}. {setup_message()}") from exc
    return module, module.prepare_playback(graph)


def deliver(files, directory, output, prefix, keep=False):
    """Give the user stable listening names and preserve every native timing and hash entry."""
    records = []
    for i, item in enumerate(files, 1):
        source = directory / item["file"]
        dest = output / f"{prefix}-{i:03}.wav"
        if digest(source) != item["sha256"]:
            raise ValueError(f"Changed {prefix} playback at {source}")
        if keep:
            try:
                os.link(source, dest)
            except OSError:
                shutil.copyfile(source, dest)
        else:
            source.rename(dest)
        records.append(dict(item, file=dest.name))
    return records


def listen(args):
    iq = args.iq.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    prepared = None if args.released_speech else prepare_speech(args.graph or GRAPH)
    music = playback_module("kcbs_artist_music", MUSIC / "artist_runtime.py")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".programme-listening-") as scratch:
        stage = Path(scratch) / "delivery"
        stage.mkdir()
        radio_dir = stage / "radio"
        command = [sys.executable, "-B", str(ROOT / "scripts/receive_drm_iq.py"), str(iq), str(radio_dir),
                   "--waveform-speech"]
        for name in ("dream", "decoder", "sample_rate", "offset_hz"):
            value = getattr(args, name)
            if value is not None:
                command.extend(["--" + name.replace("_", "-"), str(value)])
        for flag in ("diversity", "reacquire"):
            if getattr(args, flag):
                command.append("--" + flag)
        with (stage / "reception.log").open("w") as log:
            status = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if status.returncode:
            raise RuntimeError((stage / "reception.log").read_text(errors="replace")[-4000:])
        native = json.loads((radio_dir / "report.json").read_bytes())
        with TemporaryDirectory(dir=stage) as render:
            temp = Path(render)
            if prepared is not None:
                module, state = prepared
                speech = module.playback(radio_dir, temp, state)
                speech["files"] = deliver(speech["files"], temp, stage, "speech")
                speech["profile"] = "protected_contextual_speech"
            else:
                entry = native["estimated_speech"]
                if "report_file" in entry:
                    path = radio_dir / entry["report_file"]
                    speech = json.loads(path.read_bytes())
                    speech["files"] = deliver(speech["files"], path.parent, stage, "speech", keep=True)
                else:
                    speech = dict(entry)
                speech["profile"] = "released_waveform_speech"
            bass_dir = temp / "bass"
            bass = music.render_received(radio_dir, bass_dir, include_bass=True)
            bass["files"] = deliver(bass["files"], bass_dir, stage, "music")
            bass["profile"] = "119_source_spectrum_with_bass"
        if speech["files"] or bass["files"]:
            if speech.get("projection_sha256") != bass.get("projection_sha256"):
                raise ValueError("Speech and music estimates have different native sources")
        clear = native["audio"]
        summary = dict(receiver_status=native["status"], iq_sha256=digest(iq),
                       consumed_sample_pairs=native["consumed_sample_pairs"], sample_rate_hz=native["sample_rate_hz"],
                       services=native["services"], receiver_report="radio/report.json",
                       receiver_report_sha256=digest(radio_dir / "report.json"),
                       verified_audio_words=clear["supplied_words"],
                       verified_audio_files=["radio/audio/" + row["wav"] for row in clear["runs"]],
                       speech=speech, music=bass)
        write_json(stage / "report.json", summary)
        # Claim the name exclusively after successful rendering; concurrent callers cannot replace a delivery.
        output.mkdir()
        try:
            stage.replace(output)
        except OSError:
            output.rmdir()
            raise
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path, help="stereo IQ WAV/FLAC, signed CS8 or little-endian CF32")
    parser.add_argument("output", type=Path, help="new directory for the speech, music and reception report")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--graph", type=Path, help=f"fixed Korean acoustic graph (default: models/{GRAPH.name})")
    group.add_argument("--released-speech", action="store_true", help="use the bundled waveform speech profile; no ONNX model needed")
    parser.add_argument("--dream", type=Path, help="finite-input Dream executable, also configurable with KCBS_DREAM")
    parser.add_argument("--decoder", type=Path, help="stock EVS decoder for supported clear services")
    parser.add_argument("--sample-rate", type=int, help="complex pairs per second for raw CS8/CF32")
    parser.add_argument("--offset-hz", type=float, help="raw IQ channel offset in Hz")
    parser.add_argument("--diversity", action="store_true", help="combine three reception profiles on this IQ")
    parser.add_argument("--reacquire", action="store_true", help="also try additional acquisition starts on this IQ")
    args = parser.parse_args()
    try:
        with threadpool_limits(limits=1):
            result = listen(args)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    print(f"Receiver: {result['receiver_status']}")
    for entry in [*result["speech"]["files"], *result["music"]["files"]]:
        print(args.output / entry["file"])
    for clear in result["verified_audio_files"]:
        print(args.output / clear)
    print(args.output / "report.json")


if __name__ == "__main__":
    main()
