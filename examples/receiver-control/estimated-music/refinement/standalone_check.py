"""Repeat both native 3205 kHz November 27 music profiles in isolated temporary runtimes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import standalone as original

FULL_PCM = "58d13195280cd4534bdcf4827396decd1ec1d34ec1d30969e10873f89c2559a7"
EXCERPTS = (
    (2631293400, 600, "ad7bd12ce4f69c1e320fbc27e42b22bcb1b231155c58f518f14dc6bbd77267e3"),
    (2631294190, 50, "daa1435248b8b90786eb7580368e41ad7675d30baf6bf9dad669714c872cf90d"),
    (2631294490, 46, "42170248faff92d8d2d4256fb455afb44090e1a78e08a0ca0b445b55f2b9cb80"),
)


def run(iq, dream, refined):
    manifest = (HERE if refined else HERE.parent) / "runtime-files.json"
    option = "--refine-music" if refined else "--estimate-music"
    with TemporaryDirectory(prefix="kcbs-music-release-", dir="/tmp") as tmp:
        stage = Path(tmp)
        env, receipt = original.stage_runtime(stage, iq, dream, manifest=manifest)
        subprocess.run([sys.executable, "-B", "scripts/receive_drm_iq.py", "input.wav", "rx", option],
                       cwd=stage, env=env, check=True, stdout=subprocess.DEVNULL)
        if not refined:
            return {**receipt, **original.verify(stage / "rx")}
        root = stage / "rx"
        report = json.loads((root / "report.json").read_bytes())
        music = json.loads((root / report["estimated_music"]["report_file"]).read_bytes())
        item, = music["files"]
        projection = original.digest(root / report["direct_slots"]["file"])
        if (set(s["service_id"] for s in report["services"]) != {"A00002"} or
                report["consumed_sample_pairs"] != 360000 or report["audio"]["supplied_words"] != 0 or
                projection != original.PROJECTION_SHA or projection != music["projection_sha256"] or
                item["received_ranges"] != [[0, 1320]] or item["silence_samples"] != 0 or
                item["timeline_slots"] != 1320 or music["refinement_sha256"] != report["estimated_music"]["refinement_sha256"]):
            raise ValueError("Unexpected isolated receiver output")
        path, = report["estimated_music"]["files"]
        first = item["first_native_tick"] * 20 + item["first_slot"]
        with wave.open(str(root / path)) as stream:
            if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth(), stream.getnframes()) != (
                    32000, 1, 2, 1320*640):
                raise ValueError("Music delivery format changed")
            raw = stream.readframes(stream.getnframes())
        if sha256(raw).hexdigest() != FULL_PCM or original.digest(root / path) != item["sha256"]:
            raise ValueError("Full refined PCM or WAV differs")
        clips = []
        for start, count, expected in EXCERPTS:
            ix = (start - first) * 640 * 2
            if sha256(raw[ix:ix+count*640*2]).hexdigest() != expected:
                raise ValueError("Registered native excerpt differs")
            clips.append(dict(first_native_word=start, words=count, signed_pcm_sha256=expected))
        return dict(**receipt, model_sha256=music["model_sha256"], refinement_sha256=music["refinement_sha256"],
                    transition_tbe_sha256=original.digest(root / report["direct_transition_tbe"]["file"]),
                    observed_transition_tbe_words=report["direct_transition_tbe"]["observed_transition_words"],
                    iq_sha256=original.IQ_SHA, projection_sha256=projection, estimated_slots=1320,
                    first_native_word=first, full_pcm_s16le_sha256=FULL_PCM, full_wav_sha256=item["sha256"],
                    checked_excerpts=clips, verified_audio_words=report["audio"]["supplied_words"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq", type=Path)
    p.add_argument("dream", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    receipt = {key: run(args.iq, args.dream, refined) for key, refined in (("baseline", False), ("refined", True))}
    with args.out.open("x") as out:
        out.write(json.dumps(receipt, indent=2) + "\n")
