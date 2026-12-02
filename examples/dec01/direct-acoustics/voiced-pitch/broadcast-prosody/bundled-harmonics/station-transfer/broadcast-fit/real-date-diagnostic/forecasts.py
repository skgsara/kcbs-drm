"""Freeze cross-date waveforms using only the signed digital listener output."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_holdouts import WORK, digest, fit_model, freeze_one, pcm, read, save

PROTOCOL = "166e2df5f9d66689e8fb30eb4574c1d1c7f024f1857bf7f8254e6efe1c1d07a3"
PINS = {
    "7l4iou": ("b2209867b2ec325419fdcc8f9cda718779b667ee8e179d1e9fa7ba1b9e662be9",
               "9d710ae84ae125db4ee6ce029e13948f675564279446bf731304a2a2e16cb5cc", 2641025640, 14700),
    "7l4iou-part02": ("376998bd059d62cc90d2097afc75af9b7056763e2fe44b027544b4b54a29116f",
                      "5280f8057058af01fd68a2d6389e568428a168b5d19b9b312f323e36ac144c0d", 2641040460, 14660),
}


def predict(site, scratch, weights):
    direct_sha, speech_sha, first, slots = PINS[site]
    site_dir = WORK / "public-reference-access/digital-results" / site
    certificate = read(site_dir / "seal.json")
    listen = site_dir / "listen"
    report = read(listen / "report.json", certificate["report_sha256"])
    direct = listen / "radio/diversity/transport/direct-slots.npz"
    row, = report["speech"]["files"]
    assert certificate["native_sha256"] == report["speech"]["projection_sha256"] == digest(direct) == direct_sha
    assert row == certificate["speech"][0]
    wav = listen / row["file"]
    assert digest(wav) == row["sha256"] == speech_sha
    assert first == row["first_native_tick"]*20 + row["first_slot"]
    rate, base = wavfile.read(wav, mmap=True)
    assert rate == 32000 and len(base) == slots*640
    result = freeze_one(site, base, direct, first, weights, pcm(base), scratch)
    result.update(full_signed_speech_wav=speech_sha, strong_projection=direct_sha,
                  receiver_report=certificate["report_sha256"], fulfilled_words=report["speech"]["received_slots"])
    return result


def main():
    assert digest(HERE / "protocol.md") == PROTOCOL
    weights = HERE.parent / "weights.npz"
    assert digest(weights) == "02e1fa70552cf8f62bb05cf422b9e1251701876110621d8142f90d405521191c"
    model = fit_model.restore(weights)
    with TemporaryDirectory() as directory:
        cases = {site: predict(site, Path(directory), model) for site in PINS}
    save(HERE / "forecasts.json", dict(protocol=PROTOCOL, weights=digest(weights),
        model=digest(HERE.parent / "model.py"), producer=digest(Path(__file__)), cases=cases))


if __name__ == "__main__":
    main()
