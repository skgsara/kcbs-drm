"""Check the latest speech and music deliveries and export the same original-IQ listening coordinates."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from excerpts import PINS, checked, digest, export

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify import check_wav


def run(deliveries, out):
    old = json.loads((HERE/"excerpts.json").read_bytes())
    result = {}
    out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as aliases:
        source = Path(aliases)
        for name, (iq, role) in PINS.items():
            folder = deliveries / ("current-" + name)
            (source/name).symlink_to(folder.resolve(), target_is_directory=True)
            report = json.loads((folder/"report.json").read_bytes())
            expected_pairs, expected_words = (2398720, 8368) if name == "3205" else (6979584, 9512)
            if (report["iq_sha256"], report["verified_audio_words"], report["consumed_sample_pairs"]) != (iq,0,expected_pairs):
                raise ValueError("Original IQ, timeline or verified audio changed")
            radio = json.loads(checked(folder/report["receiver_report"],report["receiver_report_sha256"]).read_bytes())
            if radio["diversity"]["fade_recovery"]["status"] != "combined":
                raise ValueError("Missing pilot-centered native passes")
            speech, = report["speech"]["files"]
            music, = report["music"]["files"]
            if (report["speech"]["profile"] != "pitch_synchronous_contextual_speech"
                    or report["music"]["profile"] != "119_source_spectrum_with_bass_and_10ms_correction"
                    or speech["received_ranges"] != music["received_ranges"]):
                raise ValueError("Wrong supplied listening profile or clock")
            check = {key:check_wav(folder/item["file"],item) for key,item in (("speech",speech),("music",music))}
            if any(v["received_words"] != expected_words or v["rail_samples"] for v in check.values()):
                raise ValueError("Unmatched word/silence extent or clipping")
            excerpt = export(source,name,out)
            for key in ("first_native_word","supported_words","projection_sha256"):
                if excerpt[key] != old[name][key]:
                    raise ValueError("Excerpt differs from preselected native coordinates")
            result[name] = dict(iq=iq, received_pairs=expected_pairs, received_words=expected_words,
                verified_complete_evs_words=0, harmonic_words=speech["harmonic_words"], speech_gain=speech["gain"],
                report_sha256=digest(folder/"report.json"), ranges=len(speech["received_ranges"]), whole_wavs=check,
                excerpt=excerpt)
    (out/"replays.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("deliveries",type=Path)
    p.add_argument("output",type=Path)
    args = p.parse_args()
    run(args.deliveries,args.output)
