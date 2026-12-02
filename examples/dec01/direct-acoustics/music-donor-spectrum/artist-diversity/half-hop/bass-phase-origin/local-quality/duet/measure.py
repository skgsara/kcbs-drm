"""Check the fixed 40 s duet query against stock EVS and the same chronological 25% erasures."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
PHASE = HERE.parents[1]
HALF_HOP = PHASE.parent
REGISTRATION = "b9656738b1732e871bb6910928a39d0874971135b061faf4ba8f3a5166eb52c5"


def load_module(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


catalogue = load_module("registered_duet_catalogue", PHASE / "catalogue/verify.py")
ref = load_module("fixed_duet_performance", HALF_HOP / "evaluate.py")
stock = load_module("registered_duet_erasure", HALF_HOP.parent / "performance-erasure/measure.py")


def distances(samples, reference_levels):
    return np.sqrt(np.mean((ref.levels(samples) - reference_levels)**2, axis=1))


def load_query():
    seal = ref.read(PHASE / "catalogue/queries.json")
    query = seal["panels"]["nov19-duet"]
    prior = ref.read(HALF_HOP / "fingerprint-queries.json")["inputs"]["duet"]
    projection = ref.FIELD / "nov19-received-period/170940/diversity/transport/direct-slots.npz"
    ref.checked(projection, prior["projection"])
    audio, present, origin = catalogue.signed(projection, 3000, catalogue.runtime.load_models())
    audio, present = audio[1000:], present[1000:]
    assert ref.raw(audio) == query["pcm_sha256"] and origin+1000 == query["native_first"]
    assert len(audio) == query["words"] == 2000 and (~present).sum() == query["gaps"] == 101
    assert not audio[~present].any()
    archive = catalogue.SCRATCH / "catalogue/queries.npz"
    ref.checked(archive, seal["arrays"])
    with np.load(archive, allow_pickle=False) as data:
        np.testing.assert_array_equal(~present, data["gap-nov19-duet"])
    return audio, present, dict(**query, native_projection=prior["projection"],
                                gap_mask_sha256=ref.raw(~present))


def score_panel(mask, estimated, displaced, erased):
    if not mask.any():
        return {}
    draws = erased[:, mask].mean(axis=1).astype(float)
    score = float(estimated[mask].mean())
    threshold = float(draws.mean())
    wrong = float(displaced[mask].mean())
    return dict(iq_db=score, shifted_db=wrong, stock_25_db=threshold, draw_db=draws.tolist(),
                gap_to_target_db=score-threshold, meets_target=score<=threshold, beats_shift=score<wrong)


def main():
    ref.checked(HERE / "protocol.md", REGISTRATION)
    audio, received, sealed = load_query()
    calibration = ref.read(stock.HERE / "duet.json")
    master, _, check_start, _, inputs = stock.originals("duet")
    assert all(inputs[k] == calibration[k] for k in ("common_gain", "reference_sha256", "master_peak_lsb"))
    with TemporaryDirectory() as working:
        directory = Path(working)
        frames = stock.bits_from(master, directory)
        ref.checked(directory / "stock.192", calibration["stock_g192_sha256"])
    assert len(frames) == calibration["stock_history_words"] == 2549
    assert ref.checked(stock.TOOLS/"EVS_cod") == calibration["encoder_sha256"]
    assert ref.checked(stock.TOOLS/"EVS_dec") == calibration["decoder_sha256"]
    intact = stock.decode(b"".join(frames), len(frames))
    assert ref.raw(intact) == calibration["stock_decoded_sha256"]
    assert check_start == calibration["first_reference_sample"] == 1406720
    sample_start = check_start - 40*32000
    test = slice(sample_start, check_start)
    check = slice(check_start, check_start + 6*32000)
    six = ref.read(PHASE / "production.json")["cases"]["duet"]
    artifact = catalogue.SCRATCH / "duet.npz"
    ref.checked(artifact, six["research_checksum"])
    with np.load(artifact, allow_pickle=False) as native:
        check_audio = native["quadrature"]
        check_received = native["received"]
    assert ref.raw(check_audio) == six["signed_pcm_sha256"] and check_received.sum() == six["received"] == 300
    check_active = ref.active(intact[check]) & check_received
    adjacent = ref.levels(intact[check])
    check_score = float(distances(check_audio, adjacent)[check_active].mean())
    expected = ref.read(PHASE / "results.json")["panels"]["duet_stock_received"]["quadrature"]
    assert abs(check_score - expected) < 1e-5
    expected_draws = calibration["by_offset"]["0"]["curve"]["25"]["draws"]
    truth = ref.levels(intact[test])
    comparison_errors, check_draws = [], []
    for draw, expected_draw in enumerate(expected_draws):
        erase = np.random.default_rng([2026120301, 2, draw]).random(len(frames)) < .25
        erase[:10] = False
        impaired = stock.decode(b"".join(stock.LOST if lost else frame for lost, frame in zip(erase, frames, strict=True)), len(frames))
        check_result = float(distances(impaired[check], adjacent)[check_active].mean())
        assert abs(check_result - expected_draw) < 1e-5
        check_draws.append(check_result)
        comparison_errors.append(distances(impaired[test], truth))
    assert len(check_draws) == 8
    errors = np.asarray(comparison_errors)
    activity = ref.active(intact[test])
    estimated = distances(audio, truth)
    displaced = distances(audio, ref.levels(intact[sample_start+5*32000:check_start+5*32000]))
    selected = activity & received
    panels = {}
    for name, mask in (("all_active", activity), ("active_received", selected)):
        panels[name] = dict(words=int(mask.sum()), **score_panel(mask, estimated, displaced, errors))
    windows = []
    for first in range(0, len(audio), 100):
        ix = slice(first, first+100)
        count = int(selected[ix].sum())
        windows.append(dict(start_s=first/50, end_s=(first+100)/50, received=int(received[ix].sum()),
                            active=int(activity[ix].sum()), active_received=count, qualified=count>=75,
                            **score_panel(selected[ix], estimated[ix], displaced[ix], errors[:,ix])))
    audition = HERE / "longing-iq-40s.flac"
    sf.write(audition, audio.ravel(), 32000, subtype="PCM_16")
    recovered, rate = sf.read(audition, dtype="int16")
    assert rate == 32000 and ref.raw(recovered) == sealed["pcm_sha256"]
    result = dict(protocol=REGISTRATION, scorer=ref.checked(Path(__file__)), signed_query=sealed,
                  listening_file=dict(file=audition.name, sha256=ref.checked(audition)),
                  stock=dict(master_sha256=inputs["reference_sha256"], gain=inputs["common_gain"],
                             g192_sha256=calibration["stock_g192_sha256"], pcm_sha256=ref.raw(intact),
                             history_words=len(frames), first_sample=sample_start, fs=32000),
                  six_second_reproduction=dict(first_sample=check_start, signed_pcm=six["signed_pcm_sha256"],
                                               distance_db=check_score, draw_db=check_draws),
                  panels=panels, windows=windows)
    ref.save(HERE / "results.json", result)


if __name__ == "__main__":
    main()
