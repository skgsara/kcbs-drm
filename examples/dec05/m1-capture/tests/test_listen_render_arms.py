"""Step 8b, phase render, part 4: arms S/C/E/FLOOR(S), adapter/padding/origin rules, wrapper M8LO gating,
B6-B9/B14 checks, UT6/UT7/UT16/UT21/UT22, FC2/FC5/FC13/FC16 reproductions, and listen_session --render wiring.

No registered data, no network, no tracked audio files.
Heavy real-binary decodes / solver / estimator runs cache under untracked work/listen-m1-dry/.
"""
import csv
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3_support as S3  # noqa: E402
import step8a_support as S8  # noqa: E402

import listen_session as LSN  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import listen_audio as LA  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_render as LR  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402
from m1lib import listen_span as SP  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

REPO = S8.REPO
FIX = S8.FIX_LISTEN
DRY = REPO / 'work' / 'listen-m1-dry'


def _ok_probe(exe, _packages):
    doc = json.loads((REPO / LP.PINS_JSON_REL).read_text(encoding='ascii'))['interpreters']
    if '311' in str(exe) or 'venv311' in str(exe):
        return dict(doc['driver_and_decoder_side'])
    return dict(doc['solver_chain'])


def _make_dev_adapter_inputs(out_dir, bid, khz, counters, du, ks, accepted, margin8=None, margin5=None, prov=None, statuses=None):
    """Write minimal valid units_<kHz>.npz, keys_<kHz>.npz, and groups_<kHz>.csv for build_adapter_dir tests."""
    bdir = Path(out_dir) / bid
    bdir.mkdir(parents=True, exist_ok=True)
    n = len(counters)
    if margin8 is None:
        margin8 = np.full(n, 40.0, dtype=np.float32)
    if margin5 is None:
        acc_arr = np.asarray(accepted, dtype=bool)
        m8_arr = np.asarray(margin8, dtype=np.float32)
        margin5 = np.where(acc_arr, np.maximum(m8_arr, 10.0), m8_arr)
    if prov is None:
        prov = ['text' if bool(a) else '' for a in accepted]
    if statuses is None:
        statuses = ['S1' if bool(a) else 'S2' for a in accepted]

    u_c, u_p, u_du, u_held, u_in = [], [], [], [], []
    key_c, key_ks, key_acc, key_m8, key_ch, key_m5 = [], [], [], [], [], []
    g_rows = []
    for i, c in enumerate(counters.tolist()):
        st = statuses[i]
        acc = bool(accepted[i])
        adm_mask = 0
        if st in ('S1', 'S2'):
            phases = (0, 1, 2)
        elif st == 'S5':
            phases = (0, 1)
        else:
            phases = ()
        for p in phases:
            u_c.append(c)
            u_p.append(p)
            u_du.append(du[i, p])
            u_held.append(True)
            u_in.append(True)
            adm_mask |= (1 << p)
        if st == 'S1' or (st == 'S2'):
            key_c.append(c)
            key_ks.append(ks[i])
            key_acc.append(acc)
            key_m8.append(float(margin8[i]))
            key_ch.append(0 if acc else -1)
            key_m5.append(float(margin5[i]))
        g_rows.append({
            'counter': str(c), 'window_ms': '0', 'edge': '0', 'status': st,
            'held': str(adm_mask), 'admitted': str(adm_mask), 'copies': '1',
            't_ref_ns': '0', 't_complete_ns': '0', 'first_rx': '0', 'prev_used': '0',
            'prov': prov[i], 'margin5': '' if st in ('S5', 'S6') else repr(float(np.float32(margin5[i]))),
            'margin8': '' if st in ('S5', 'S6') or prov[i] == 'idle' else repr(float(np.float32(margin8[i]))),
            'choice': '0' if acc else '-1', 'accepted': '1' if acc else '0',
            'late_accepted': '0', 'covered': '1', 'tiers': '', 'alt_choice': '-1', 'rescue': '0', 'mixed_rx': '0',
        })

    np.savez_compressed(
        bdir / ('units_%d.npz' % khz),
        counters=np.array(u_c, dtype=np.int64),
        phases=np.array(u_p, dtype=np.uint8),
        du=np.stack(u_du).astype(np.uint8) if u_du else np.zeros((0, 716), np.uint8),
        held=np.array(u_held, dtype=bool),
        in_time=np.array(u_in, dtype=bool),
    )
    np.savez_compressed(
        bdir / ('keys_%d.npz' % khz),
        counters=np.array(key_c, dtype=np.uint32),
        ks=np.stack(key_ks).astype(np.uint8) if key_ks else np.zeros((0, 16), np.uint8),
        accepted=np.array(key_acc, dtype=bool),
        margin5=np.array(key_m5, dtype=np.float32),
        margin8=np.array(key_m8, dtype=np.float32),
        choice=np.array(key_ch, dtype=np.int16),
        alt_choice=np.full(len(key_c), -1, dtype=np.int16),
        rescue=np.zeros(len(key_c), dtype=np.uint8),
        t_complete_ns=np.zeros(len(key_c), dtype=np.int64),
        prev_used=np.zeros(len(key_c), dtype=bool),
    )
    cols = list(g_rows[0].keys())
    with open(bdir / ('groups_%d.csv' % khz), 'w', encoding='ascii', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator='\n')
        w.writeheader()
        w.writerows(g_rows)
    return bdir


# ----------------------------------------------------------------------------------------------------------------
# UT6 & UT23 & B6/B7/B8: adapter padding, S/C/FLOOR(S), M8LO wrapper gating
# ----------------------------------------------------------------------------------------------------------------
def test_UT6_B6_B7_B8_toy_timeline_adapter_padding_and_wrapper(tmp_path):
    first_c = 44000100
    counters = np.arange(first_c, first_c + 10, dtype=np.int64)
    # Mix of S1 (M8HI, idle, M8LO), S2, S5 (padding rule), S6 (gap after origin)
    statuses = ['S1', 'S1', 'S1', 'S1', 'S2', 'S5', 'S6', 'S1', 'S1', 'S1']
    accepted = [True, True, True, True, False, False, False, True, True, True]
    m8 = [12.0, float('inf'), 4.999999523162842, 12.0, -5.0, -5.0, 0.0, 12.0, 12.0, 12.0]
    prov = ['text', 'idle', 'text', 'text', '', '', '', 'text', 'text', 'text']

    # Populate group 0..2 with ACELP modes (0x60) in all 60 words so role-1 fill and role-2/3 solved can fire cleanly
    rng = np.random.default_rng(123)
    du = rng.integers(0, 256, size=(10, 3, 716), dtype=np.uint8)
    acelp_modes = np.full(60, 0x60, dtype=np.uint8)
    mm = S8.mm()
    for i in range(10):
        for p in range(3):
            du[i, p, mm.POS] = acelp_modes[20 * p:20 * p + 20]
    ks = rng.integers(0, 256, size=(10, 16), dtype=np.uint8)

    out_root = tmp_path / 'out'
    _make_dev_adapter_inputs(out_root, 'btoy', 6140, counters, du, ks, accepted, margin8=m8, prov=prov, statuses=statuses)

    class ToyUp:
        index = 0
        class prog:
            block_id = 'btoy'
            frequency_khz = 6140
        span = SP.Span(first_c, first_c + 9, first_c, first_c + 9)

    bundle = LR.build_adapter_dir(ToyUp, out_root, tmp_path / 'adapter', REPO)
    # S6 dropped from transport counters -> 9 distinct transport counters; S5 present only phases (0, 1) -> zero-padded in keys
    assert bundle.counters.tolist() == [first_c + i for i in range(10) if statuses[i] != 'S6']
    assert bundle.first_counter == first_c
    s5_idx = bundle.counters.tolist().index(first_c + 5)
    assert list(bundle.present[s5_idx]) == [True, True, False]
    assert bool(bundle.accepted[s5_idx]) is False
    assert np.all(bundle.ks16[s5_idx] == 0)

    # Plant solver decisions on live groups (accepted & 3 phases held: counters 0, 1, 2, 3, 7, 8, 9 -> live indices 0..6)
    facts = LR.group_facts_from_dict(REPO, bundle.facts_dict)
    # Give M8LO group (counter+2, live index 2) and M8HI group (counter+0, live index 0) solved role-2/3 passing v3
    lsf = {
        (0, 2): {'v3': (10, 20), 'v1': (10, 20), 'conf': 0.95, 'v3_pass': True, 'v1_pass': True},
        (2, 2): {'v3': (30, 40), 'v1': (30, 40), 'conf': 0.95, 'v3_pass': True, 'v1_pass': True},
        (2, 3): {'v3': (50, 60), 'v1': (50, 60), 'conf': 0.95, 'v3_pass': True, 'v1_pass': True},
    }
    pitch = {(0, 2): 1, (2, 2): 2, (2, 3): 3}
    gain = {(0, 1): 1, (2, 1): 2, (2, 2): 3, (2, 3): 4}

    K_dict = {
        'counters': bundle.counters, 'du': bundle.du3, 'present': bundle.present,
        'ks16': bundle.ks16, 'accepted': bundle.accepted, 'first': bundle.first_counter,
        'frames0': bundle.frames0, 'keep0': bundle.keep0, 'kind': np.zeros(len(bundle.keep0), np.uint8), 'rep': {},
    }
    frames_s, keep_s, keep_c, rows_s, rep = LR.schedule_s_and_c(
        REPO, K_dict, facts, lsf=lsf, pitch=pitch, gain=gain, driver_python=LP.resolve_driver_python(REPO),
    )

    # Check M8LO wrapper counts on UT6: counter+2 was M8LO with 15 role-1 fill + 15 role-2 solved + 15 role-3 solved cut!
    assert rep['S1_m8lo'] == 1 and rep['S1_idle'] == 1
    assert rep['m8lo_removed_fill'] == 15
    assert rep['m8lo_removed_solved'] == {2: 15, 3: 15} or rep['m8lo_removed_solved'] == {'2': 15, '3': 15}

    # Verify M8HI (counter+0) & idle (counter+1) kept their role-1 FILL and role-2 SOLVED; M8LO (counter+2) has ONLY role 0!
    c0_rows = [r for r in rows_s if int(r[2]) == first_c]
    c1_rows = [r for r in rows_s if int(r[2]) == first_c + 1]
    c2_rows = [r for r in rows_s if int(r[2]) == first_c + 2]
    assert sum(1 for r in c0_rows if r[13] == 'fill') == 15 and sum(1 for r in c0_rows if r[13] == 'solved') == 15
    assert sum(1 for r in c1_rows if r[13] == 'fill') == 15
    assert sum(1 for r in c2_rows if r[13] == 'exact') == 15
    assert sum(1 for r in c2_rows if r[13] in ('fill', 'solved')) == 0

    # Verify C == S minus FILL and SOLVED
    treat = np.array([r[13] for r in rows_s])
    assert np.array_equal(keep_c, keep_s & (treat != 'fill') & (treat != 'solved'))

    # Verify B7/B8 on windows (extend 8 groups cleanly from first_c)
    solved_sl, rm_fill, rm_slv, null_c = LR.check_b7_b8_window(
        rows_s, keep_s, keep_c, first_c, first_c, facts,
        expected_fill_slots=4 * 15,  # M8HI(0) + idle(1) + M8HI(3) + M8HI(7), with M8LO(2) excluded!
        statuses_by_counter=bundle.statuses_by_counter,
    )
    assert solved_sl == (15, 0) and rm_fill == 15 and rm_slv == (15, 15) and null_c is False

    # FLOOR(S) formula check
    n_flo = SP.floor_n_slots(ToyUp.span, first_c + 2)
    want_f = keep_s[:n_flo] & (np.random.default_rng([K.SEED, K.FLOOR_S_TAG, 7]).random(n_flo) >= K.Q_S)
    assert np.array_equal(SP.floor_keep(7, keep_s[:n_flo]), want_f)

    # Negative B6 check 1: tamper accepted bit in groups csv
    bdir = out_root / 'btoy'
    gtext = (bdir / 'groups_6140.csv').read_text(encoding='ascii')
    lines = gtext.splitlines()
    parts = lines[1].split(',')
    cols = lines[0].split(',')
    parts[cols.index('accepted')] = '0'
    lines[1] = ','.join(parts)
    (bdir / 'groups_6140.csv').write_text('\n'.join(lines) + '\n', encoding='ascii')
    with pytest.raises(LS.BuildCheckFailed) as exc_b6:
        LR.build_adapter_dir(ToyUp, out_root, tmp_path / 'adapter_bad', REPO)
    assert exc_b6.value.check == 'B6'

    # Negative B6 check 2: tamper admitted bit in groups csv while keeping accepted intact
    (bdir / 'groups_6140.csv').write_text(gtext, encoding='ascii')
    lines_adm = gtext.splitlines()
    parts_adm = lines_adm[1].split(',')
    parts_adm[cols.index('admitted')] = '1'
    lines_adm[1] = ','.join(parts_adm)
    (bdir / 'groups_6140.csv').write_text('\n'.join(lines_adm) + '\n', encoding='ascii')
    with pytest.raises(LS.BuildCheckFailed) as exc_b6_adm:
        LR.build_adapter_dir(ToyUp, out_root, tmp_path / 'adapter_bad_adm', REPO)
    assert exc_b6_adm.value.check == 'B6'
    assert 'units held phases' in str(exc_b6_adm.value.detail)
    (bdir / 'groups_6140.csv').write_text(gtext, encoding='ascii')

    # Negative B7 checks: M8LO kept fill, EXACT != 15, non-S1 kept slot, unexpected S1 kept slot, fill_slots mismatch
    rows_bad = [list(r) for r in rows_s]
    rows_bad[2 * K.SLOTS_PER_GROUP + 1][13] = 'fill'
    with pytest.raises(LS.BuildCheckFailed) as exc_b7_m8:
        LR.check_b7_b8_window(rows_bad, keep_s, keep_c, first_c, first_c, facts, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b7_m8.value.check == 'B7'

    rows_bad_ex = [list(r) for r in rows_s]
    rows_bad_ex[0][13] = 'conceal'
    keep_bad_ex = keep_s.copy()
    keep_bad_ex[0] = False
    with pytest.raises(LS.BuildCheckFailed) as exc_b7_ex:
        LR.check_b7_b8_window(rows_bad_ex, keep_bad_ex, keep_c, first_c, first_c, facts, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b7_ex.value.check == 'B7'
    assert 'EXACT' in str(exc_b7_ex.value.detail)

    keep_bad_s2 = keep_s.copy()
    keep_bad_s2[4 * K.SLOTS_PER_GROUP] = True
    with pytest.raises(LS.BuildCheckFailed) as exc_b7_s2:
        LR.check_b7_b8_window(rows_s, keep_bad_s2, keep_c, first_c, first_c, facts, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b7_s2.value.check == 'B7'

    keep_bad_s1 = keep_s.copy()
    conceal_idx = next(i for i, r in enumerate(rows_s[:K.SLOTS_PER_GROUP]) if r[13] == 'conceal' and not keep_s[i])
    keep_bad_s1[conceal_idx] = True
    with pytest.raises(LS.BuildCheckFailed) as exc_b7_kept:
        LR.check_b7_b8_window(rows_s, keep_bad_s1, keep_c, first_c, first_c, facts, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b7_kept.value.check == 'B7'

    with pytest.raises(LS.BuildCheckFailed) as exc_b7_fill:
        LR.check_b7_b8_window(rows_s, keep_s, keep_c, first_c, first_c, facts,
                              expected_fill_slots=999, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b7_fill.value.check == 'B7'

    # Negative B8 checks (both directions)
    with pytest.raises(LS.BuildCheckFailed) as exc_b8_pos:
        LR.check_b7_b8_window(rows_s, keep_s, keep_s.copy(), first_c, first_c, facts, statuses_by_counter=bundle.statuses_by_counter)
    assert exc_b8_pos.value.check == 'B8'

    facts_all_s2 = LR.group_facts_from_dict(REPO, {
        'counters': bundle.counters.tolist(),
        'accepted': [False] * len(bundle.counters),
        'margin8': [-5.0] * len(bundle.counters),
    })
    rows_null = [[i, 0.0, first_c + i // K.SLOTS_PER_GROUP, i % 4, '', '', 0, 0, 0, 0, 0, '', 0, 'conceal', '']
                 for i in range(K.SLOTS_PER_EXCERPT)]
    ks_null = np.zeros(K.SLOTS_PER_EXCERPT, dtype=bool)
    kc_mismatch = ks_null.copy()
    kc_mismatch[0] = True
    with pytest.raises(LS.BuildCheckFailed) as exc_b8_neg:
        LR.check_b7_b8_window(rows_null, ks_null, kc_mismatch, first_c, first_c, facts_all_s2)
    assert exc_b8_neg.value.check == 'B8'

    # WrapperRefusal -> contract.Refusal conversion check (accepted group with margin5 < 5.0)
    bad_fd = dict(bundle.facts_dict)
    bad_fd['margin5'] = [repr(float(x)) for x in np.full(len(bad_fd['counters']), 2.0, dtype=np.float32)]
    bad_facts = LR.group_facts_from_dict(REPO, bad_fd)
    with pytest.raises(Refusal) as exc_wr:
        LR.schedule_s_and_c(
            REPO, K_dict, bad_facts, lsf=lsf, pitch=pitch, gain=gain,
            driver_python=LP.resolve_driver_python(REPO),
        )
    assert 'accepted_below_margin5' in exc_wr.value.reasons and exc_wr.value.run_level is True


# ----------------------------------------------------------------------------------------------------------------
# UT7 & B9: E placement with gaps, tick offset formula, and +-5 partition invariance on dev0448
# ----------------------------------------------------------------------------------------------------------------
def test_UT7_B9_e_placement_gaps_and_dev0448_partition_invariance(tmp_path, monkeypatch):
    # Part A: gap & overflow arithmetic check on assemble_e_pcm (and est_dir precedence over CWD decoy)
    import wave
    est_sub = tmp_path / 'est_sub'
    est_sub.mkdir()
    w0 = est_sub / 'r0.wav'
    w0_decoy = tmp_path / 'r0.wav'
    w1 = tmp_path / 'r1.wav'
    s0 = np.full(2 * 640, 111, dtype=np.int16)
    s0_decoy = np.full(2 * 640, 999, dtype=np.int16)
    s1 = np.full(3 * 640, 222, dtype=np.int16)
    for p, arr in ((w0, s0), (w0_decoy, s0_decoy), (w1, s1)):
        with wave.open(str(p), 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(32000)
            wf.writeframes(arr.tobytes())
    files_info = [
        {'file': 'r0.wav', 'first_native_tick': 3, 'first_slot': 2},   # abs slot 62 (from c_origin), resolved via est_dir over CWD decoy
        {'file': str(w1), 'first_native_tick': 6, 'first_slot': 5},   # abs slot 125
    ]
    with monkeypatch.context() as mp:
        mp.chdir(tmp_path)
        pcm = LR.assemble_e_pcm(files_info, total_groups=3, base_counter=100, c_origin=100, est_dir=est_sub)
    assert pcm.shape == (3 * K.SAMPLES_PER_GROUP,)
    assert np.all(pcm[62 * 640:64 * 640] == 111)
    assert np.all(pcm[64 * 640:125 * 640] == 0)
    assert np.all(pcm[125 * 640:128 * 640] == 222)
    assert np.all(pcm[:62 * 640] == 0) and np.all(pcm[128 * 640:] == 0)

    # Part B: real pinned music estimator on 30 groups of dev0448 (43679422..43679451) + B9 +-5 + B14 estimator closure
    z = np.load(REPO / 'work/devsets/dev0448.npz', allow_pickle=False)
    c_all = z['counters'].astype(np.int64)
    m = (c_all >= 43679422) & (c_all <= 43679451)
    c, du = c_all[m], z['du'][m]
    present = np.ones((len(c), 3), dtype=bool)
    c_origin = int(c[0])
    n_groups = int(c[-1] - c_origin + 1)

    cache_file = DRY / 'dev-est-cache' / 'dev0448_43679422_43679451.npy'
    if cache_file.is_file():
        e_span = np.load(cache_file, allow_pickle=False)
    else:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        e_span = LR.render_arm_e(REPO, c, du, present, c_origin, c_origin, n_groups, capture_closure=True)
        np.save(cache_file, e_span, allow_pickle=False)

    # Always exercise real uncached estimator subprocess with B14 closure on a 4-group slice (~0.2s)
    pins_rep = LP.verify_all_pins(REPO, require_wrapper_pin=False, probe_fn=_ok_probe)
    e_mini = LR.render_arm_e(
        REPO, c[:4], du[:4], present[:4], c_origin, c_origin, 4,
        pins_report=pins_rep, allow_unpinned_wrapper=True, capture_closure=True,
    )
    assert e_mini.shape == (4 * K.SAMPLES_PER_GROUP,)

    c0 = c_origin + 10
    a = (c0 - c_origin) * K.SAMPLES_PER_GROUP
    e_cut = e_span[a:a + K.SAMPLES_PER_EXCERPT]
    got_local = LR.check_b9_window(REPO, c, du, present, c_origin, c0, e_cut)
    assert np.array_equal(got_local, e_cut)

    # Negative B9 check when 1 sample differs
    bad_cut = e_cut.copy()
    bad_cut[0] = np.int16(int(bad_cut[0]) ^ 1)
    with pytest.raises(LS.BuildCheckFailed) as exc_b9:
        LR.check_b9_window(REPO, c, du, present, c_origin, c0, bad_cut)
    assert exc_b9.value.check == 'B9'


# ----------------------------------------------------------------------------------------------------------------
# UT21: sample-level FC16 span-origin rule (shift vs pad) with real EVS_dec
# ----------------------------------------------------------------------------------------------------------------
def test_UT21_FC16_sample_level_shift_vs_pad_matches_fixture():
    _ensure = S8.mm()
    del _ensure
    sys.path.insert(0, str(REPO / 'scripts'))
    from keyed_listen import keyed_timeline

    z = np.load(REPO / 'work/devsets/dev0448.npz', allow_pickle=False)
    c_all = z['counters'].astype(np.int64)
    m = (c_all >= 43679422) & (c_all <= 43679640)
    c, du, ks, acc = c_all[m], z['du'][m], z['ks'][m], z['accepted'][m]
    c_start = int(c[0])

    cache_dir = DRY / 'fc16-cache'
    cache_dir.mkdir(parents=True, exist_ok=True)

    def _dec_cached(fr, kp, name):
        p = cache_dir / (name + '.npy')
        if p.is_file():
            return np.load(p, allow_pickle=False)
        arr = LPN.decode_evs(fr, kp, repo_root=REPO)
        np.save(p, arr, allow_pickle=False)
        return arr

    for drop_k, tag, want_c_origin, want_pad_groups, want_flo_diff in (
        (4, 'lead4', 43679426, 4, 270438),
        (25, 'lead25', 43679448, 26, 214135),
    ):
        want = json.loads((FIX / ('span-origin-%s.json' % tag)).read_text(encoding='ascii'))
        admitted = c[drop_k:]
        sp = SP.make_span(43679422, 43679640, [int(c[drop_k]) + 40], c_start, int(c[-1]), admitted)
        assert sp.c_origin == want_c_origin and sp.leading_groups_without_unit == want_pad_groups

        c2, du2, ks2, acc2 = c[drop_k:], du[drop_k:], ks[drop_k:], acc[drop_k:]
        pr2 = np.ones((len(c2), 3), dtype=bool)
        first, frames_s, keep_s, _ = keyed_timeline(c2, du2, pr2, ks2, acc2, 'fill')
        assert int(first) == sp.c_origin

        pad_n = sp.leading_groups_without_unit * K.SLOTS_PER_GROUP
        frames_p = np.concatenate([np.zeros((pad_n, 33), np.uint8), frames_s])
        keep_p = np.concatenate([np.zeros(pad_n, bool), keep_s])

        c0 = sp.c_origin + 40
        a_s, b_s = SP.cut_range(sp, c0)
        a_p = (c0 - c_start) * K.SAMPLES_PER_GROUP

        xs = _dec_cached(frames_s, keep_s, 'shift_s_' + tag)
        xp = _dec_cached(frames_p, keep_p, 'pad_s_' + tag)
        assert int((xs[a_s:b_s] != xp[a_p:a_p + K.SAMPLES_PER_EXCERPT]).sum()) == want['window_samples_differing_shift_vs_pad'] == 0

        kf_s = SP.floor_keep(0, keep_s)
        kf_p = SP.floor_keep(0, keep_p)
        fs = _dec_cached(frames_s, kf_s, 'shift_f_' + tag)
        fp = _dec_cached(frames_p, kf_p, 'pad_f_' + tag)
        assert int((fs[a_s:b_s] != fp[a_p:a_p + K.SAMPLES_PER_EXCERPT]).sum()) == want['floor_s_window_samples_differing_shift_vs_pad'] == want_flo_diff


# ----------------------------------------------------------------------------------------------------------------
# UT22 / B14: real solver chain + schedule_s_and_c with subprocess runtime import closure
# ----------------------------------------------------------------------------------------------------------------
def test_UT22_B14_real_solver_chain_and_runtime_closure(tmp_path, monkeypatch):
    import os
    import subprocess
    doc = LP.load_pins_doc(REPO)
    pins_rep = LP.verify_all_pins(REPO, require_wrapper_pin=False, probe_fn=_ok_probe)
    z = np.load(REPO / 'work/devsets/dev0448.npz', allow_pickle=False)
    c_all = z['counters'].astype(np.int64)
    # 43679767..43679812 contains solved positions 348, 356, 372, 384 (FC18 c) -> pitch/lsf/gain all run cleanly!
    lo, hi = 43679422 + 345, 43679422 + 390
    m = (c_all >= lo) & (c_all <= hi)
    c, du, ks, acc = c_all[m], z['du'][m], z['ks'][m], z['accepted'][m]

    out_root = tmp_path / 'out'
    _make_dev_adapter_inputs(out_root, 'devslice', 6140, c, du, ks, acc)

    class SliceUp:
        index = 0
        class prog:
            block_id = 'devslice'
            frequency_khz = 6140
        span = SP.Span(lo, hi, int(c[0]), int(c[-1]))

    cache_hidden = DRY / 'dev-solver-cache' / ('hidden_%d_%d' % (lo, hi))
    bundle = LR.build_adapter_dir(SliceUp, out_root, tmp_path / 'adapter', REPO)
    if (cache_hidden / 'report.json').is_file() and (cache_hidden / 'closure_done.json').is_file():
        hdir = cache_hidden
        reports = json.loads((cache_hidden / 'closure_done.json').read_text(encoding='ascii'))
        LP.check_import_closure(sorted({m for r in reports for m in r['modules']}), doc, REPO, allow_unpinned_wrapper=True)
    else:
        cache_hidden.parent.mkdir(parents=True, exist_ok=True)
        if cache_hidden.exists():
            shutil.rmtree(cache_hidden)
        hdir, reports = LR.run_solver_chain(
            REPO, bundle.adapter_dir, cache_hidden, pins_rep, bundle.stream_sha256,
            allow_unpinned_wrapper=True,
        )
        (cache_hidden / 'closure_done.json').write_text(json.dumps(reports), encoding='ascii')

    loaded_mods = {m for r in reports for m in r['modules']}
    assert 'examples/dec03/live-v2/hidden_listen_v2.py' in loaded_mods
    assert 'examples/dec03/lsf-pair/lsf_joint.py' in loaded_mods
    assert 'examples/dec03/pitch-byte/pitch_solve.py' in loaded_mods
    assert 'examples/dec03/gain-bytes/gain_solve.py' in loaded_mods

    facts = LR.group_facts_from_dict(REPO, bundle.facts_dict)
    frames_s, keep_s, keep_c, rows_s, _ = LR.schedule_s_and_c(
        REPO, None, facts, adapter_dir=bundle.adapter_dir, hidden_dir=hdir,
        stream_sha=bundle.stream_sha256, pins_report=pins_rep,
        allow_unpinned_wrapper=True, capture_closure=True, tmp_dir=tmp_path,
    )
    assert frames_s.shape == (int(c[-1] - c[0] + 1) * K.SLOTS_PER_GROUP, 33)
    assert sum(1 for r in rows_s if r[13] == 'solved') > 0

    # Fast uncached B14 test: run_solver_chain MUST write sitecustomize hook and require >=4 closure reports
    dump_count = [2]
    orig_sub_run = subprocess.run

    def _mock_solver_run(cmd, **kw):
        if len(cmd) >= 2 and 'hidden_listen_v2.py' in str(cmd[1]):
            env = kw['env']
            hook_p = Path(env['PYTHONPATH'].split(os.pathsep)[0]) / 'sitecustomize.py'
            assert hook_p.is_file()
            hd = Path(cmd[3])
            hd.mkdir(parents=True, exist_ok=True)
            (hd / 'report.json').write_text(json.dumps({
                'keyed_stream_sha256': bundle.stream_sha256,
                'model_sha256': pins_rep.pins[LP.V3_MODEL_REL],
            }), encoding='ascii')
            cout = Path(env['CLOSURE_OUT'])
            cout.mkdir(parents=True, exist_ok=True)
            for idx in range(dump_count[0]):
                (cout / ('stage_%d.json' % idx)).write_text(json.dumps({
                    'python': '3.13.18', 'executable': str(REPO / LP.SOLVER_PY_REL),
                    'argv': ['stage_%d.py' % idx],
                    'modules': ['examples/dec03/live-v2/hidden_listen_v2.py'],
                }), encoding='ascii')
            return subprocess.CompletedProcess(cmd, 0, b'', b'')
        return orig_sub_run(cmd, **kw)

    monkeypatch.setattr(subprocess, 'run', _mock_solver_run)
    with pytest.raises(Refusal) as exc_short:
        LR.run_solver_chain(
            REPO, bundle.adapter_dir, tmp_path / 'h_short', pins_rep, bundle.stream_sha256,
            allow_unpinned_wrapper=True,
        )
    assert 'pin_set_not_closed' in exc_short.value.reasons

    dump_count[0] = 4
    _hd4, reps4 = LR.run_solver_chain(
        REPO, bundle.adapter_dir, tmp_path / 'h_ok', pins_rep, bundle.stream_sha256,
        allow_unpinned_wrapper=True,
    )
    assert len(reps4) == 4


# ----------------------------------------------------------------------------------------------------------------
# FC2 / FC5 / FC13 / LR1: exact dev0448 counts and regenerated LR1 + FC13 statistics
# ----------------------------------------------------------------------------------------------------------------
def test_FC2_FC5_dev0448_counts_and_lr1_statistics():
    if S3.dev_missing():
        pytest.skip(S3.dev_missing())
    K0 = S3.build_K()
    lsf, pitch, gain = S3.solver_records('base')
    import receiver_m8 as rm
    facts = rm.GroupFacts(K0['counters'], K0['accepted'], np.full(len(K0['counters']), 40.0, dtype=np.float32))
    frames_s, keep_s, keep_c, rows_s, _ = LR.schedule_s_and_c(
        REPO, K0, facts, lsf=lsf, pitch=pitch, gain=gain,
    )
    assert sum(1 for r in rows_s if r[13] == 'exact') == 7530
    assert sum(1 for r in rows_s if r[13] == 'fill') == 374
    assert sum(1 for r in rows_s if r[13] == 'solved') == 155
    assert sum(1 for r in rows_s if r[13] == 'solved' and int(r[3]) == 2) == 67
    assert sum(1 for r in rows_s if r[13] == 'solved' and int(r[3]) == 3) == 88
    assert int(keep_s.sum()) == 8059 and int(keep_c.sum()) == 7530

    # Decode S, C, E once on dev0448 579-group span (cached under work/listen-m1-dry/dev0448-cache/) and verify lr1-regenerated.json
    cdir = DRY / 'dev0448-cache'
    cdir.mkdir(parents=True, exist_ok=True)
    if (cdir / 'S.npy').is_file() and (cdir / 'E.npy').is_file():
        pcm_s = np.load(cdir / 'S.npy', allow_pickle=False)
        pcm_e = np.load(cdir / 'E.npy', allow_pickle=False)
    else:
        pcm_s = LPN.decode_evs(frames_s, keep_s, repo_root=REPO)
        pcm_e = LR.render_arm_e(
            REPO, K0['counters'], K0['du'], K0['present'],
            int(K0['first']), int(K0['first']), len(frames_s) // K.SLOTS_PER_GROUP,
        )
        np.save(cdir / 'S.npy', pcm_s, allow_pickle=False)
        np.save(cdir / 'E.npy', pcm_e, allow_pickle=False)

    want_lr1 = json.loads((FIX / 'lr1-regenerated.json').read_text(encoding='ascii'))
    gains, after = [], []
    n_win = pcm_s.size // K.SAMPLES_PER_EXCERPT
    hi_count = lo_count = clamp_count = cap_count = 0
    for w in range(n_win):
        a = w * K.SAMPLES_PER_EXCERPT
        b = a + K.SAMPLES_PER_EXCERPT
        sc, ec = pcm_s[a:b], pcm_e[a:b]
        if LA.rms_dbfs(sc) <= K.SILENCE_DBFS:
            lo_count += 1
            continue
        hi_count += 1
        res = LA.apply_lr1(sc, ec)
        gains.append(res.gain)
        if res.clamped:
            clamp_count += 1
        if res.peak_capped:
            cap_count += 1
        after.append(LA.rms_dbfs(res.audio) - LA.rms_dbfs(sc))

    assert hi_count == want_lr1['windows_S_above_minus50'] == 50
    assert lo_count == want_lr1['windows_S_at_or_below_minus50'] == 22
    assert clamp_count == want_lr1['LR1_gain']['clamp_binds'] == 0
    assert cap_count == want_lr1['LR1_gain']['peak_cap_binds'] == 0
    assert round(float(np.median(gains)), 3) == want_lr1['LR1_gain']['median']
    assert round(float(min(gains)), 3) == want_lr1['LR1_gain']['min']
    assert round(float(max(gains)), 3) == want_lr1['LR1_gain']['max']
    assert round(float(np.median(after)), 2) == want_lr1['after_gain_E_minus_S_dB']['median']

    # FC13 check against fc13-floor-s.csv / fc13-floor-summary.json on windows flo_index 0..2 at Q_S=0.80
    fc13_summary = json.loads((FIX / 'fc13-floor-summary.json').read_text(encoding='ascii'))
    assert any('Q=0.8' in ln and '-13.8' in ln and '24.4 dB' in ln for ln in fc13_summary['lines'])
    with (FIX / 'fc13-floor-s.csv').open(encoding='ascii') as fh:
        fc13_rows = [r for r in csv.DictReader(fh) if r['q'] == '0.8']
    first_c = int(K0['first'])
    sp_full = SP.Span(first_c, first_c + len(frames_s) // K.SLOTS_PER_GROUP - 1, first_c,
                      first_c + len(frames_s) // K.SLOTS_PER_GROUP - 1)
    for row in fc13_rows[:3]:
        fidx = int(row['excerpt_index'])
        off = int(row['start_group_offset'])
        c0 = first_c + off
        n_flo = SP.floor_n_slots(sp_full, c0)
        kf = SP.floor_keep(fidx, keep_s[:n_flo])
        fp_cache = cdir / ('fc13_q08_%d.npy' % fidx)
        if fp_cache.is_file():
            f_span = np.load(fp_cache, allow_pickle=False)
        else:
            f_span = LPN.decode_evs(frames_s[:n_flo], kf, repo_root=REPO)
            np.save(fp_cache, f_span, allow_pickle=False)
        a, b = SP.cut_range(sp_full, c0)
        f_clip = f_span[a:b]
        s_clip = pcm_s[a:b]
        assert LA.rail_count(f_clip) == int(row['rail']) == 0
        assert round(LA.rms_dbfs(f_clip) - LA.rms_dbfs(s_clip), 2) == float(row['level_vs_S_db'])
        assert round(LA.lsd(f_clip, s_clip), 2) == float(row['lsd_vs_S_db'])


# ----------------------------------------------------------------------------------------------------------------
# UT16 / B2 / B1 / B16 / disk / trailing-extend: CLI determinism and refusal gates
# ----------------------------------------------------------------------------------------------------------------
def _synthetic_night_2prog(tmp_path):
    start0, start1 = '2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z'
    c0, _ = S8.counter_span(start0, 1)
    c1, _ = S8.counter_span(start1, 1)
    gs0 = S8.programme_groups(c0, 1, S8.tiles_n(5, n_s2=2, a1=2))
    gs1 = S8.programme_groups(c1, 1, S8.tiles_n(5, n_s2=2, a1=2))
    return S8.Night(tmp_path, {
        'b1': {6140: dict(gs=gs0 + gs1, programmes=[
            S8.programme_entry(start0, 1, 30.0, 'music-TCX-heavy'),
            S8.programme_entry(start1, 1, 25.0, 'music-HQ-heavy'),
        ])}
    })


def test_UT16_B2_listen_session_render_determinism_jobs_1_vs_2(tmp_path):
    LR._ensure_sys_paths(REPO)
    import receiver_m8  # noqa: F401
    night = _synthetic_night_2prog(tmp_path)

    def _det_decoder(frames, keep):
        n = len(frames) * K.SAMPLES_PER_SLOT
        t = np.arange(n, dtype=np.float64)
        base = np.rint(3000.0 * np.sin(2.0 * np.pi * t / 32.0)).astype(np.int16)
        # Keep-dependent sample variation across S/C/FLOOR without any rail
        mask_s = np.repeat(keep, K.SAMPLES_PER_SLOT)
        return np.where(mask_s, base, (base // 4)).astype(np.int16)

    def _det_estimator(counters, du3, present, c_origin, base_c, total_groups):
        n = int(total_groups) * K.SAMPLES_PER_GROUP
        t = np.arange(n, dtype=np.float64) + 100.0 * (base_c - c_origin)
        return np.rint(1000.0 * np.sin(2.0 * np.pi * t / 47.0)).astype(np.int16)

    def _det_solver(_up, _bundle, _hdir):
        return {'lsf': {}, 'pitch': {}, 'gain': {}}

    # Place pins.json + pinned files into night.repo for standalone repo render test
    doc_pins = json.loads((REPO / LP.PINS_JSON_REL).read_text(encoding='ascii'))
    for row in doc_pins['pins']:
        dst = night.repo / row['file']
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / row['file'], dst)
    w_dst = night.repo / LP.WRAPPER_REL
    if not w_dst.exists():
        w_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / LP.WRAPPER_REL, w_dst)
    p_dst = night.repo / LP.PINS_JSON_REL
    p_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.PINS_JSON_REL, p_dst)
    c_src = REPO / doc_pins['evs_c_tree']['root']
    c_dst = night.repo / doc_pins['evs_c_tree']['root']
    for p in c_src.rglob('*'):
        if p.is_file():
            dp = c_dst / p.relative_to(c_src)
            if not dp.exists():
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dp)

    # Allow temporary repo's test helper paths / dev paths if any beyond pins; in-process uses REPO's own loaded m1lib
    extra_allow = set(LP.loaded_repo_modules(night.repo))
    runs = []
    for tag, jobs, r_phase in (('j1a', 1, False), ('j1b', 1, False), ('j2', 2, True)):
        w = tmp_path / ('w_' + tag)
        c = tmp_path / ('custody_' + tag + '.json')
        lines = []
        argv = [
            'render' if r_phase else 'select',
            '--out-root', str(night.out), '--work', str(w), '--repo-root', str(night.repo),
            '--custody', str(c), '--jobs', str(jobs), '--allow-unpinned-wrapper',
            '--driver-python', str(REPO / LP.DRIVER_PY_REL),
            '--solver-python', str(REPO / LP.SOLVER_PY_REL),
        ]
        if not r_phase:
            argv.append('--render')
        rc = LSN.main(
            argv, out=lines.append, probe_fn=_ok_probe,
            utc_now=lambda: '2026-12-08T19:00:00Z',
            solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
            extra_closure_allowed=extra_allow, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
        )
        assert rc == K.EXIT_OK, '\n'.join(lines)
        assert 'no amendment: the values of 13.3 stand' in lines
        sel_sha = contract.sha256_file(w / '_internal' / 'selection.json')
        rlog_sha = contract.sha256_file(w / '_internal' / 'render_log.json')
        clip_hashes = {
            p.name: contract.sha256_file(p)
            for p in sorted((w / '_internal' / 'clips').glob('*.npz'))
        }
        runs.append((sel_sha, rlog_sha, clip_hashes, lines, w))

    assert runs[0][0] == runs[1][0] == runs[2][0]
    assert runs[0][1] == runs[1][1] == runs[2][1]
    assert runs[0][2] == runs[1][2] == runs[2][2]
    assert len(runs[0][2]) == 10
    sel_doc = json.loads((runs[0][4] / '_internal' / 'selection.json').read_text(encoding='ascii'))
    assert isinstance(sel_doc['pins_digest'], str) and len(sel_doc['pins_digest']) == 64

    # Trailing non-held window extension (M26): c_last < max_win_end extends concealed trailing groups cleanly
    start_tr = '2026-12-06T20:00:00Z'
    c_tr, _ = S8.counter_span(start_tr, 1)
    gs_tr = [S8.grp(c_tr + k, 'S1', 'hi', S8.modes60(plant=[(1, S8.ACELP)] * 2), phases=(0, 1, 2)) for k in range(7)]
    gs_tr.append(S8.grp(c_tr + 7, 'S2', 'hi', S8.modes60(), phases=()))
    for k in range(8, 250):
        gs_tr.append(S8.grp(c_tr + k, 'S6'))
    night_tr = S8.Night(tmp_path / 'tr', {
        'btr': {6140: dict(gs=gs_tr, programmes=[S8.programme_entry(start_tr, 1, 10.0, 'music-TCX-heavy')])}
    })
    for row in doc_pins['pins']:
        dst = night_tr.repo / row['file']
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / row['file'], dst)
    (night_tr.repo / LP.PINS_JSON_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.PINS_JSON_REL, (night_tr.repo / LP.PINS_JSON_REL))
    (night_tr.repo / LP.WRAPPER_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.WRAPPER_REL, night_tr.repo / LP.WRAPPER_REL)
    c_tr_dst = night_tr.repo / doc_pins['evs_c_tree']['root']
    for p in c_src.rglob('*'):
        if p.is_file():
            dp = c_tr_dst / p.relative_to(c_src)
            if not dp.exists():
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dp)
    pins_tr = LP.verify_all_pins(
        night_tr.repo, require_wrapper_pin=False,
        driver_python=str(REPO / LP.DRIVER_PY_REL), solver_python=str(REPO / LP.SOLVER_PY_REL),
        probe_fn=_ok_probe,
    )
    in_tr = night_tr.read()
    p1_tr = LS.run_pass1(in_tr)
    assert len(p1_tr.used) == 1
    up_tr = p1_tr.used[0]
    assert up_tr.span.c_last == c_tr + 6 and up_tr.chosen[0].c0 == c_tr
    out_tr = LR.render_programme_span(
        up_tr, night_tr.out, tmp_path / 'wtr', night_tr.repo, pins_tr,
        utc_now=lambda: '2026-12-08T19:00:00Z',
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        allow_unpinned_wrapper=True, extra_closure_allowed=set(LP.loaded_repo_modules(night_tr.repo)),
    )
    assert (0, c_tr) in out_tr['windows']
    with np.load(tmp_path / 'wtr' / '_internal' / 'clips' / ('p00_c%d.npz' % c_tr), allow_pickle=False) as zc:
        assert zc['s'].size == K.SAMPLES_PER_EXCERPT and zc['e'].size == K.SAMPLES_PER_EXCERPT

    # Strict wrapper pin refusal when --allow-unpinned-wrapper is omitted and pins.json lacks wrapper pin (M28)
    pins_path = night.repo / LP.PINS_JSON_REL
    orig_pins_bytes = pins_path.read_bytes()
    unpinned_doc = dict(doc_pins)
    unpinned_doc['pins'] = [row for row in doc_pins['pins'] if row.get('file') != LP.WRAPPER_REL]
    unpinned_doc['not_yet_pinned'] = {'file': LP.WRAPPER_REL, 'exists': False, 'reason': 'unpinned test'}
    lines_strict = []
    try:
        pins_path.write_bytes(json.dumps(unpinned_doc, indent=1).encode('ascii'))
        rc_strict = LSN.main(
            ['render', '--out-root', str(night.out), '--work', str(tmp_path / 'wstrict'), '--repo-root', str(night.repo),
             '--custody', str(tmp_path / 'cstrict.json'),
             '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
            out=lines_strict.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
        )
    finally:
        pins_path.write_bytes(orig_pins_bytes)
    assert rc_strict == K.EXIT_REFUSAL and not (tmp_path / 'wstrict').exists()
    assert any('receiver_m8.py' in ln or 'wrapper' in ln for ln in lines_strict)

    # Disk space refusal (< 15 GiB) stops cleanly before pass 1 / render (M27)
    lines_disk = []
    rc_disk = LSN.main(
        ['render', '--out-root', str(night.out), '--work', str(tmp_path / 'wdisk'), '--repo-root', str(night.repo),
         '--custody', str(tmp_path / 'cdisk.json'), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_disk.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 15 * (1024 ** 3) - 1,
    )
    assert rc_disk == K.EXIT_REFUSAL and not (tmp_path / 'wdisk').exists()

    # B1 failure under render=True (groups_<kHz>.csv status changes during render -> EXIT_REFUSAL, M30)
    gcsv_p = night.out / 'b1' / 'groups_6140.csv'
    orig_gcsv = gcsv_p.read_text(encoding='ascii')
    def _mutating_solver(up, bundle, hdir):
        glines = gcsv_p.read_text(encoding='ascii').splitlines()
        cols = glines[0].split(',')
        st_col = cols.index('status')
        c_col = cols.index('counter')
        target_c = str(up.chosen[0].c0)
        for idx in range(1, len(glines)):
            f = glines[idx].split(',')
            if f[c_col] == target_c:
                f[st_col] = 'S5'
                glines[idx] = ','.join(f)
                break
        gcsv_p.write_text('\n'.join(glines) + '\n', encoding='ascii')
        return {'lsf': {}, 'pitch': {}, 'gain': {}}

    lines_b1 = []
    rc_b1 = LSN.main(
        ['render', '--out-root', str(night.out), '--work', str(tmp_path / 'wb1'), '--repo-root', str(night.repo),
         '--custody', str(tmp_path / 'cb1.json'), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_b1.append, probe_fn=_ok_probe,
        utc_now=lambda: '2026-12-08T19:00:00Z',
        solver_runner=_mutating_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed=extra_allow, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    gcsv_p.write_text(orig_gcsv, encoding='ascii')
    assert rc_b1 == K.EXIT_REFUSAL and any('B1' in ln for ln in lines_b1)
    assert not (tmp_path / 'wb1' / '_internal' / 'selection.json').exists()
    assert not (tmp_path / 'cb1.json').exists()

    # Backward compatibility: without --render, select still stops with EXIT_NO_RENDER = 5
    lines_no = []
    assert LSN.run_select(
        night.repo, night.out, tmp_path / 'wno', tmp_path / 'cno.json',
        driver_python=str(REPO / LP.DRIVER_PY_REL), solver_python=str(REPO / LP.SOLVER_PY_REL),
        out=lines_no.append,
    ) == K.EXIT_NO_RENDER

    # CLI B16 integration (N05): repo with Amendment 1 enforces B16(a, b, d) and prints Amendment 1 verification
    import os
    import subprocess
    start0, start1 = '2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z'
    c0_a1, _ = S8.counter_span(start0, 1)
    c1_a1, _ = S8.counter_span(start1, 1)
    night_a1 = S8.Night(
        tmp_path / 'a1',
        {'b1': {6140: dict(
            gs=S8.programme_groups(c0_a1, 1, S8.tiles_n(5, n_s2=2, a1=2))
            + S8.programme_groups(c1_a1, 1, S8.tiles_n(5, n_s2=2, a1=2)),
            programmes=[
                S8.programme_entry(start0, 1, 30.0, 'music-TCX-heavy'),
                S8.programme_entry(start1, 1, 25.0, 'music-HQ-heavy'),
            ],
        )}},
        untracked_listen=True,
    )

    def _git_c(repo, rel, msg, iso_ts):
        env = dict(os.environ)
        env['GIT_CONFIG_NOSYSTEM'] = '1'
        env['GIT_CONFIG_GLOBAL'] = os.devnull
        env['GIT_AUTHOR_DATE'] = iso_ts
        env['GIT_COMMITTER_DATE'] = iso_ts
        subprocess.run(['git', '-C', str(repo), 'add', '--', rel], check=True, env=env)
        subprocess.run(
            ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
             '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', msg],
            check=True, env=env,
        )

    pilot_p = night_a1.repo / LP.PILOT_ANSWERS_REL
    pilot_p.parent.mkdir(parents=True, exist_ok=True)
    pilot_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    _git_c(night_a1.repo, LP.PILOT_ANSWERS_REL, 'pilot answers', '2026-12-08T17:00:00Z')

    spec_txt = (night_a1.repo / K.SPEC_REL).read_text(encoding='utf-8')
    amend1 = (
        '\nAmendment 1 of section 17, dated 2026-12-09: pilot answers ok; '
        'no registered excerpt has been rendered; listen-manifest.json has not been committed.\n'
    )
    (night_a1.repo / K.SPEC_REL).write_text(
        spec_txt.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1, 1),
        encoding='utf-8',
    )
    _git_c(night_a1.repo, K.SPEC_REL, 'amendment 1', '2026-12-08T18:00:00Z')
    _git_c(night_a1.repo, str(night_a1.listen_path.relative_to(night_a1.repo)), 'listen manifest', '2026-12-08T18:30:00Z')

    for row in doc_pins['pins']:
        dst = night_a1.repo / row['file']
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / row['file'], dst)
    (night_a1.repo / LP.PINS_JSON_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.PINS_JSON_REL, night_a1.repo / LP.PINS_JSON_REL)
    (night_a1.repo / LP.WRAPPER_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.WRAPPER_REL, night_a1.repo / LP.WRAPPER_REL)
    c_a1_dst = night_a1.repo / doc_pins['evs_c_tree']['root']
    for p in c_src.rglob('*'):
        if p.is_file():
            dp = c_a1_dst / p.relative_to(c_src)
            if not dp.exists():
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dp)
    extra_allow_a1 = set(LP.loaded_repo_modules(night_a1.repo))

    lines_a1_bad = []
    ts_bad = iter(['2026-12-08T19:00:00Z', '2026-12-08T18:00:00Z'])
    rc_a1_bad = LSN.main(
        ['render', '--out-root', str(night_a1.out), '--work', str(tmp_path / 'wa1_bad'),
         '--repo-root', str(night_a1.repo), '--custody', str(tmp_path / 'ca1_bad.json'),
         '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_a1_bad.append, probe_fn=_ok_probe,
        utc_now=lambda: next(ts_bad),
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed=extra_allow_a1, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_a1_bad == K.EXIT_REFUSAL and any('B16' in ln for ln in lines_a1_bad)
    assert not (tmp_path / 'wa1_bad' / '_internal' / 'selection.json').exists()

    lines_a1_ok = []
    rc_a1_ok = LSN.main(
        ['render', '--out-root', str(night_a1.out), '--work', str(tmp_path / 'wa1_ok'),
         '--repo-root', str(night_a1.repo), '--custody', str(tmp_path / 'ca1_ok.json'),
         '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_a1_ok.append, probe_fn=_ok_probe,
        utc_now=lambda: '2026-12-08T19:00:00Z',
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed=extra_allow_a1, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_a1_ok == K.EXIT_OK, '\n'.join(lines_a1_ok)
    assert any('Amendment 1 verified' in ln for ln in lines_a1_ok)
    rlog_a1 = json.loads((tmp_path / 'wa1_ok' / '_internal' / 'render_log.json').read_text(encoding='utf-8'))
    assert len(rlog_a1) == 2

    # UT15 through listen_session CLI: broken model hash stops with EXIT_REFUSAL = 2 and writes nothing
    mod_p = night.repo / LP.V3_MODEL_REL
    mod_p.write_bytes(b'corrupt')
    lines_ref = []
    rc_bad = LSN.main(
        ['render', '--out-root', str(night.out), '--work', str(tmp_path / 'wbad'), '--repo-root', str(night.repo),
         '--custody', str(tmp_path / 'cbad.json'), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_ref.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_bad == K.EXIT_REFUSAL
    assert 'nothing is written for the owner' in lines_ref
    assert not (tmp_path / 'wbad').exists()
