"""Describe gain, frequency-band and reception-boundary effects on matched signed audio."""
import numpy as np


def signed_summary(x, y):
    a = x.astype(float).ravel()
    b = y.astype(float).ravel()
    return dict(words=len(x), signed_correlation=float(np.corrcoef(a, b)[0, 1]),
                relative_rms_error=float(np.linalg.norm(a - b) / np.linalg.norm(a)),
                edogawa_over_member_rms=float(np.linalg.norm(b) / np.linalg.norm(a)))


def run_edges(coords, wanted):
    starts = np.r_[0, np.flatnonzero(np.diff(coords) != 1) + 1]
    ends = np.r_[starts[1:] - 1, len(coords) - 1]
    position = np.searchsorted(coords[starts], wanted, side="right") - 1
    return coords[starts[position]], coords[ends[position]]


def diagnose(role, left, right, wanted, x, y):
    l0, l1 = run_edges(left["coords"], wanted)
    r0, r1 = run_edges(right["coords"], wanted)
    distance = np.minimum(wanted - np.maximum(l0, r0), np.minimum(l1, r1) - wanted)
    result = dict(gap_distance={}, same_run_start={}, frequency_bands={})
    for lower, upper in ((50, 100), (100, 250), (250, 500), (500, np.inf)):
        use = (distance >= lower) & (distance < upper)
        if use.any():
            result["gap_distance"][f"{lower // 50}s"] = signed_summary(x[use], y[use])
    for label, use in (("same", l0 == r0), ("different", l0 != r0)):
        result["same_run_start"][label] = signed_summary(x[use], y[use]) if use.any() else dict(words=0)
    window = np.hanning(640)
    ax, ay = (np.fft.rfft(v * window) for v in (x, y))
    frequencies = np.fft.rfftfreq(640, 1 / 32000)
    for lo, hi in ((50, 450), (450, 4000), (4000, 12000)):
        use = (frequencies >= lo) & (frequencies < hi)
        a, b = ax[:, use].ravel(), ay[:, use].ravel()
        norm = np.linalg.norm(a) * np.linalg.norm(b)
        result["frequency_bands"][f"{lo}-{hi}_Hz"] = dict(
            complex_spectral_agreement=float(np.vdot(a, b).real / norm),
            magnitude_agreement=float(np.dot(abs(a), abs(b)) / norm))
    if role == "speech":
        member_gain, edogawa_gain = (c["doc"][role]["files"][0]["gain"] for c in (left, right))
        result["level_control"] = dict(member_gain=member_gain, edogawa_gain=edogawa_gain,
            after_scaling_to_member_gain=signed_summary(x, y.astype(float) * (member_gain / edogawa_gain)))
    return result


def rerender_music(cases, coords, x, y):
    from listen_kcbs_iq import MUSIC, playback_module
    model = playback_module("peer_music_context", MUSIC / "half-hop/half_hop_runtime.py")
    params = model.load_models()
    pcm = []
    for case in cases:
        tick, slot = divmod(coords, 20)
        row = np.searchsorted(case["ticks"], tick)
        np.testing.assert_array_equal(case["ticks"][row], tick)
        words = case["octets"][row, slot]
        pcm.append(np.concatenate(list(model.synthesize(words, coords, params))))
    np.testing.assert_array_equal(*pcm)
    return dict(isolated_samples=pcm[0].size, sample_identical=int((pcm[0] == pcm[1]).sum()),
                member_isolated_vs_whole=signed_summary(pcm[0], x), edogawa_isolated_vs_whole=signed_summary(pcm[1], y))
