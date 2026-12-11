"""Phase kit of the LISTEN generator: trial list, rule RE, seeds/SALT, balancing, sittings, blinding, B9/B10/B11/B12/B16/B17,
custody checks, attempt 2 exclusions, owner sheet, answers CSV template, and kit --pilot
(LISTEN-SESSION-SPEC.md sections 6.9 steps 6-7, 7.3, 9.1-9.7, 10, 13.1-13.3, Appendices A, B, D).

Importing this module has no side effects and reads/writes no files until a builder/checker is called.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

from . import contract
from . import listen_audio as LA
from . import listen_constants as K
from . import listen_inputs as LI
from . import listen_panel as LPN
from . import listen_pins as LP
from . import listen_render as LR
from . import listen_select as LS
from .contract import Refusal

SALT_PREFIX = 'M1-LISTEN-V1'
DRY_SALT_PREFIX = 'M1-LISTEN-DRY'
PILOT_SALT_PREFIX = 'M1-LISTEN-PILOT'
ORDER_MAX_ATTEMPTS = 200_000

TEST_KINDS = ('T-C', 'T-E')
VALIDITY_KINDS = ('VF-R', 'VF-S', 'VI', 'VR')
ALL_KINDS = ('T-C', 'T-E', 'VF-R', 'VF-S', 'VI', 'VR')
PILOT_KINDS = ('PF-R', 'PF-S', 'PR', 'PI')

DEFAULT_TRIAL_ORDER_REL = K.M1_REL + '/results/listen/trial-order.json'
DEFAULT_ANSWERS_DIR_REL = K.M1_REL + '/results/listen'
PILOT_WORK_SESSION = 'pilot'

TRIAL_ORDER_KEYS = ('excerpt_or_panel_id', 'kind', 'position', 'ref_first', 'sitting', 'trial')
FORBIDDEN_TRIAL_ORDER_KEYS = frozenset({'clip1_arm', 'clip2_arm', 'arm', 'arms', 'clip_serials', 'dither_redraws'})
FORBIDDEN_CUSTODY_ARM_KEYS = frozenset({
    's_sha256', 'c_sha256', 'e_sha256', 'floor_sha256', 'floor_s_sha256', 'floor_r_sha256',
    'ref_sha256', 'sdev_sha256', 's_dev_sha256',
    'g192_sha256', 'span_sha256', 'arm_hashes', 'clip_hashes', 'arm_sha256', 'decode_sha256',
})
_FORBIDDEN_CUSTODY_RE = re.compile(r'^(arm|clip|decode|g192|span|s|c|e|floor|ref).*sha256$', re.I)

_A_ARM = {
    'T-C': 'S',
    'T-E': 'S',
    'VF-S': 'S',
    'VI': 'S',
    'VF-R': 'REF',
    'VR': 'REF',
    'PF-R': 'REF',
    'PF-S': 'S_dev',
    'PR': 'REF',
    'PI': 'REF',
}
_B_ARM = {
    'T-C': 'C',
    'T-E': 'E',
    'VF-S': 'FLOOR(S)',
    'VI': 'S',
    'VF-R': 'FLOOR(R)',
    'VR': 'S_dev',
    'PF-R': 'FLOOR(R)',
    'PF-S': 'FLOOR(S_dev)',
    'PR': 'S_dev',
    'PI': 'REF',
}

_OWNER_SHEET_BODY = """You will hear {sittings_desc} (about {typical_per_sitting} pairs per sitting). In each pair the first clip plays, then the second; both are about 10 seconds of broadcast music. Say which sounds better as music coming from a radio: first, second, or tie (you cannot tell, or they are equally good). Some pairs are two copies of the same clip; some pairs are clearly broken on purpose. Answer each pair on its own. You may replay a pair as often as you like; your first answer stands.

Set the volume once at the start of a sitting and leave it. Use the same headphones or speakers for both sittings. Do not open the key file, the kit's metadata or any analysis tool until your answers are saved and committed. If a pair could not be judged (interruption, wrong file), answer void and write the reason in the note column; a void without a note makes the file incomplete. Write your answers in {answers_file} with the header
trial,sitting,answer,saved_utc,note
one line per pair; in the first line of each sitting write what you used to listen and whether the volume was fixed. Do not edit the answers after the file is committed.
"""


# ----------------------------------------------------------------------------------------------------------------
# Attempt validation, salts and RNG streams (9.3, 9.7, 13.1 item 3, 13.3)
# ----------------------------------------------------------------------------------------------------------------
def validate_attempt(attempt):
    """Validate attempt number (1 or 2). Refuses attempt >= 3 or < 1 (9.7 item 3, UT24)."""
    try:
        att = int(attempt)
    except (TypeError, ValueError):
        raise Refusal(['attempt_limit_exceeded'], {'what': 'attempt must be 1 or 2', 'attempt': attempt}, run_level=True)
    if att not in (1, 2):
        raise Refusal(
            ['attempt_limit_exceeded'],
            {'what': 'at most one follow-up (attempt 2) is permitted; attempt 3 is always refused', 'attempt': att},
            run_level=True,
        )
    return att


def answers_filename(session_name, attempt=1):
    """Attempt-1: answers-<session>.csv; Attempt-2: answers-<session>-attempt2.csv (9.7, 10)."""
    att = validate_attempt(attempt)
    s = str(session_name)
    if att == 2 and not s.endswith('-attempt2'):
        return 'answers-%s-attempt2.csv' % s
    return 'answers-%s.csv' % s


def compute_salt(spec_sha256, selection_sha256, attempt=1, *, dry_run=False):
    """First 32 hex chars of sha256('<prefix>|<spec_sha256>|<selection_sha256>|<attempt>') (9.3, 13.1 item 3)."""
    att = validate_attempt(attempt)
    prefix = DRY_SALT_PREFIX if dry_run else SALT_PREFIX
    msg = '%s|%s|%s|%d' % (prefix, str(spec_sha256), str(selection_sha256), att)
    return hashlib.sha256(msg.encode('ascii')).hexdigest()[:32]


def rng_for(salt, purpose):
    """Section 9.3 RNG stream: default_rng(int.from_bytes(sha256((SALT + '|' + purpose).encode('ascii')).digest()[:8], 'little'))."""
    seed = int.from_bytes(hashlib.sha256(('%s|%s' % (salt, purpose)).encode('ascii')).digest()[:8], 'little')
    return np.random.default_rng(seed)


def pilot_order_rng(spec_sha256):
    """Section 13.3 pilot ordering RNG stream."""
    seed = int.from_bytes(
        hashlib.sha256(('%s|%s|order' % (PILOT_SALT_PREFIX, str(spec_sha256))).encode('ascii')).digest()[:8],
        'little',
    )
    return np.random.default_rng(seed)


def select_b9_indices(salt, n_excerpts):
    """Section 7.3 B9: rng_for(salt, 'b9').permutation(N)[:2]."""
    n = int(n_excerpts)
    if n < 1:
        raise ValueError('n_excerpts must be positive for B9')
    return [int(x) for x in rng_for(salt, 'b9').permutation(n)[:2]]


# ----------------------------------------------------------------------------------------------------------------
# Rule RE and trial list construction (9.1, 9.2, 9.4, B10)
# ----------------------------------------------------------------------------------------------------------------
def _excerpt_prog(ex):
    if 'programme' in ex:
        return int(ex['programme'])
    return int(ex['prog'])


def _excerpt_c_tested(ex, prog_map=None):
    if 'c_tested' in ex:
        return bool(ex['c_tested'])
    p = _excerpt_prog(ex)
    if prog_map is not None and p in prog_map:
        return bool(prog_map[p]['c_tested'])
    raise KeyError('c_tested missing for excerpt %s' % ex.get('id'))


def _excerpt_null_c(ex):
    return bool(ex.get('null_c'))


def extra_te_indices(excerpts, *, prog_map=None):
    """Rule RE (9.1): indices of excerpts that receive an extra T-E trial in addition to their T-C trial."""
    n_sub = sum(1 for e in excerpts if not _excerpt_c_tested(e, prog_map))
    progs = sorted({_excerpt_prog(e) for e in excerpts if _excerpt_c_tested(e, prog_map)})
    byp = {
        p: sorted(
            [i for i, e in enumerate(excerpts) if _excerpt_prog(e) == p],
            key=lambda i: (int(excerpts[i]['rank']), i),
        )
        for p in progs
    }
    out = []
    for p in progs:
        out.extend(byp[p][:K.RE_MIN])
    r = K.RE_MIN
    while n_sub + len(out) < K.E_TARGET and any(r < len(v) for v in byp.values()):
        for p in progs:
            if n_sub + len(out) < K.E_TARGET and r < len(byp[p]):
                out.append(byp[p][r])
        r += 1
    return out


def _order_ok(seq):
    for a, b in zip(seq, seq[1:]):
        if a['kind'] in TEST_KINDS and b['kind'] in TEST_KINDS and a['programme'] == b['programme']:
            return False
    for i in range(len(seq) - 2):
        if seq[i]['kind'] == seq[i + 1]['kind'] == seq[i + 2]['kind']:
            return False
    run = 0
    for row in seq:
        run = run + 1 if row['kind'] in TEST_KINDS else 0
        if run > 6:
            return False
    return True


def _arms_for_trial(kind, is_null, ref_first):
    a_arm = _A_ARM[kind]
    b_arm = a_arm if (kind == 'T-C' and is_null) else _B_ARM[kind]
    return (a_arm, b_arm) if ref_first else (b_arm, a_arm)


def build_trial_list(salt, excerpts, panel_ids=None, *, prog_map=None, max_attempts=ORDER_MAX_ATTEMPTS):
    """Construct the deterministic, balanced trial list of section 9.1-9.4 (matches reference builder_1d.py).
    Returns (trials, attempts_per_sitting) where each trial matches Appendix B trial fields cleanly.
    """
    n = len(excerpts)
    if n < K.N_BUILD_MIN:
        raise LS.BuildCheckFailed('B18', {'what': 'fewer than N_BUILD_MIN excerpts for kit', 'N': n, 'min': K.N_BUILD_MIN})
    pids = list(panel_ids) if panel_ids is not None else [w[1] for w in LPN.PANEL_REGISTERED]
    if len(pids) != 10:
        raise LS.BuildCheckFailed('B10', {'what': 'panel must contain 10 windows', 'got': len(pids)})

    # 1. validity
    rv = rng_for(salt, 'validity')
    perm = [int(x) for x in rv.permutation(n)]
    vfs, vi = perm[:4], perm[4:10]
    pp = [int(x) for x in rv.permutation(10)]
    vfr, vr = pp[:4], pp[4:10]

    # 2. sitting
    xt = set(extra_te_indices(excerpts, prog_map=prog_map))
    rs = rng_for(salt, 'sitting')
    r_draws = rs.random(n)
    order = sorted(range(n), key=lambda i: (_excerpt_prog(excerpts[i]), float(r_draws[i])))
    b = int(rs.integers(0, 2))
    test_rows = []
    m = 0
    u = 0
    for i in order:
        ex = excerpts[i]
        ct = _excerpt_c_tested(ex, prog_map)
        prog = _excerpt_prog(ex)
        is_null = _excerpt_null_c(ex)
        if ct:
            if i in xt:
                s1 = 1 if (b + m) % 2 == 0 else 2
                m += 1
                test_rows.append({
                    'kind': 'T-C', 'excerpt_or_panel_id': ex['id'], 'programme': prog,
                    'sitting': s1, 'null': bool(is_null), '_i': i, '_k_ord': 0,
                })
                test_rows.append({
                    'kind': 'T-E', 'excerpt_or_panel_id': ex['id'], 'programme': prog,
                    'sitting': 3 - s1, 'null': False, '_i': i, '_k_ord': 1,
                })
            else:
                s1 = 1 if (b + u) % 2 == 0 else 2
                u += 1
                test_rows.append({
                    'kind': 'T-C', 'excerpt_or_panel_id': ex['id'], 'programme': prog,
                    'sitting': s1, 'null': bool(is_null), '_i': i, '_k_ord': 0,
                })
        else:
            s1 = 1 if (b + u) % 2 == 0 else 2
            u += 1
            test_rows.append({
                'kind': 'T-E', 'excerpt_or_panel_id': ex['id'], 'programme': prog,
                'sitting': s1, 'null': False, '_i': i, '_k_ord': 1,
            })
    test_rows.sort(key=lambda row: (row['_i'], row['_k_ord']))
    rows = list(test_rows)
    for j, i in enumerate(vfs):
        rows.append({
            'kind': 'VF-S', 'excerpt_or_panel_id': excerpts[i]['id'],
            'programme': _excerpt_prog(excerpts[i]), 'sitting': 1 + (j % 2), 'null': False, '_i': i,
        })
    for j, i in enumerate(vi):
        rows.append({
            'kind': 'VI', 'excerpt_or_panel_id': excerpts[i]['id'],
            'programme': _excerpt_prog(excerpts[i]), 'sitting': 1 + (j % 2), 'null': False, '_i': i,
        })
    for j, p in enumerate(vfr):
        rows.append({
            'kind': 'VF-R', 'excerpt_or_panel_id': pids[p],
            'programme': -1, 'sitting': 1 + (j % 2), 'null': False, '_i': -1,
        })
    for j, p in enumerate(vr):
        rows.append({
            'kind': 'VR', 'excerpt_or_panel_id': pids[p],
            'programme': -1, 'sitting': 1 + (j % 2), 'null': False, '_i': -1,
        })

    # 3. position
    rp = rng_for(salt, 'position')
    strata = {}
    for row in rows:
        key = (row['kind'], row['programme'] if row['kind'] in TEST_KINDS else -1)
        strata.setdefault(key, []).append(row)
    for key in sorted(strata):
        items = strata[key]
        od = rp.permutation(len(items))
        s = int(rp.integers(0, 2))
        for k, idx in enumerate(od):
            items[int(idx)]['ref_first'] = bool((s + k) % 2)

    # 4. order
    ro = rng_for(salt, 'order')
    out = []
    attempts = []
    t_before = 0
    for sit in (1, 2):
        sit_rows = [row for row in rows if row['sitting'] == sit]
        chosen_seq = None
        for att in range(1, int(max_attempts) + 1):
            seq = [sit_rows[int(i)] for i in ro.permutation(len(sit_rows))]
            if _order_ok(seq):
                chosen_seq = seq
                attempts.append(att)
                break
        if chosen_seq is None:
            raise LS.BuildCheckFailed('B10', {
                'what': 'no valid sitting order within max_attempts',
                'sitting': sit,
                'max_attempts': int(max_attempts),
            })
        for pos, row in enumerate(chosen_seq, 1):
            clip1_arm, clip2_arm = _arms_for_trial(row['kind'], row['null'], row['ref_first'])
            base_k = 2 * (t_before + pos - 1)
            out.append({
                'trial': 's%d_%02d' % (sit, pos),
                'sitting': sit,
                'position': pos,
                'kind': row['kind'],
                'excerpt_or_panel_id': row['excerpt_or_panel_id'],
                'programme': row['programme'],
                'clip1_arm': clip1_arm,
                'clip2_arm': clip2_arm,
                'ref_first': bool(row['ref_first']),
                'null': bool(row['null']),
                'clip_serials': [base_k, base_k + 1],
                'dither_redraws': [0, 0],
            })
        t_before += len(chosen_seq)
    return out, attempts


def check_b10_trial_list(trials, excerpts, *, prog_map=None):
    """B10: verify all trial counts, Rule RE, sitting split, VF-S/VI and VF-R/VR disjointness, arms, balance, and order."""
    n = len(excerpts)
    if n < K.N_BUILD_MIN:
        raise LS.BuildCheckFailed('B18', {'what': 'total excerpts below N_BUILD_MIN', 'N': n, 'min': K.N_BUILD_MIN})
    expected_extra = len(extra_te_indices(excerpts, prog_map=prog_map))
    expected_tc = sum(1 for e in excerpts if _excerpt_c_tested(e, prog_map))
    expected_te = (n - expected_tc) + expected_extra
    expected_counts = {'T-C': expected_tc, 'T-E': expected_te, 'VF-S': 4, 'VI': 6, 'VF-R': 4, 'VR': 6}
    by_kind = {k: 0 for k in ALL_KINDS}
    for tr in trials:
        k = tr.get('kind')
        if k not in ALL_KINDS:
            raise LS.BuildCheckFailed('B10', {'what': 'illegal trial kind (no T-E2 permitted)', 'kind': k})
        if tr.get('null') and k != 'T-C':
            raise LS.BuildCheckFailed('B10', {'what': 'null flag allowed only on T-C trials', 'trial': tr.get('trial'), 'kind': k})
        want_arms = _arms_for_trial(k, bool(tr.get('null')), bool(tr.get('ref_first')))
        if (tr.get('clip1_arm'), tr.get('clip2_arm')) != want_arms:
            raise LS.BuildCheckFailed('B10', {
                'what': 'clip1_arm/clip2_arm disagree with trial kind/null/ref_first',
                'trial': tr.get('trial'),
                'got': (tr.get('clip1_arm'), tr.get('clip2_arm')),
                'want': want_arms,
            })
        by_kind[k] += 1
    if by_kind != expected_counts:
        raise LS.BuildCheckFailed('B10', {'what': 'trial kind counts mismatch B10', 'got': by_kind, 'expected': expected_counts})
    if len(trials) != n + expected_extra + 20:
        raise LS.BuildCheckFailed('B10', {'what': 'total trial count mismatch', 'got': len(trials)})

    s1 = [tr for tr in trials if tr['sitting'] == 1]
    s2 = [tr for tr in trials if tr['sitting'] == 2]
    if len(s1) + len(s2) != len(trials):
        raise LS.BuildCheckFailed('B10', {'what': 'illegal sitting number (expected 1 or 2)',
                                          'total': len(trials), 'valid': len(s1) + len(s2)})
    if abs(len(s1) - len(s2)) > 1:
        raise LS.BuildCheckFailed('B10', {'what': 'sittings differ by more than one trial', 'counts': (len(s1), len(s2))})
    for sit_num, sit_rows in ((1, s1), (2, s2)):
        val_rows = [tr for tr in sit_rows if tr['kind'] in VALIDITY_KINDS]
        if len(val_rows) != 10:
            raise LS.BuildCheckFailed('B10', {'what': 'sitting must hold 10 validity trials', 'sitting': sit_num,
                                              'got': len(val_rows)})
        for vk, want_per_sit in (('VF-S', 2), ('VI', 3), ('VF-R', 2), ('VR', 3)):
            got_vk = sum(1 for tr in val_rows if tr['kind'] == vk)
            if got_vk != want_per_sit:
                raise LS.BuildCheckFailed('B10', {'what': 'validity kind split across sittings invalid',
                                                  'sitting': sit_num, 'kind': vk, 'got': got_vk, 'want': want_per_sit})
        if [tr['position'] for tr in sit_rows] != list(range(1, len(sit_rows) + 1)):
            raise LS.BuildCheckFailed('B10', {'what': 'non-sequential positions', 'sitting': sit_num})
        if [tr['trial'] for tr in sit_rows] != ['s%d_%02d' % (sit_num, p) for p in range(1, len(sit_rows) + 1)]:
            raise LS.BuildCheckFailed('B10', {'what': 'trial ids out of order', 'sitting': sit_num})
        if not _order_ok(sit_rows):
            raise LS.BuildCheckFailed('B10', {'what': 'sitting violates ordering constraints', 'sitting': sit_num})

    # Two test trials of one excerpt never in same sitting; VF-S & VI disjoint; VF-R & VR disjoint
    ex_sittings = {}
    for tr in trials:
        if tr['kind'] in TEST_KINDS:
            sits = ex_sittings.setdefault(tr['excerpt_or_panel_id'], set())
            if tr['sitting'] in sits:
                raise LS.BuildCheckFailed('B10', {'what': 'excerpt has two test trials in same sitting',
                                                  'excerpt': tr['excerpt_or_panel_id'], 'sitting': tr['sitting']})
            sits.add(tr['sitting'])
    vfs_ids = {tr['excerpt_or_panel_id'] for tr in trials if tr['kind'] == 'VF-S'}
    vi_ids = {tr['excerpt_or_panel_id'] for tr in trials if tr['kind'] == 'VI'}
    if len(vfs_ids) != 4 or len(vi_ids) != 6 or (vfs_ids & vi_ids):
        raise LS.BuildCheckFailed('B10', {
            'what': 'VF-S and VI excerpts must be 4 and 6 distinct disjoint excerpts',
            'vfs': sorted(vfs_ids), 'vi': sorted(vi_ids), 'overlap': sorted(vfs_ids & vi_ids),
        })
    vfr_ids = {tr['excerpt_or_panel_id'] for tr in trials if tr['kind'] == 'VF-R'}
    vr_ids = {tr['excerpt_or_panel_id'] for tr in trials if tr['kind'] == 'VR'}
    if len(vfr_ids) != 4 or len(vr_ids) != 6 or (vfr_ids & vr_ids):
        raise LS.BuildCheckFailed('B10', {
            'what': 'VF-R and VR panel windows must be 4 and 6 distinct disjoint panel windows',
            'vfr': sorted(vfr_ids), 'vr': sorted(vr_ids),
        })

    # Position balance per stratum
    strata = {}
    for tr in trials:
        key = (tr['kind'], tr['programme'] if tr['kind'] in TEST_KINDS else -1)
        strata.setdefault(key, []).append(bool(tr['ref_first']))
    for key, flags in strata.items():
        n_a = sum(flags)
        n_b = len(flags) - n_a
        if abs(n_a - n_b) > 1 or (key[0] in VALIDITY_KINDS and n_a != n_b):
            raise LS.BuildCheckFailed('B10', {'what': 'ref_first unbalanced in stratum', 'stratum': key,
                                              'a_first': n_a, 'b_first': n_b})

    # Clip serials contiguous 0..2T-1
    serials = [s for tr in trials for s in tr['clip_serials']]
    if serials != list(range(2 * len(trials))):
        raise LS.BuildCheckFailed('B10', {'what': 'clip serials not contiguous 0..2T-1'})
    return True


# ----------------------------------------------------------------------------------------------------------------
# Trial order file & B17 (9.6 step 4, B17)
# ----------------------------------------------------------------------------------------------------------------
def trial_order_rows(trials):
    """Return sorted trial-order rows (ASCII, no arm fields) per 9.6 step 4 and B17."""
    rows = []
    for tr in sorted(trials, key=lambda r: str(r['trial'])):
        rows.append({
            'excerpt_or_panel_id': tr['excerpt_or_panel_id'],
            'kind': tr['kind'],
            'position': int(tr['position']),
            'ref_first': bool(tr['ref_first']),
            'sitting': int(tr['sitting']),
            'trial': str(tr['trial']),
        })
    return rows


def trial_order_bytes(rows):
    """Canonical bytes of trial-order.json: ASCII, sorted keys, indent 1, LF, trailing newline."""
    return contract.dumps_json(list(rows)).encode('ascii')


def trial_order_sha256(trials):
    return contract.sha256_bytes(trial_order_bytes(trial_order_rows(trials)))


def verify_trial_order(key_doc, expected_order_sha256, *, trial_order_path=None):
    """B17: recompute order_sha256 from key_doc['trials'], check against expected and optional file on disk."""
    trials = key_doc.get('trials') if isinstance(key_doc, dict) else None
    if not isinstance(trials, list) or not trials:
        raise LS.BuildCheckFailed('B17', {'what': 'key.json has no trials list'})
    rows = trial_order_rows(trials)
    raw = trial_order_bytes(rows)
    recomputed = contract.sha256_bytes(raw)
    if recomputed != expected_order_sha256:
        raise LS.BuildCheckFailed('B17', {
            'what': 'order_sha256 disagrees with recomputed trial order from key.json',
            'expected': expected_order_sha256,
            'recomputed': recomputed,
        })
    if trial_order_path is not None:
        p = Path(trial_order_path)
        if not p.is_file():
            raise LS.BuildCheckFailed('B17', {'what': 'trial-order file missing', 'path': str(p)})
        disk_raw = p.read_bytes()
        disk_sha = contract.sha256_bytes(disk_raw)
        if disk_sha != expected_order_sha256 or disk_raw != raw:
            raise LS.BuildCheckFailed('B17', {
                'what': 'trial-order file bytes or sha256 disagree with order_sha256',
                'path': str(p),
                'disk_sha256': disk_sha,
                'expected': expected_order_sha256,
            })
        try:
            disk_rows = json.loads(disk_raw.decode('ascii'))
        except (ValueError, UnicodeDecodeError) as e:
            raise LS.BuildCheckFailed('B17', {'what': 'trial-order file is invalid ASCII JSON: %s' % e})
        for row in disk_rows:
            if not isinstance(row, dict) or set(row.keys()) != set(TRIAL_ORDER_KEYS) or (set(row.keys()) & FORBIDDEN_TRIAL_ORDER_KEYS):
                raise LS.BuildCheckFailed('B17', {'what': 'trial-order row contains unexpected or arm key', 'row': row})
    return recomputed


# ----------------------------------------------------------------------------------------------------------------
# Custody, anti-leak, B16(c), attempt 2/3, answers guard (9.6, 9.7, B16, B17, UT17, UT24)
# ----------------------------------------------------------------------------------------------------------------
def _git_ro(repo_root, *args):
    try:
        return subprocess.run(
            ['git', '-C', str(repo_root), '-c', 'core.quotepath=off'] + list(args),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
    except OSError as e:
        raise LS.BuildCheckFailed('B16', {'what': 'git unavailable', 'error': str(e)})


def _rel(root, path):
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()


def _check_custody_no_forbidden_hashes(custody_doc, path_desc='custody.json'):
    def _walk(obj, prefix=''):
        if isinstance(obj, dict):
            for k, v in obj.items():
                ks = str(k)
                kl = ks.lower()
                if kl in FORBIDDEN_CUSTODY_ARM_KEYS or _FORBIDDEN_CUSTODY_RE.match(kl):
                    if kl not in ('spec_sha256', 'selection_sha256', 'render_log_sha256', 'order_sha256',
                                  'key_sha256', 'answers_sha256', 'prior_selection_sha256'):
                        raise LS.BuildCheckFailed('B17', {
                            'what': 'forbidden arm or decode hash in %s' % path_desc,
                            'key': prefix + ks,
                        })
                _walk(v, prefix + ks + '.')
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                _walk(item, prefix + '[%d].' % idx)
    _walk(custody_doc)


def check_no_unsealed_artifacts_in_head(repo_root, *, allow_published_attempt1=False):
    """UT17 / 9.7: key.json and selection.json must never be tracked under results/listen/ before VALID scoring."""
    r = _git_ro(repo_root, 'ls-tree', '-r', '--name-only', 'HEAD', '--', K.M1_REL + '/results/listen')
    if r.returncode != 0:
        return True
    tracked = [ln.strip() for ln in r.stdout.decode('utf-8', 'replace').splitlines() if ln.strip()]
    if allow_published_attempt1:
        forbidden = {'key-attempt2.json', 'selection-attempt2.json'}
    else:
        forbidden = {'key.json', 'selection.json', 'key-attempt2.json', 'selection-attempt2.json'}
    bad = [p for p in tracked if Path(p).name in forbidden]
    if bad:
        raise LS.BuildCheckFailed('B17', {
            'what': 'unsealed key.json or selection.json tracked in HEAD before allowed publication',
            'paths': bad,
        })
    return True


def check_no_answers_exist(repo_root, session_name, *, answers_path=None, attempt=1):
    """9.6 step 9: no rebuild after an answers file exists at HEAD or in the working tree."""
    root = Path(repo_root).resolve()
    if answers_path is not None:
        candidates = [Path(answers_path)]
    else:
        candidates = [root / DEFAULT_ANSWERS_DIR_REL / answers_filename(session_name, attempt=attempt)]
    gv = LI.GitView(root)
    for p in candidates:
        if p.is_file():
            raise Refusal(['answers_already_exist'], {
                'what': 'cannot rebuild after answers file exists on disk (9.6 step 9)',
                'path': str(p),
            }, run_level=True)
        try:
            rel = _rel(root, p)
        except ValueError:
            rel = None
        if rel is not None:
            r = _git_ro(root, 'rev-parse', '--verify', '-q', 'HEAD')
            if r.returncode == 0 and gv.in_head(rel):
                raise Refusal(['answers_already_exist'], {
                    'what': 'cannot rebuild after answers file is committed in HEAD (9.6 step 9)',
                    'path': rel,
                }, run_level=True)
    return True


def _load_committed_custody(repo_root, custody_path, *, git=None):
    root = Path(repo_root).resolve()
    custody_p = Path(custody_path).resolve()
    try:
        custody_rel = custody_p.relative_to(root).as_posix()
    except ValueError:
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json must reside inside repository', 'path': str(custody_p)})
    gv = git or LI.GitView(root)
    if not custody_p.is_file():
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json missing', 'path': custody_rel})
    if not gv.in_head(custody_rel):
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json is not committed at HEAD', 'path': custody_rel})
    if not gv.same_as_head(custody_rel):
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json differs from HEAD (uncommitted edit)', 'path': custody_rel})
    try:
        doc = json.loads(gv.blob(custody_rel).decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise LS.BuildCheckFailed('B16', {'what': 'committed custody.json is invalid JSON', 'path': custody_rel})
    if not isinstance(doc, dict):
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json must be a JSON object', 'path': custody_rel})
    _check_custody_no_forbidden_hashes(doc, custody_rel)
    return doc, custody_rel


def _validate_follow_up_fields(custody_doc):
    reason = custody_doc.get('follow_up_reason')
    if isinstance(reason, dict):
        reason_text = str(reason.get('reason', '')).strip()
        owner_dec = custody_doc.get('follow_up_owner_decision') or reason.get('owner_decision')
    else:
        reason_text = '' if reason is None else str(reason).strip()
        owner_dec = custody_doc.get('follow_up_owner_decision')
    if not reason_text:
        raise Refusal(['missing_follow_up_reason'], {
            'what': 'attempt 2 requires non-empty follow_up_reason committed in custody.json (9.7 item 3)',
        }, run_level=True)

    prior_status = str(custody_doc.get('prior_status', '')).upper()
    failed_gate = bool(custody_doc.get('failed_validity_gate', False))
    discard_why = str(custody_doc.get('discard_reason', '')).lower()
    if failed_gate or (prior_status == 'DISCARD' and any(tok in discard_why for tok in ('g1', 'g2', 'g3', 'gate', 'validity'))):
        if not owner_dec or not str(owner_dec).strip():
            raise Refusal(['missing_owner_decision_for_gate_discard'], {
                'what': 'attempt 2 after failed validity gate DISCARD requires explicit owner_decision committed in custody.json (9.7 item 3)',
            }, run_level=True)
    return reason_text, owner_dec


def check_attempt2_custody(repo_root, custody_path, *, git=None, prior_selection_path=None):
    """9.7 / UT24: validate committed custody.json and verify prior attempt-1 selection.json for exclusions."""
    doc, custody_rel = _load_committed_custody(repo_root, custody_path, git=git)
    _validate_follow_up_fields(doc)
    prior_status = str(doc.get('prior_status', '')).upper()
    check_no_unsealed_artifacts_in_head(repo_root, allow_published_attempt1=(prior_status == 'VALID'))

    attempts_meta = doc.get('attempts') if isinstance(doc.get('attempts'), dict) else {}
    att1_meta = attempts_meta.get('1') if isinstance(attempts_meta.get('1'), dict) else {}
    expected_prior_sel_sha = (
        doc.get('prior_selection_sha256')
        or att1_meta.get('selection_sha256')
        or doc.get('selection_sha256')
    )
    if not expected_prior_sel_sha or not isinstance(expected_prior_sel_sha, str):
        raise LS.BuildCheckFailed('B16', {
            'what': 'committed custody.json lacks attempt-1 selection_sha256',
            'path': custody_rel,
        })
    if prior_selection_path is None:
        raise Refusal(['prior_selection_missing'], {
            'what': 'attempt 2 requires --prior-selection path to attempt-1 selection.json (9.7 item 4)',
        }, run_level=True)
    ps_p = Path(prior_selection_path)
    if not ps_p.is_file():
        raise Refusal(['prior_selection_missing'], {'path': str(ps_p)}, run_level=True)
    ps_raw = ps_p.read_bytes()
    ps_sha = contract.sha256_bytes(ps_raw)
    if ps_sha != expected_prior_sel_sha:
        raise LS.BuildCheckFailed('B16', {
            'what': 'prior attempt-1 selection.json sha256 disagrees with committed custody.json',
            'expected': expected_prior_sel_sha, 'got': ps_sha,
        })
    try:
        prior_sel = json.loads(ps_raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as e:
        raise Refusal(['prior_selection_malformed'], {'error': str(e), 'path': str(ps_p)}, run_level=True)
    return doc, prior_sel


def extract_attempt1_exclusions(prior_selection_doc):
    """9.7 item 4: from attempt-1 selection.json, return per-programme sets:
      exact: every chosen, pool, and replaced_c0 window of attempt 1
      chosen: final chosen windows and any pre-replacement chosen windows (`replaced_c0`), whose MIN_SEP neighbours are excluded.
    """
    out = {}
    for p in prior_selection_doc.get('programmes', []):
        key = (p['block_id'], int(p['frequency_khz']), p['start_utc'])
        ent = out.setdefault(key, {'exact': set(), 'chosen': set()})
        for pw in p.get('pool', []):
            ent['exact'].add(int(pw['c0']))
    for ex in prior_selection_doc.get('excerpts', []):
        key = (ex['block_id'], int(ex['frequency_khz']), ex['start_utc'])
        ent = out.setdefault(key, {'exact': set(), 'chosen': set()})
        c0 = int(ex['c0'])
        ent['exact'].add(c0)
        ent['chosen'].add(c0)
        if ex.get('replaced_c0') is not None:
            rc0 = int(ex['replaced_c0'])
            ent['exact'].add(rc0)
            ent['chosen'].add(rc0)
    return out


def check_b16_kit_custody(repo_root, work_dir, custody_path, *, git=None, listen_manifest_path=None, attempt=1):
    """B16 parts (a), (b), (c), (d) and UT17 checks at start of phase kit."""
    att = validate_attempt(attempt)
    root = Path(repo_root).resolve()
    work = Path(work_dir)
    internal = work / '_internal'
    gv = git or LI.GitView(root)

    b16 = LP.check_b16_start(root, git=gv, listen_manifest_path=listen_manifest_path)
    custody_doc, custody_rel = _load_committed_custody(root, custody_path, git=gv)

    try:
        cust_att = int(custody_doc.get('attempt', 1))
    except (TypeError, ValueError):
        cust_att = None
    if cust_att != att:
        raise LS.BuildCheckFailed('B16', {
            'what': 'custody.json attempt disagrees with --attempt',
            'custody_attempt': custody_doc.get('attempt', 1),
            'attempt': att,
        })

    prior_status = str(custody_doc.get('prior_status', '')).upper()
    check_no_unsealed_artifacts_in_head(root, allow_published_attempt1=(att == 2 and prior_status == 'VALID'))

    if att == 2:
        _validate_follow_up_fields(custody_doc)

    # Verify work/_internal/selection.json and render_log.json exist and match committed custody.json
    sel_p = internal / 'selection.json'
    rlog_p = internal / 'render_log.json'
    if not sel_p.is_file() or not rlog_p.is_file():
        raise LS.BuildCheckFailed('B16', {
            'what': 'selection.json or render_log.json missing in work/_internal/',
            'work': str(work),
        })
    sel_raw = sel_p.read_bytes()
    rlog_raw = rlog_p.read_bytes()
    sel_sha = contract.sha256_bytes(sel_raw)
    rlog_sha = contract.sha256_bytes(rlog_raw)

    if custody_doc.get('selection_sha256') != sel_sha:
        raise LS.BuildCheckFailed('B16', {
            'what': 'selection.json sha256 disagrees with committed custody.json',
            'custody': custody_doc.get('selection_sha256'),
            'work': sel_sha,
        })
    if custody_doc.get('render_log_sha256') != rlog_sha:
        raise LS.BuildCheckFailed('B16', {
            'what': 'render_log.json sha256 disagrees with committed custody.json',
            'custody': custody_doc.get('render_log_sha256'),
            'work': rlog_sha,
        })
    try:
        sel_doc = json.loads(sel_raw.decode('utf-8'))
        render_log = json.loads(rlog_raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as e:
        raise LS.BuildCheckFailed('B16', {'what': 'malformed selection.json or render_log.json: %s' % e})

    head_spec_sha = LI.listen_spec_sha256(gv, root)
    if custody_doc.get('spec_sha256') != head_spec_sha or sel_doc.get('spec_sha256') != head_spec_sha:
        raise LS.BuildCheckFailed('B16', {
            'what': 'spec_sha256 mismatch across spec, selection.json and custody.json',
            'head_spec': head_spec_sha,
            'custody_spec': custody_doc.get('spec_sha256'),
            'selection_spec': sel_doc.get('spec_sha256'),
        })

    LP.check_b16_render_log(b16, render_log)

    # B16 part (c): both initial and latest commits of custody.json follow Amendment 1 commit
    r_ca = _git_ro(root, 'log', '--first-parent', '--diff-filter=A', '--format=%H', '--', custody_rel)
    ca_lines = [ln.strip() for ln in r_ca.stdout.decode('ascii', 'replace').splitlines() if ln.strip()]
    r_cc = _git_ro(root, 'log', '-n', '1', '--first-parent', '--format=%H', '--', custody_rel)
    cc_lines = [ln.strip() for ln in r_cc.stdout.decode('ascii', 'replace').splitlines() if ln.strip()]
    if r_cc.returncode != 0 or not cc_lines or r_ca.returncode != 0 or not ca_lines:
        raise LS.BuildCheckFailed('B16', {'what': 'custody.json commit not found in first-parent history', 'path': custody_rel})
    custody_add_commit = ca_lines[-1]
    custody_commit = cc_lines[0]
    if b16.has_amendment:
        for which_c, c_hash in (('add_commit', custody_add_commit), ('latest_commit', custody_commit)):
            r_ac = _git_ro(root, 'merge-base', '--is-ancestor', b16.amendment_commit, c_hash)
            if c_hash == b16.amendment_commit or r_ac.returncode != 0:
                raise LS.BuildCheckFailed('B16', {
                    'what': 'custody.json commit does not follow Amendment 1 commit (B16 part c)',
                    'which': which_c,
                    'amendment_commit': b16.amendment_commit,
                    'custody_commit': c_hash,
                })

    return {
        'b16': b16,
        'custody_doc': custody_doc,
        'custody_rel': custody_rel,
        'custody_commit': custody_commit,
        'selection_doc': sel_doc,
        'selection_sha256': sel_sha,
        'render_log': render_log,
        'render_log_sha256': rlog_sha,
        'spec_sha256': head_spec_sha,
    }


# ----------------------------------------------------------------------------------------------------------------
# Owner sheet (Appendix A) and Answers CSV template (section 10)
# ----------------------------------------------------------------------------------------------------------------
def owner_sheet_text(session_name, sitting_counts, *, pilot=False, answers_filename=None):
    """Exact Appendix A owner instructions (ASCII LF, never inside any kit zip)."""
    ans = answers_filename or ('answers-pilot.csv' if pilot else 'answers-%s.csv' % session_name)
    if pilot:
        sittings_desc = '1 sitting of %d pairs (pilot)' % int(sitting_counts[0])
        typical = str(int(sitting_counts[0]))
        header = (
            'M1 LISTENING PILOT KIT\n'
            'Files: pilot.zip, %s\n'
            % ans
        )
    else:
        s1, s2 = int(sitting_counts[0]), int(sitting_counts[1])
        sittings_desc = '2 sittings (%d pairs in sitting 1, %d pairs in sitting 2)' % (s1, s2)
        typical = '%d to %d' % (min(s1, s2), max(s1, s2)) if s1 != s2 else str(s1)
        header = (
            'M1 LISTENING SESSION KIT (%s)\n'
            'Files: sitting1.zip (%d pairs), sitting2.zip (%d pairs), %s\n'
            % (session_name, s1, s2, ans)
        )
    body = _OWNER_SHEET_BODY.format(
        sittings_desc=sittings_desc,
        typical_per_sitting=typical,
        answers_file=ans,
    )
    return header + '\n' + body


def answers_template_csv(trials):
    """Section 10 blank CSV template (UTF-8 / ASCII, LF, exact header trial,sitting,answer,saved_utc,note)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['trial', 'sitting', 'answer', 'saved_utc', 'note'])
    for tr in sorted(trials, key=lambda r: (int(r['sitting']), int(r['position']))):
        w.writerow([tr['trial'], int(tr['sitting']), '', '', ''])
    return buf.getvalue()


# ----------------------------------------------------------------------------------------------------------------
# B9 post-SALT estimator check and panel clip loading
# ----------------------------------------------------------------------------------------------------------------
def _load_b9_span_units(out_root, block_id, frequency_khz, lo, hi):
    upath = Path(out_root) / str(block_id) / ('units_%d.npz' % int(frequency_khz))
    if not upath.is_file():
        raise LS.BuildCheckFailed('B9', {'what': 'units npz missing for B9 check', 'path': str(upath)})
    with np.load(upath, allow_pickle=False) as uz:
        u_c = uz['counters'].astype(np.int64)
        u_p = uz['phases'].astype(np.uint8)
        u_du = uz['du'].astype(np.uint8)
        u_held = uz['held'].astype(bool)
    mask = u_held & (u_c >= int(lo)) & (u_c <= int(hi))
    sel = np.flatnonzero(mask)
    if sel.size == 0:
        raise LS.BuildCheckFailed('B9', {'what': 'no held units in B9 context window', 'block': block_id,
                                         'khz': int(frequency_khz), 'lo': int(lo), 'hi': int(hi)})
    by_cp = {}
    cset = set()
    for idx in sel:
        c = int(u_c[idx])
        p = int(u_p[idx])
        by_cp[(c, p)] = u_du[idx]
        cset.add(c)
    counters = np.array(sorted(cset), dtype=np.int64)
    du3 = np.zeros((counters.size, 3, 716), dtype=np.uint8)
    present = np.zeros((counters.size, 3), dtype=bool)
    for i, c in enumerate(counters.tolist()):
        for p in (0, 1, 2):
            if (c, p) in by_cp:
                du3[i, p] = by_cp[(c, p)]
                present[i, p] = True
    return counters, du3, present


def run_b9_check(repo_root, out_root, selection_doc, clips_dir, indices, *, pins_report=None,
                 driver_python=None, allow_unpinned_wrapper=False, b9_checker=None, estimator_fn=None):
    """B9: check +-5 context E render equals span E cut for the 2 excerpts chosen by rng_for(salt, 'b9')."""
    excerpts = selection_doc['excerpts']
    checked = []
    for idx in indices:
        ex = excerpts[int(idx)]
        prog_idx = int(ex['programme'])
        c0 = int(ex['c0'])
        c_origin = int(ex['c_origin'])
        cpath = Path(clips_dir) / ('p%02d_c%d.npz' % (prog_idx, c0))
        if not cpath.is_file():
            raise LS.BuildCheckFailed('B9', {'what': 'cut clip npz missing for B9', 'path': str(cpath)})
        with np.load(cpath, allow_pickle=False) as cz:
            e_raw = np.array(cz['e_raw'], dtype=np.int16)
            stored_sha = bytes(cz['b9_e_raw_sha256'][0]).decode('ascii')
        got_sha = contract.sha256_bytes(e_raw.tobytes())
        if got_sha != stored_sha:
            raise LS.BuildCheckFailed('B9', {
                'what': 'e_raw sha256 differs from b9_e_raw_sha256 saved during render',
                'excerpt': ex['id'], 'expected': stored_sha, 'got': got_sha,
            })
        if b9_checker is not None:
            b9_checker(ex, e_raw)
        else:
            lo = max(c_origin, c0 - 5)
            hi = c0 + K.WG + 5 - 1
            counters, du3, present = _load_b9_span_units(out_root, ex['block_id'], ex['frequency_khz'], lo, hi)
            LR.check_b9_window(
                repo_root, counters, du3, present, c_origin, c0, e_raw,
                pins_report=pins_report, driver_python=driver_python,
                allow_unpinned_wrapper=allow_unpinned_wrapper, estimator_fn=estimator_fn,
            )
        checked.append(ex['id'])
    return checked


# ----------------------------------------------------------------------------------------------------------------
# Session kit builder (6.9 steps 6-7, 9.5, 9.6, 9.7, B2-B5, B9-B12, B16-B17, UT10, UT16, UT17, UT24)
# ----------------------------------------------------------------------------------------------------------------
def _scalar_or_none(arr_val):
    v = float(arr_val)
    return None if np.isnan(v) else v


def _load_excerpt_clip_bundle(clips_dir, prog_idx, c0):
    p = Path(clips_dir) / ('p%02d_c%d.npz' % (int(prog_idx), int(c0)))
    if not p.is_file():
        raise FileNotFoundError('missing excerpt clip file: %s' % p)
    with np.load(p, allow_pickle=False) as z:
        out = {
            'S': np.array(z['s'], dtype=np.int16),
            'C': np.array(z['c'], dtype=np.int16),
            'E': np.array(z['e'], dtype=np.int16),
            'FLOOR(S)': np.array(z['floor_s'], dtype=np.int16),
            'e_gain': float(z['lr1_gain'][0]),
            'l_s_db': _scalar_or_none(z['lr1_l_s_db'][0]),
            'l_e_db': _scalar_or_none(z['lr1_l_e_db'][0]),
        }
    return out


def _key_excerpts(selection_doc, clip_bundles):
    ct_by_prog = {int(p['index']): bool(p['c_tested']) for p in selection_doc.get('programmes', [])}
    out = []
    for ex in selection_doc['excerpts']:
        b = clip_bundles[ex['id']]
        row = {
            'id': ex['id'],
            'block_id': ex['block_id'],
            'frequency_khz': int(ex['frequency_khz']),
            'programme_index': int(ex['programme']),
            'programme_start_utc': ex['start_utc'],
            'c0': int(ex['c0']),
            'c_origin': int(ex['c_origin']),
            'statuses': list(ex['statuses']),
            'gap_words': int(ex['gap_words']),
            'fill_slots': int(ex['fill_slots']),
            'fill_m8lo': int(ex['fill_m8lo']),
            'solved_slots': dict(ex['solved_slots']),
            'eligible_slots': dict(ex['eligible_slots']),
            'm8lo_removed_fill': int(ex['m8lo_removed_fill']),
            'm8lo_removed_solved': dict(ex['m8lo_removed_solved']),
            'padded_groups': int(ex['padded_groups']),
            'mixed_receiver': int(ex['mixed_receiver']),
            'other_e8_f7': int(ex['other_e8_f7']),
            'rank': int(ex['rank']),
            'flo_index': int(ex['flo_index']),
            'replaced_for': ex.get('replaced_c0'),
            'c_tested': ct_by_prog[int(ex['programme'])],
            'null_c': ex.get('null_c'),
            'e_gain': b['e_gain'],
            'l_s_db': b['l_s_db'],
            'l_e_db': b['l_e_db'],
        }
        out.append(row)
    return out


def build_session_kit(repo_root, work_dir, custody_path, *, session_name='m1', attempt=1, dry_run=False,
                      out_root=None, listen_manifest_path=None, trial_order_path=None,
                      panel_clips_fn=None, decoder_fn=None, estimator_fn=None, b9_checker=None,
                      allow_unpinned_wrapper=False, driver_python=None, solver_python=None, probe_fn=None,
                      free_bytes_fn=None, skip_b9=False, max_attempts=ORDER_MAX_ATTEMPTS):
    """Execute phase `kit` (6.9 steps 6-7): B16, pins, SALT, trials, B10, B9, B5/dither/WAV, zips, B12, key & custody."""
    att = validate_attempt(attempt)
    root = Path(repo_root).resolve()
    work = Path(work_dir)
    custody_p = Path(custody_path)

    LP.check_no_tracked_audio(root)
    LP.check_free_space(work, free_bytes_fn=free_bytes_fn)
    check_no_answers_exist(root, session_name, attempt=att)
    LP.refuse_if_tracked_path(work / 'kit' / 'sitting1.zip', root)
    LP.refuse_if_tracked_path(work / 'kit' / 's1_01_1.wav', root)
    if trial_order_path is None:
        to_repo_path = (work / '_internal' / 'trial-order.json') if dry_run else (root / DEFAULT_TRIAL_ORDER_REL)
    else:
        to_repo_path = Path(trial_order_path)

    pins_rep = LP.verify_all_pins(
        root, require_wrapper_pin=not allow_unpinned_wrapper,
        driver_python=driver_python, solver_python=solver_python, probe_fn=probe_fn,
    )
    cust_info = check_b16_kit_custody(
        root, work, custody_p, listen_manifest_path=listen_manifest_path, attempt=att,
    )
    sel_doc = cust_info['selection_doc']
    spec_sha = cust_info['spec_sha256']
    sel_sha = cust_info['selection_sha256']
    salt = compute_salt(spec_sha, sel_sha, attempt=att, dry_run=dry_run)

    excerpts = sel_doc['excerpts']
    prog_map = {int(p['index']): p for p in sel_doc.get('programmes', [])}

    # Panel list: 5.1 for attempt 1, 5.3 for attempt 2
    panel_which = 'attempt2' if att == 2 else 'registered'
    panel_list_ver = '5.3' if att == 2 else '5.1'
    panel_fresh = LPN.ATTEMPT2_PANEL_FRESH if att == 2 else 10
    if panel_clips_fn is not None:
        panel_rows = panel_clips_fn(root, panel_which)
    else:
        panel_rows = LPN.render_panel_clips(root, which=panel_which, decoder_fn=decoder_fn)
    panel_ids = [r['id'] for r in panel_rows]
    panel_by_id = {r['id']: r for r in panel_rows}

    trials, attempts_per_sitting = build_trial_list(
        salt, excerpts, panel_ids=panel_ids, prog_map=prog_map, max_attempts=max_attempts,
    )
    check_b10_trial_list(trials, excerpts, prog_map=prog_map)

    clips_dir = work / '_internal' / 'clips'
    b9_indices = select_b9_indices(salt, len(excerpts))
    if not skip_b9:
        if out_root is None and b9_checker is None:
            raise LS.BuildCheckFailed('B9', {'what': '--out-root is required to run B9 check'})
        b9_checked = run_b9_check(
            root, out_root, sel_doc, clips_dir, b9_indices,
            pins_report=pins_rep, driver_python=driver_python,
            allow_unpinned_wrapper=allow_unpinned_wrapper, b9_checker=b9_checker,
            estimator_fn=estimator_fn,
        )
    else:
        b9_checked = []

    clip_bundles = {}
    for ex in excerpts:
        clip_bundles[ex['id']] = _load_excerpt_clip_bundle(clips_dir, ex['programme'], ex['c0'])

    # Pre-dither B5 rail checks across every clip entering any trial
    for tr in trials:
        eid = tr['excerpt_or_panel_id']
        for side_idx, arm in enumerate((tr['clip1_arm'], tr['clip2_arm'])):
            if tr['kind'] in TEST_KINDS or tr['kind'] in ('VF-S', 'VI'):
                pcm = clip_bundles[eid][arm]
            else:
                pr = panel_by_id[eid]
                arm_key = {'REF': 'ref', 'FLOOR(R)': 'floor_r', 'S_dev': 'sdev'}[arm]
                pcm = pr[arm_key]
            if LA.has_rail(pcm):
                raise LS.BuildCheckFailed('B5', {
                    'what': 'pre-dither rail sample in clip',
                    'trial': tr['trial'], 'id': eid, 'arm': arm,
                })

    # Stage WAVs & zips in temp dir inside work/_internal first; commit outputs only when all checks pass
    internal = work / '_internal'
    internal.mkdir(parents=True, exist_ok=True)
    kit_dir = work / 'kit'
    sitting_entries = {1: [], 2: []}
    redraw_count = 0
    for tr in trials:
        sit = int(tr['sitting'])
        eid = tr['excerpt_or_panel_id']
        redraws = [0, 0]
        for side_idx, (arm, serial) in enumerate(zip((tr['clip1_arm'], tr['clip2_arm']), tr['clip_serials'])):
            if tr['kind'] in TEST_KINDS or tr['kind'] in ('VF-S', 'VI'):
                pcm = clip_bundles[eid][arm]
            else:
                pr = panel_by_id[eid]
                arm_key = {'REF': 'ref', 'FLOOR(R)': 'floor_r', 'S_dev': 'sdev'}[arm]
                pcm = pr[arm_key]
            dres = LA.fade_and_dither(pcm, serial, seed=K.SEED)
            redraws[side_idx] = dres.dither_r
            if dres.dither_r > 0:
                redraw_count += 1
            cname = '%s_%d.wav' % (tr['trial'], side_idx + 1)
            sitting_entries[sit].append((cname, LA.wav_bytes(dres.audio, check_length=True, check_rail=True)))
        tr['dither_redraws'] = redraws

    with tempfile.TemporaryDirectory(dir=str(internal)) as td:
        td_p = Path(td)
        z1_tmp = td_p / 'sitting1.zip'
        z2_tmp = td_p / 'sitting2.zip'
        LA.write_kit_zip(z1_tmp, sitting_entries[1], name_re=LA.CLIP_NAME_RE)
        LA.write_kit_zip(z2_tmp, sitting_entries[2], name_re=LA.CLIP_NAME_RE)
        z1_check = LA.check_kit_zip(z1_tmp, expected_names=[n for n, _ in sitting_entries[1]], name_re=LA.CLIP_NAME_RE)
        z2_check = LA.check_kit_zip(z2_tmp, expected_names=[n for n, _ in sitting_entries[2]], name_re=LA.CLIP_NAME_RE)

        to_rows = trial_order_rows(trials)
        to_bytes = trial_order_bytes(to_rows)
        order_sha = contract.sha256_bytes(to_bytes)

        key_doc = {
            'session': session_name,
            'salt': salt,
            'seed': K.SEED,
            'attempt': att,
            'dry_run': bool(dry_run),
            'panel_list': panel_list_ver,
            'panel_fresh': panel_fresh,
            'spec_sha256': spec_sha,
            'selection_sha256': sel_sha,
            'order_sha256': order_sha,
            'replay_report_sha256': {
                '%s/%d' % (ex['block_id'], int(ex['frequency_khz'])):
                sel_doc['replay_sha256'][ex['block_id']]['report.json']
                for ex in excerpts
                if ex['block_id'] in sel_doc.get('replay_sha256', {})
            },
            'replay_sha256': sel_doc.get('replay_sha256', {}),
            'pins': dict(pins_rep.pins),
            'pins_digest': pins_rep.pins_digest,
            'interpreters': {
                role: {'version': info.get('version'), 'executable': info.get('executable')}
                for role, info in pins_rep.interpreters.items()
            },
            'policy': {
                'shipped': True,
                'config': 'Config() gate v3 role1_gain auto',
                'm8_rule': True,
                'wrapper_sha256': pins_rep.wrapper_sha256,
                'v3_model_sha256': pins_rep.pins.get(LP.V3_MODEL_REL),
                'solver_wall_s': sel_doc.get('solver_wall_s'),
            },
            'excerpts': _key_excerpts(sel_doc, clip_bundles),
            'panel': [
                {
                    'id': pr['id'],
                    'source': pr['source'],
                    'source_sha256': pr['source_sha256'],
                    'start_group': int(pr['start_group']),
                    'q_r': float(pr['q_r']),
                    'panel_index': int(pr['index']),
                    'heard_before': bool(pr['heard_before']),
                }
                for pr in panel_rows
            ],
            'trials': trials,
        }
        verify_trial_order(key_doc, order_sha)
        key_bytes = contract.dumps_json(key_doc).encode('ascii')
        key_sha = contract.sha256_bytes(key_bytes)

        # Build updated custody.json (preserving follow_up_reason, rebuilds, attempts, etc.)
        new_custody = dict(cust_info['custody_doc'])
        new_custody.update({
            'session': session_name,
            'attempt': att,
            'spec_sha256': spec_sha,
            'selection_sha256': sel_sha,
            'render_log_sha256': cust_info['render_log_sha256'],
            'order_sha256': order_sha,
            'key_sha256': key_sha,
            'kit_zips': {
                'sitting1.zip': z1_check['sha256'],
                'sitting2.zip': z2_check['sha256'],
            },
            'panel_list': panel_list_ver,
            'panel_fresh': panel_fresh,
        })
        if att == 2:
            new_custody['panel_label'] = LPN.ATTEMPT2_LABEL
        _check_custody_no_forbidden_hashes(new_custody, 'updated custody.json')
        custody_bytes = contract.dumps_json(new_custody).encode('ascii')

        # Write all final deliverables cleanly
        kit_dir.mkdir(parents=True, exist_ok=True)
        (kit_dir / 'sitting1.zip').write_bytes(z1_tmp.read_bytes())
        (kit_dir / 'sitting2.zip').write_bytes(z2_tmp.read_bytes())
        ans_file = answers_filename(session_name, attempt=att)
        sheet_txt = owner_sheet_text(
            session_name, (len(sitting_entries[1]), len(sitting_entries[2])), pilot=False,
            answers_filename=ans_file,
        )
        ans_csv = answers_template_csv(trials)
        (kit_dir / 'owner-sheet.txt').write_text(sheet_txt, encoding='ascii')
        ans_name = ans_file[:-4] + '-template.csv'
        (kit_dir / ans_name).write_text(ans_csv, encoding='ascii')

        key_path = internal / 'key.json'
        key_path.write_bytes(key_bytes)
        to_internal_path = internal / 'trial-order.json'
        to_internal_path.write_bytes(to_bytes)
        if to_repo_path.resolve() != to_internal_path.resolve():
            to_repo_path.parent.mkdir(parents=True, exist_ok=True)
            to_repo_path.write_bytes(to_bytes)
        custody_p.write_bytes(custody_bytes)

    # B11 & B17 final on-disk verification
    if contract.sha256_file(key_path) != key_sha:
        raise LS.BuildCheckFailed('B11', {'what': 'key.json digest mismatch on disk'})
    verify_trial_order(json.loads(key_path.read_text(encoding='ascii')), order_sha, trial_order_path=to_repo_path)

    return {
        'session': session_name,
        'attempt': att,
        'dry_run': bool(dry_run),
        'salt': salt,
        'spec_sha256': spec_sha,
        'selection_sha256': sel_sha,
        'order_sha256': order_sha,
        'key_sha256': key_sha,
        'key_path': str(key_path),
        'trial_order_path': str(to_repo_path),
        'custody_path': str(custody_p),
        'sitting1_zip': str(kit_dir / 'sitting1.zip'),
        'sitting2_zip': str(kit_dir / 'sitting2.zip'),
        'sitting1_sha256': z1_check['sha256'],
        'sitting2_sha256': z2_check['sha256'],
        'owner_sheet': str(kit_dir / 'owner-sheet.txt'),
        'answers_template': str(kit_dir / ans_name),
        'trials': len(trials),
        'sitting_counts': (len(sitting_entries[1]), len(sitting_entries[2])),
        'order_attempts': attempts_per_sitting,
        'b9_checked': b9_checked,
        'dither_redraws': redraw_count,
    }


# ----------------------------------------------------------------------------------------------------------------
# Pilot kit (13.3: 24 trials, 1 sitting, zero registered data)
# ----------------------------------------------------------------------------------------------------------------
def _pilot_order_ok(seq):
    for i in range(len(seq) - 2):
        if seq[i]['kind'] == seq[i + 1]['kind'] == seq[i + 2]['kind']:
            return False
    return True


def build_pilot_trial_list(spec_sha256, *, max_attempts=ORDER_MAX_ATTEMPTS):
    """Section 13.3: 24 pilot trials (PF-R 6, PF-S 6 on pp00..pp05; PR 6, PI 6 on pp06..pp11),
    ref_first iff panel_index is even, sha256-seeded permutation with no 3 consecutive same kind."""
    rows = []
    for k in range(6):
        wid = LPN.PANEL_PILOT[k][1]
        rows.append({'kind': 'PF-R', 'panel_id': wid, 'panel_index': k, 'ref_first': (k % 2 == 0)})
    for k in range(6):
        wid = LPN.PANEL_PILOT[k][1]
        rows.append({'kind': 'PF-S', 'panel_id': wid, 'panel_index': k, 'ref_first': (k % 2 == 0)})
    for k in range(6, 12):
        wid = LPN.PANEL_PILOT[k][1]
        rows.append({'kind': 'PR', 'panel_id': wid, 'panel_index': k, 'ref_first': (k % 2 == 0)})
    for k in range(6, 12):
        wid = LPN.PANEL_PILOT[k][1]
        rows.append({'kind': 'PI', 'panel_id': wid, 'panel_index': k, 'ref_first': (k % 2 == 0)})

    rng = pilot_order_rng(spec_sha256)
    chosen = None
    attempts = 0
    for att in range(1, int(max_attempts) + 1):
        seq = [rows[int(i)] for i in rng.permutation(len(rows))]
        if _pilot_order_ok(seq):
            chosen = seq
            attempts = att
            break
    if chosen is None:
        raise LS.BuildCheckFailed('B10', {
            'what': 'no valid pilot trial order within max_attempts',
            'max_attempts': int(max_attempts),
        })

    out = []
    for pos, r in enumerate(chosen, 1):
        c1, c2 = _arms_for_trial(r['kind'], r['kind'] == 'PI', r['ref_first'])
        base_k = 2 * (pos - 1)
        out.append({
            'trial': 'p%02d' % pos,
            'sitting': 1,
            'position': pos,
            'kind': r['kind'],
            'excerpt_or_panel_id': r['panel_id'],
            'programme': -1,
            'panel_index': int(r['panel_index']),
            'clip1_arm': c1,
            'clip2_arm': c2,
            'ref_first': bool(r['ref_first']),
            'null': bool(r['kind'] == 'PI'),
            'clip_serials': [base_k, base_k + 1],
            'dither_redraws': [0, 0],
        })
    return out, attempts


def build_pilot_kit(repo_root, work_dir, *, panel_clips_fn=None, decoder_fn=None, free_bytes_fn=None,
                    allow_unpinned_wrapper=False, driver_python=None, solver_python=None, probe_fn=None,
                    cache_dir=None, max_attempts=ORDER_MAX_ATTEMPTS):
    """Build section 13.3 pilot kit (`pilot.zip`, `owner-sheet-pilot.txt`, `answers-pilot-template.csv`,
    `_internal/pilot-key.json`). Reads NO registered replay, manifest, or custody files."""
    root = Path(repo_root).resolve()
    work = Path(work_dir)
    LP.check_no_tracked_audio(root)
    LP.check_free_space(work, free_bytes_fn=free_bytes_fn)
    LP.refuse_if_tracked_path(work / 'kit' / 'pilot.zip', root)
    LP.refuse_if_tracked_path(work / 'kit' / 'p01_1.wav', root)
    check_no_answers_exist(
        root, PILOT_WORK_SESSION, answers_path=root / LP.PILOT_ANSWERS_REL, attempt=1,
    )

    gv = LI.GitView(root)
    spec_sha = LI.listen_spec_sha256(gv, root)

    if panel_clips_fn is not None:
        panel_rows = panel_clips_fn(root, 'pilot')
    else:
        LP.verify_all_pins(
            root, require_wrapper_pin=not allow_unpinned_wrapper,
            driver_python=driver_python, solver_python=solver_python, probe_fn=probe_fn,
        )
        panel_rows = LPN.render_panel_clips(root, which='pilot', decoder_fn=decoder_fn, cache_dir=cache_dir)
    if [r.get('id') for r in panel_rows] != [p[1] for p in LPN.PANEL_PILOT]:
        raise LS.BuildCheckFailed('B10', {
            'what': 'pilot panel clip rows do not match PANEL_PILOT ids',
            'got': [r.get('id') for r in panel_rows],
            'expected': [p[1] for p in LPN.PANEL_PILOT],
        })
    panel_by_id = {r['id']: r for r in panel_rows}

    trials, attempts = build_pilot_trial_list(spec_sha, max_attempts=max_attempts)
    entries = []
    for tr in trials:
        pr = panel_by_id[tr['excerpt_or_panel_id']]
        redraws = [0, 0]
        for side_idx, (arm, serial) in enumerate(zip((tr['clip1_arm'], tr['clip2_arm']), tr['clip_serials'])):
            arm_key = {'REF': 'ref', 'FLOOR(R)': 'floor_r', 'S_dev': 'sdev', 'FLOOR(S_dev)': 'floor_sdev'}[arm]
            pcm = pr[arm_key]
            if LA.has_rail(pcm):
                raise LS.BuildCheckFailed('B5', {
                    'what': 'pre-dither rail sample in pilot panel clip',
                    'trial': tr['trial'], 'id': tr['excerpt_or_panel_id'], 'arm': arm,
                })
            dres = LA.fade_and_dither(pcm, serial, seed=K.SEED)
            redraws[side_idx] = dres.dither_r
            cname = '%s_%d.wav' % (tr['trial'], side_idx + 1)
            entries.append((cname, LA.wav_bytes(dres.audio, check_length=True, check_rail=True)))
        tr['dither_redraws'] = redraws

    internal = work / '_internal'
    internal.mkdir(parents=True, exist_ok=True)
    kit_dir = work / 'kit'
    with tempfile.TemporaryDirectory(dir=str(internal)) as td:
        z_tmp = Path(td) / 'pilot.zip'
        LA.write_kit_zip(z_tmp, entries, name_re=LA.PILOT_CLIP_NAME_RE)
        z_check = LA.check_kit_zip(z_tmp, expected_names=[n for n, _ in entries], name_re=LA.PILOT_CLIP_NAME_RE)

        to_rows = trial_order_rows(trials)
        to_bytes = trial_order_bytes(to_rows)
        order_sha = contract.sha256_bytes(to_bytes)
        key_doc = {
            'session': PILOT_WORK_SESSION,
            'pilot': True,
            'seed': K.SEED,
            'q_r': LPN.Q_R,
            'q_s_pilot': LPN.Q_S_PILOT,
            'spec_sha256': spec_sha,
            'order_sha256': order_sha,
            'panel': [
                {
                    'id': pr['id'],
                    'source': pr['source'],
                    'source_sha256': pr['source_sha256'],
                    'start_group': int(pr['start_group']),
                    'q_r': float(pr['q_r']),
                    'panel_index': int(pr['index']),
                }
                for pr in panel_rows
            ],
            'trials': trials,
        }
        verify_trial_order(key_doc, order_sha)
        key_bytes = contract.dumps_json(key_doc).encode('ascii')
        key_sha = contract.sha256_bytes(key_bytes)

        kit_dir.mkdir(parents=True, exist_ok=True)
        (kit_dir / 'pilot.zip').write_bytes(z_tmp.read_bytes())
        (kit_dir / 'owner-sheet-pilot.txt').write_text(
            owner_sheet_text(PILOT_WORK_SESSION, (len(trials),), pilot=True), encoding='ascii',
        )
        (kit_dir / 'answers-pilot-template.csv').write_text(answers_template_csv(trials), encoding='ascii')

        key_path = internal / 'pilot-key.json'
        key_path.write_bytes(key_bytes)
        pilot_to_path = internal / 'pilot-trial-order.json'
        pilot_to_path.write_bytes(to_bytes)

    if contract.sha256_file(key_path) != key_sha:
        raise LS.BuildCheckFailed('B11', {'what': 'pilot-key.json digest mismatch on disk'})
    verify_trial_order(json.loads(key_path.read_text(encoding='ascii')), order_sha, trial_order_path=pilot_to_path)

    return {
        'pilot': True,
        'spec_sha256': spec_sha,
        'order_sha256': order_sha,
        'key_sha256': key_sha,
        'key_path': str(key_path),
        'pilot_zip': str(kit_dir / 'pilot.zip'),
        'pilot_zip_sha256': z_check['sha256'],
        'owner_sheet': str(kit_dir / 'owner-sheet-pilot.txt'),
        'answers_template': str(kit_dir / 'answers-pilot-template.csv'),
        'trials': len(trials),
        'order_attempts': attempts,
    }
