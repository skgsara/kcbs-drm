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
            "Use --graph PATH for an installed copy or --bundled-pitch for speech with the bundled models.")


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


def render_bundled_pitch(speech, radio_dir, source_dir, temp):
    from kcbs_harmonic_speech import WORD, apply_received

    # Preserve the radio's signed base waveform and its original receipt.
    rows = deliver(speech["files"], source_dir, temp, "bundled", keep=True)
    for row in rows:
        row["samples"] = row["timeline_slots"] * WORD
    apply_received(radio_dir, temp, rows)
    for row in rows:
        row["bundled_sha256"] = row.pop("contextual_sha256")
        row["bundled_saturated_samples"] = row["saturated_samples"]
        # The harmonic renderer measures the final peak after applying headroom.
        if row["maximum_signed_magnitude"] >= 32767:
            raise ValueError("Bundled pitch synthesis exceeded its signed headroom")
        row["saturated_samples"] = 0
    speech["bundled_saturated_samples"] = speech["saturated_samples"]
    speech["saturated_samples"] = 0
    return rows


def relocate_witnesses(radio_dir, stage, output):
    """Keep native MSC references and literal-text receipt hashes valid after staging."""
    destinations = {}
    for transport in (radio_dir / "transport", radio_dir / "diversity/transport"):
        ledger = transport / "provenance.json"
        if not ledger.is_file():
            continue
        certificate = transport / "assembled-text.json"
        if certificate.is_file():
            previous = digest(ledger)
            data = json.loads(certificate.read_bytes())
            if data["provenance_sha256"] != previous or data["packets_sha256"] != digest(transport / "packets.npz"):
                raise ValueError("Native text certificate differs from its packet evidence")
        witnesses = json.loads(ledger.read_bytes())
        for origins in witnesses.values():
            for origin in origins:
                filename = origin[0]
                if filename not in destinations:
                    wire = Path(filename)
                    if not wire.is_file():
                        raise ValueError(f"Missing native wire evidence: {wire}")
                    destinations[filename] = str(output / wire.relative_to(stage))
                origin[0] = destinations[filename]
        ledger.write_text(json.dumps(witnesses) + "\n")
        if certificate.is_file():
            data["provenance_sha256"] = digest(ledger)
            certificate.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def describe_temporary_inputs(radio_dir, stage, native, iq):
    """Distinguish regenerated channel inputs in the RF log from retained MSC evidence."""
    paths = [radio_dir / "rf/manifest.json", *radio_dir.glob("diversity/*/rf/manifest.json")]
    recovery = native.get("diversity", {}).get("fade_recovery", {})
    source_channel = radio_dir / "channel.json"
    for manifest in paths:
        if not manifest.is_file():
            continue
        record = json.loads(manifest.read_bytes())
        source = Path(record["source"])
        if not source.is_relative_to(stage):
            continue
        if source.is_file():
            raise ValueError(f"Unrecognized retained receiver input in staging: {source}")
        derived = dict(original_iq=str(iq), retained=False, input_filename=source.name)
        if source_channel.is_file():
            derived["channel_metadata"] = str(source_channel.relative_to(radio_dir))
        if source.name == "pilot-centered.wav" and "centered_iq_sha256" in recovery:
            derived.update(transform="DRM pilot carrier centering", sha256=recovery["centered_iq_sha256"],
                           subtracted_carrier_offset_hz=recovery["subtracted_carrier_offset_hz"])
        elif source.name == "line-filtered.wav" and recovery.get("narrow_lines", {}).get("filtered_sha256"):
            narrow = recovery["narrow_lines"]
            derived.update(transform="DRM pilot centering and narrow-line subtraction", sha256=narrow["filtered_sha256"],
                           centered_iq_sha256=recovery["centered_iq_sha256"],
                           subtracted_carrier_offset_hz=recovery["subtracted_carrier_offset_hz"],
                           subtracted_line_frequencies_hz=[line["hz"] for line in narrow["lines"]])
        elif source.name in ("clock-measured.wav", "clock-inverted.wav"):
            clock = native["diversity"]["sample_clock_recovery"]
            sign = source.stem.removeprefix("clock-")
            arm = next(arm for arm in clock["arms"] if arm["sign"] == sign)
            from drm_sample_clock import source_descriptor
            details = source_descriptor(clock, arm)
            if record.get("sample_clock_input") != details:
                raise ValueError("Clock-corrected input manifest differs from the radio receipt")
            derived.update(details)
        elif source.name == "channel.wav" and source_channel.is_file():
            derived["transform"] = "centered IQ channel"
        else:
            raise ValueError(f"Unrecognized temporary receiver input: {source}")
        # Keep the native process's source field intact as a historical log;
        # the durable input descriptor below identifies its retained antecedent.
        record["temporary_source"] = derived
        manifest.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")


def listen(args):
    iq = args.iq.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    bundled_pitch = getattr(args, "bundled_pitch", False)
    prepared = None if args.released_speech or bundled_pitch else prepare_speech(args.graph or GRAPH)
    prior_music = getattr(args, "prior_music", False)
    if prior_music:
        music = playback_module("kcbs_artist_music", MUSIC / "artist_runtime.py")
    else:
        music = playback_module("kcbs_half_hop_music", MUSIC / "half-hop/half_hop_runtime.py")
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
        for flag in ("diversity", "reacquire", "recover_fades", "recover_narrow_lines", "recover_sample_clock"):
            if getattr(args, flag, False):
                command.append("--" + flag.replace("_", "-"))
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
                if getattr(args, "contextual_speech", False):
                    speech["profile"] = "protected_contextual_speech"
                else:
                    from kcbs_harmonic_speech import apply_received
                    apply_received(radio_dir, temp, speech["files"])
                    speech["profile"] = "pitch_synchronous_contextual_speech"
            else:
                entry = native["estimated_speech"]
                if "report_file" in entry:
                    path = radio_dir / entry["report_file"]
                    speech = json.loads(path.read_bytes())
                    if bundled_pitch:
                        speech["files"] = render_bundled_pitch(speech, radio_dir, path.parent, temp)
                    else:
                        speech["files"] = deliver(speech["files"], path.parent, stage, "speech", keep=True)
                else:
                    speech = dict(entry)
                speech["profile"] = "pitch_synchronous_bundled_speech" if bundled_pitch else "released_waveform_speech"
            if prepared is not None or bundled_pitch:
                if getattr(args, "station_speech", False):
                    from kcbs_station_speech import apply_received as apply_station_speech
                    apply_station_speech(radio_dir, temp, speech["files"])
                    speech["profile"] = ("station_adapted_bundled_pitch_speech" if bundled_pitch
                                         else "station_adapted_pitch_synchronous_speech")
                speech["files"] = deliver(speech["files"], temp, stage, "speech")
            bass_dir = temp / "bass"
            if prior_music:
                bass = music.render_received(radio_dir, bass_dir, include_bass=True)
                bass["profile"] = "119_source_spectrum_with_bass"
            elif getattr(args, "stable_music", False):
                bass = music.render_received(radio_dir, bass_dir, stable_phase=True)
                bass["profile"] = "119_source_spectrum_with_locally_anchored_bass_and_10ms_correction"
            else:
                bass = music.render_received(radio_dir, bass_dir)
                bass["profile"] = "119_source_spectrum_with_bass_and_10ms_correction"
            bass["files"] = deliver(bass["files"], bass_dir, stage, "music")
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
        relocate_witnesses(radio_dir, stage, output)
        describe_temporary_inputs(radio_dir, stage, native, iq)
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
    group.add_argument("--bundled-pitch", action="store_true", help="use the bundled speech estimator with pitch from the IQ")
    music_group = parser.add_mutually_exclusive_group()
    music_group.add_argument("--prior-music", action="store_true", help="reproduce the earlier 119-source music estimate with bass")
    music_group.add_argument("--stable-music", action="store_true",
                             help="anchor bass phase locally to reduce variation when reception gaps differ")
    graph_profile = parser.add_mutually_exclusive_group()
    graph_profile.add_argument("--contextual-speech", action="store_true",
                               help="reproduce the earlier contextual speech waveform without harmonic resynthesis")
    graph_profile.add_argument("--station-speech", action="store_true",
                               help="apply a fixed KCBS-trained spectral correction to default or bundled pitch speech")
    parser.add_argument("--dream", type=Path, help="finite-input Dream executable, also configurable with KCBS_DREAM")
    parser.add_argument("--decoder", type=Path, help="stock EVS decoder for supported clear services")
    parser.add_argument("--sample-rate", type=int, help="complex pairs per second for raw CS8/CF32")
    parser.add_argument("--offset-hz", type=float, help="raw IQ channel offset in Hz")
    parser.add_argument("--diversity", action="store_true", help="combine three reception profiles on this IQ")
    parser.add_argument("--recover-fades", action="store_true",
                        help="include reacquisition and extra native passes with DRM pilot frequency correction")
    parser.add_argument("--recover-narrow-lines", action="store_true",
                        help="include fade recovery and extra reception from selective narrow-line subtraction")
    parser.add_argument("--recover-sample-clock", action="store_true",
                        help="include narrow-line recovery and try both signs of a measured clock offset for additional checked native packets")
    parser.add_argument("--reacquire", action="store_true", help="also try additional acquisition starts on this IQ")
    args = parser.parse_args()
    if args.released_speech and args.station_speech:
        parser.error("--station-speech requires default pitch speech or --bundled-pitch")
    if (args.released_speech or args.bundled_pitch) and args.contextual_speech:
        parser.error("select one speech profile")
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
