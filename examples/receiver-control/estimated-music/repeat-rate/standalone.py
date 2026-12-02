"""Verify the normal repeat-rate and combined release in a clean one-IQ stage."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
import standalone as staging

TONE = "bd61aece2ae4f9300d1a3aba356ce51c0443078e337feac691e4a02d4868a028"
TRACK = "072e08c3e00ed10e003b9e636f7e7af80c93723644743d319ff1b70c0352e31c"
REFINED = "b71ea43db2b7b0f165b6873e457bea793475e1d466e2525997b8972194c6ddfc"


def restrict(stage, env):
    guard = stage / "guard"
    guard.mkdir()
    (guard / "sitecustomize.py").write_text("""import os, sys
root = os.environ['BLOCKED_CHECKOUT']
def audit(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes)):
        path = os.path.abspath(os.fsdecode(args[0]))
        if path == root or path.startswith(root + os.sep):
            raise PermissionError('Original checkout excluded from staged playback')
    if event == 'import' and args[0].split('.')[0] == 'sklearn':
        raise PermissionError('No training library during playback')
sys.addaudithook(audit)
""")
    env.update(PYTHONPATH=str(guard), BLOCKED_CHECKOUT=str(ROOT))
    subprocess.run([sys.executable, "-B", "-c", """import os
for action in (lambda: open(os.path.join(os.environ['BLOCKED_CHECKOUT'], 'README.md')), lambda: __import__('sklearn')):
    try: action()
    except PermissionError: continue
    raise RuntimeError('Expected restricted staged playback')
"""], cwd=stage, env=env, check=True)


def run(stage, env, output, flags):
    command = [sys.executable, "-B", "scripts/receive_drm_iq.py", "input.wav", output, "--music-repeat-rate", *flags]
    subprocess.run(command, cwd=stage, env=env, check=True, stdout=subprocess.DEVNULL)
    directory = stage / output
    radio = json.loads((directory / "report.json").read_bytes())
    summary = radio["estimated_repeat_rate"]
    tone = json.loads((directory / summary["report_file"]).read_bytes())
    wav, = summary["files"]
    if (radio["consumed_sample_pairs"] != 360000 or {s["service_id"] for s in radio["services"]} != {"A00002"}
            or "diversity" in radio or radio["audio"]["supplied_words"] != 0
            or staging.digest(directory / radio["direct_slots"]["file"]) != staging.PROJECTION_SHA
            or tone["projection_sha256"] != staging.PROJECTION_SHA or tone["contiguous_runs"] != 1
            or tone["received_words"] != 1320 or tone["tcx_supported_words"] != 369
            or tone["estimated_samples"] != 844800 or summary["silence_samples"] != 0
            or staging.digest(directory / wav) != TONE or staging.digest(directory / summary["track_file"]) != TRACK):
        raise ValueError(f"Unexpected output for {flags}")
    result = dict(options=command[5:], service="A00002", iq_pairs=360000,
                  projection_sha256=staging.PROJECTION_SHA, model_sha256=tone["model_sha256"],
                  received_words=1320, supported_words=369, synthesized_samples=844800,
                  track_sha256=TRACK, tone_wav_sha256=TONE, verified_audio_words=0)
    if flags:
        music = radio["estimated_music"]
        if staging.digest(directory / music["files"][0]) != REFINED:
            raise ValueError("Combined options changed the refined music waveform")
        result.update(refined_wav_sha256=REFINED, refinement_sha256=music["refinement_sha256"])
    elif "estimated_music" in radio:
        raise ValueError("Unexpected broadband music output")
    return result


def main(iq, dream):
    with TemporaryDirectory(prefix="repeat-rate-release-") as location:
        stage = Path(location)
        env, receipt = staging.stage_runtime(stage, iq, dream, manifest=HERE/"runtime-files.json")
        restrict(stage, env)
        signals = [p.relative_to(stage).as_posix() for p in stage.rglob("*")
                   if p.suffix.lower() in {".wav", ".cs8", ".cf32", ".pcm", ".mp3", ".flac", ".192"}]
        if signals != ["input.wav"]:
            raise ValueError("Single IQ input required")
        receipt.update(sole_signal_inputs=signals, iq_sha256=staging.IQ_SHA, source_checkout_reads_blocked=True,
                       sklearn_import_blocked=True, repeat_rate=run(stage, env, "tone", []),
                       combined=run(stage, env, "combined", ["--refine-music"]))
        return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path)
    parser.add_argument("dream", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = main(args.iq, args.dream)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
