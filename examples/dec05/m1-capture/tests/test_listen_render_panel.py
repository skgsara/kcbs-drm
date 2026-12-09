"""Step 8b, phase render, part 3: development-truth panel regeneration (UT5), EVS_dec call flags (3.3),
and normative panel clip rendering with B5 rail guards.

Decodes are run through real EVS_dec -q -no_delay_cmp 32 and cached under untracked work/listen-m1-dry/panel-cache/.
No registered data, no tracked audio files.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

REPO = S.REPO
FIX = S.FIX_LISTEN
CACHE = REPO / 'work' / 'listen-m1-dry' / 'panel-cache'


# ----------------------------------------------------------------------------------------------------------------
# UT5: regenerate registered (5.1), pilot (5.2), attempt 2 (5.3), and pilot FLOOR(S_dev) (13.3) byte-for-byte
# ----------------------------------------------------------------------------------------------------------------
def test_UT5_regenerate_panels_byte_equal_to_committed_fixtures():
    sources = LPN.load_panel_sources(REPO, cache_dir=CACHE)

    # 1. Eligible starts per source
    want_elig = json.loads((FIX / 'panel-eligible-starts.json').read_text(encoding='ascii'))
    for src in sources:
        assert src.n_groups == want_elig[src.name]['groups']
        assert src.elig == want_elig[src.name]['eligible_start_groups']

    # 2. Registered panel (5.1, seed tag 42)
    reg_rows, reg_skip = LPN.regenerate_panel(sources, [0, 1, 2, 3], False, 10, 42, cache_dir=CACHE)
    assert LPN.format_panel_csv(reg_rows, LPN.PANEL_CSV_FIELDS) == (FIX / 'panel-registered.csv').read_text(encoding='ascii')
    want_reg_skip = json.loads((FIX / 'panel-registered-skips.json').read_text(encoding='ascii'))
    assert [list(map(str, x)) for x in reg_skip] == want_reg_skip['skipped_for_rail']
    assert [(r['index'], 'pw%02d' % r['index'], r['source'], r['start_group']) for r in reg_rows] == list(LPN.PANEL_REGISTERED)

    # 3. Pilot panel (5.2, seed tag 43)
    pil_rows, pil_skip = LPN.regenerate_panel(sources, [1, 2, 3], True, 12, 43, cache_dir=CACHE)
    assert LPN.format_panel_csv(pil_rows, LPN.PANEL_CSV_FIELDS) == (FIX / 'panel-pilot.csv').read_text(encoding='ascii')
    want_pil_skip = json.loads((FIX / 'panel-pilot-skips.json').read_text(encoding='ascii'))
    assert [list(map(str, x)) for x in pil_skip] == want_pil_skip['skipped_for_rail']
    assert [(r['index'], 'pp%02d' % r['index'], r['source'], r['start_group']) for r in pil_rows] == list(LPN.PANEL_PILOT)

    # 4. Follow-up / attempt 2 panel (5.3, seed tag 45)
    a2_rows, a2_skip, a2_fb_skip = LPN.regenerate_attempt2(sources, reg_rows, pil_rows, cache_dir=CACHE)
    assert LPN.format_panel_csv(a2_rows, LPN.ATTEMPT2_CSV_FIELDS) == (FIX / 'panel-attempt2.csv').read_text(encoding='ascii')
    want_a2_skip = json.loads((FIX / 'panel-attempt2-skips.json').read_text(encoding='ascii'))
    assert [list(map(str, x)) for x in a2_skip] == want_a2_skip['skipped_for_rail']
    assert [list(map(str, x)) for x in a2_fb_skip] == want_a2_skip['fallback_skipped_for_rail']
    assert sum(1 for r in a2_rows if r['origin'] == 'fresh') == LPN.ATTEMPT2_PANEL_FRESH == 9
    assert [
        (r['index'], 'pa%02d' % r['index'], r['source'], r['start_group'], r['origin'] != 'fresh')
        for r in a2_rows
    ] == list(LPN.PANEL_ATTEMPT2)

    # 5. Pilot FLOOR(S_dev) metrics (13.3, seed tag 44, Q = 0.8 and 0.5)
    fsd_rows = LPN.regenerate_pilot_floor_sdev(sources, pil_rows, cache_dir=CACHE)
    assert LPN.format_panel_csv(fsd_rows, LPN.PILOT_FLOORSDEV_CSV_FIELDS) == (
        FIX / 'panel-pilot-floor-sdev.csv'
    ).read_text(encoding='ascii')


def test_5_render_panel_clips_and_b5_rail_guard(tmp_path):
    clips_reg = LPN.render_panel_clips(REPO, 'registered', cache_dir=CACHE)
    assert len(clips_reg) == 10
    assert [c['id'] for c in clips_reg] == ['pw%02d' % i for i in range(10)]
    for c in clips_reg:
        for arm in ('ref', 'sdev', 'floor_r'):
            assert c[arm].shape == (K.SAMPLES_PER_EXCERPT,) and c[arm].dtype == np.int16

    clips_pil = LPN.render_panel_clips(REPO, 'pilot', cache_dir=CACHE)
    assert len(clips_pil) == 12
    assert 'floor_sdev' in clips_pil[0]

    clips_a2 = LPN.render_panel_clips(REPO, 'attempt2', cache_dir=CACHE)
    assert len(clips_a2) == 10 and sum(1 for c in clips_a2 if not c['heard_before']) == 9 and clips_a2[9]['heard_before'] is True

    # Negative B5 check using stub decoder emitting 32767
    def rail_dec(frames, keep):
        arr = np.zeros(len(frames) * 640, dtype=np.int16)
        arr[6 * K.SAMPLES_PER_GROUP] = 32767
        return arr

    with pytest.raises(LS.BuildCheckFailed) as exc:
        LPN.render_panel_clips(REPO, 'registered', decoder_fn=rail_dec)
    assert exc.value.check == 'B5'


def test_3_3_decode_evs_uses_no_delay_cmp_flag_and_checks_length(tmp_path, monkeypatch):
    seen_cmds = []

    class FakeProc:
        returncode = 0
        stderr = b''

    def fake_run(cmd, **kw):
        seen_cmds.append(list(cmd))
        out_raw = Path(cmd[-1])
        # cmd: [dec, -q, -no_delay_cmp, 32, stream.192, out.raw]
        out_raw.write_bytes(np.zeros(120 * 640, dtype='<i2').tobytes())
        return FakeProc()

    monkeypatch.setattr(LPN.subprocess, 'run', fake_run)
    frames = np.zeros((120, 33), dtype=np.uint8)
    keep = np.ones(120, dtype=bool)
    pcm = LPN.decode_evs(frames, keep, repo_root=REPO, tmp_dir=tmp_path)
    assert pcm.shape == (120 * 640,)
    assert seen_cmds and seen_cmds[0][1:4] == ['-q', '-no_delay_cmp', '32']

    # Bad length triggers BuildCheckFailed('B6')
    with pytest.raises(LS.BuildCheckFailed) as exc:
        LPN.decode_evs(np.zeros((121, 33), dtype=np.uint8), np.ones(121, dtype=bool), repo_root=REPO, tmp_dir=tmp_path)
    assert exc.value.check == 'B6'
