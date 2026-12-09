"""Step 8b, phase render, part 2: audio level rule LR1, LSD 8.1, fade, TPDF dither, WAV format and kit zips
(LISTEN-SESSION-SPEC.md sections 7.3 B3/B4/B5/B11/B12, 8 LR0-LR2/8.1, 9.5, 13.2 UT8/UT9, FC10).

No registered data, no network, no audio files written under tracked paths.
"""
import math
from pathlib import Path
import sys
import zipfile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import contract  # noqa: E402
from m1lib import listen_audio as LA  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

N_SAMPLES = LA.CLIP_SAMPLES
L = LA.FRAME_SAMPLES


def _tone(amp, n=N_SAMPLES, freq=1000.0):
    t = np.arange(n, dtype=np.float64) / LA.SAMPLE_RATE
    return np.rint(amp * np.sin(2.0 * np.pi * freq * t)).astype(np.int16)


# ----------------------------------------------------------------------------------------------------------------
# UT8: rule LR1 (active frames of S only, gains, clamp [0.125, 8.0], peak cap 32000, silent S g = 1)
# ----------------------------------------------------------------------------------------------------------------
def test_UT8_lr1_exact_gains_clamp_peak_cap_and_silent_s():
    s = np.zeros(N_SAMPLES, dtype=np.int16)
    e = np.zeros(N_SAMPLES, dtype=np.int16)
    # Active frames on S only (frames 0..99); silence elsewhere on S, huge signal planted on E in frame 200
    s[:100 * L] = 2000
    e[:100 * L] = 1000
    e[200 * L:250 * L] = 10000          # MUST be ignored because frame 200..249 is silent in S!
    res = LA.apply_lr1(s, e)
    assert res.active_frames == 100
    assert math.isclose(res.gain, 2.0, rel_tol=1e-12)
    assert not res.clamped and not res.peak_capped
    assert res.audio[:100 * L].tolist() == [2000] * (100 * L)
    # The passive frame 200 still gets scaled by g=2.0 -> 20000
    assert int(res.audio[200 * L]) == 20000

    # Lower clamp 0.125 when E is 20x louder than S on S-active frames
    s_lo = np.full(N_SAMPLES, 100, dtype=np.int16)
    e_lo = np.full(N_SAMPLES, 2000, dtype=np.int16)
    r_lo = LA.apply_lr1(s_lo, e_lo)
    assert r_lo.gain == 0.125 and r_lo.clamped and not r_lo.peak_capped
    assert int(r_lo.audio[0]) == 250

    # Upper clamp 8.0 when S is 20x louder than E
    s_hi = np.full(N_SAMPLES, 2000, dtype=np.int16)
    e_hi = np.full(N_SAMPLES, 100, dtype=np.int16)
    r_hi = LA.apply_lr1(s_hi, e_hi)
    assert r_hi.gain == 8.0 and r_hi.clamped and not r_hi.peak_capped
    assert int(r_hi.audio[0]) == 800

    # Peak cap 32000 / max(|E|) overrides requested/clamped gain when max(|g*E|) > 32000
    s_pk = np.full(N_SAMPLES, 4000, dtype=np.int16)
    e_pk = np.full(N_SAMPLES, 1000, dtype=np.int16)
    e_pk[200 * L] = 16000
    r_pk = LA.apply_lr1(s_pk, e_pk)
    assert r_pk.peak_capped is True
    assert math.isclose(r_pk.gain, 32000.0 / 16000.0, rel_tol=1e-12)
    assert int(np.abs(r_pk.audio).max()) == 32000

    # Silent S -> g = 1.0, still respects 32000 peak cap if E exceeds 32000
    s_sil = np.zeros(N_SAMPLES, dtype=np.int16)
    e_sil = np.full(N_SAMPLES, 1234, dtype=np.int16)
    r_sil = LA.apply_lr1(s_sil, e_sil)
    assert r_sil.gain == 1.0 and r_sil.active_frames == 0 and r_sil.l_s_db is None and r_sil.l_e_db is None
    assert not r_sil.peak_capped and np.array_equal(r_sil.audio, e_sil)

    e_sil_pk = np.full(N_SAMPLES, 1000, dtype=np.int16)
    e_sil_pk[500] = 32500
    r_sil_pk = LA.apply_lr1(s_sil, e_sil_pk)
    assert r_sil_pk.active_frames == 0 and r_sil_pk.peak_capped is True
    assert math.isclose(r_sil_pk.gain, 32000.0 / 32500.0, rel_tol=1e-12)
    assert int(np.abs(r_sil_pk.audio).max()) <= 32000

    # Active S, silent E on those active frames -> upper clamp 8.0
    s_ae = np.full(N_SAMPLES, 2000, dtype=np.int16)
    e_zero = np.zeros(N_SAMPLES, dtype=np.int16)
    r_ae = LA.apply_lr1(s_ae, e_zero)
    assert r_ae.gain == 8.0 and r_ae.clamped and r_ae.l_e_db == float('-inf')


# ----------------------------------------------------------------------------------------------------------------
# 8.1 LSD: active reference frames and spectral ratio
# ----------------------------------------------------------------------------------------------------------------
def test_8_1_lsd_exact_properties():
    sig = _tone(8000, freq=1000.0)
    assert LA.lsd(sig, sig) == 0.0
    assert LA.lsd(sig, np.zeros_like(sig)) is None

    # Exact formula check on broadband signal where PX, PR >> 1 in all bins
    rng = np.random.default_rng(12345)
    noise = rng.integers(-8000, 8000, size=N_SAMPLES, dtype=np.int16)
    half_n = np.rint(0.5 * noise.astype(np.float64)).astype(np.int16)
    d = LA.lsd(half_n, noise)
    assert d is not None and 5.9 < d < 6.1

    # Single-tone scaling against independent FFT computation
    half_s = np.rint(0.5 * sig.astype(np.float64)).astype(np.int16)
    w = np.hanning(L).astype(np.float32)
    px = np.abs(np.fft.rfft(half_s[:L].astype(np.float32) * w))
    pr = np.abs(np.fft.rfft(sig[:L].astype(np.float32) * w))
    fq = np.fft.rfftfreq(L, 1.0 / LA.SAMPLE_RATE)
    lo = (fq >= 50.0) & (fq < 8000.0)
    want = float(np.sqrt(((20.0 * np.log10(px + 1.0) - 20.0 * np.log10(pr + 1.0))[lo] ** 2).mean()))
    assert math.isclose(LA.lsd(half_s[:L], sig[:L]), want, rel_tol=1e-6)


# ----------------------------------------------------------------------------------------------------------------
# UT9 / FC10 / B3 / B4 / B5 / B12: fade, TPDF dither, rail redraw, canonical WAV, stored kit zip
# ----------------------------------------------------------------------------------------------------------------
def test_UT9_fade_dither_redraw_wav_and_kit_zip(tmp_path):
    x = _tone(8000, freq=500.0)
    faded = LA.apply_fade(x)
    assert faded.dtype == np.float64
    r0 = math.sin(0.5 * math.pi * 0.5 / 640.0) ** 2
    assert math.isclose(faded[0], x[0] * r0, rel_tol=1e-12)
    assert math.isclose(faded[-1], x[-1] * r0, rel_tol=1e-12)
    assert np.array_equal(faded[640:-640], x[640:-640].astype(np.float64))

    # FC10 properties on two independent copies of the same clip (serials 10 and 11)
    c1 = LA.fade_and_dither(x, 10)
    c2 = LA.fade_and_dither(x, 11)
    assert c1.dither_r == 0 and c2.dither_r == 0
    assert not np.array_equal(c1.audio, c2.audio)
    assert int(np.abs(c1.audio.astype(int) - c2.audio.astype(int)).max()) <= 2
    assert int(np.abs(c1.audio.astype(int) - np.rint(faded).astype(int)).max()) <= 1
    assert LA.rail_count(c1.audio) == 0 and LA.rail_count(c2.audio) == 0

    # Deterministic exact r=9 boundary test (each r in 0..8 fails at its planted index; r=9 succeeds)
    interior = (np.arange(N_SAMPLES) >= 640) & (np.arange(N_SAMPLES) < N_SAMPLES - 640)
    d_draws = [
        (lambda g: g.random(N_SAMPLES) - g.random(N_SAMPLES))(np.random.default_rng([20261205, 31, 7, rr]))
        for rr in range(10)
    ]
    sig_r9 = np.zeros(N_SAMPLES, dtype=np.int16)
    for rr in range(9):
        cand = np.flatnonzero(interior & (d_draws[rr] > 0.5) & (d_draws[9] <= 0.5))
        sig_r9[cand[0]] = 32766
    res_r9 = LA.fade_and_dither(sig_r9, 7)
    assert res_r9.dither_r == 9 and LA.rail_count(res_r9.audio) == 0

    # Exhausting max_r=8 on the same clip must stop with BuildCheckFailed('B5')
    with pytest.raises(LS.BuildCheckFailed) as exc_b5:
        LA.fade_and_dither(sig_r9, 7, max_r=8)
    assert exc_b5.value.check == 'B5'

    # Canonical WAV bytes, header identity, mtime 2026-12-05T12:00:00Z, B3/B5 checks
    w1_path = tmp_path / 's1_01_1.wav'
    w2_path = tmp_path / 's1_01_2.wav'
    LA.write_wav(w1_path, c1.audio)
    LA.write_wav(w2_path, c2.audio)
    b1 = w1_path.read_bytes()
    b2 = w2_path.read_bytes()
    assert len(b1) == len(b2) == 614444
    assert b1[:44] == b2[:44]
    assert int(w1_path.stat().st_mtime) == LA.WAV_MTIME_UTC

    # Bad RIFF size, byteRate, or blockAlign must trigger BuildCheckFailed('B3')
    for off in (4, 28, 32):
        corrupted = bytearray(b1)
        corrupted[off] ^= 0x01
        with pytest.raises(LS.BuildCheckFailed) as exc_hdr:
            LA._assert_canonical_header(bytes(corrupted))
        assert exc_hdr.value.check == 'B3'

    # Kit zip B12: ZIP_STORED, fixed 1980-01-01 timestamps, sorted, distinct CRCs, byte-identical on rebuild
    z_a = tmp_path / 'kit_a.zip'
    z_b = tmp_path / 'kit_b.zip'
    LA.write_kit_zip(z_a, [('s1_01_2.wav', b2), ('s1_01_1.wav', b1)])
    LA.write_kit_zip(z_b, [('s1_01_1.wav', b1), ('s1_01_2.wav', b2)])
    assert contract.sha256_file(z_a) == contract.sha256_file(z_b)
    chk = LA.check_kit_zip(z_a, expected_names=['s1_01_1.wav', 's1_01_2.wav'])
    assert chk['header_equal'] is True
    assert chk['distinct_crcs'] == 2
    assert chk['entries'] == [
        ('s1_01_1.wav', 614444, 614444, zipfile.ZIP_STORED),
        ('s1_01_2.wav', 614444, 614444, zipfile.ZIP_STORED),
    ]

    # Negative B12 / B3 / B5 checks
    with pytest.raises(LS.BuildCheckFailed) as exc_sheet:
        LA.write_kit_zip(tmp_path / 'bad.zip', [('owner_sheet.txt', b1), ('s1_01_1.wav', b1)])
    assert exc_sheet.value.check == 'B12'

    with pytest.raises(LS.BuildCheckFailed) as exc_len:
        LA.wav_bytes(np.zeros(100, dtype=np.int16))
    assert exc_len.value.check == 'B3'

    rail_sig = np.zeros(N_SAMPLES, dtype=np.int16)
    rail_sig[1000] = -32768
    with pytest.raises(LS.BuildCheckFailed) as exc_rail:
        LA.wav_bytes(rail_sig)
    assert exc_rail.value.check == 'B5'
