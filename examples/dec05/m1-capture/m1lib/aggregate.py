"""Cross-block session manifest and M1 aggregation (ANALYSIS-SPEC 4.9, 6.10 R10, T18, T26; A2, A15).

Reads ONLY session-manifest.json, recorded-blocks.txt, committed block manifests, report.json, and per-frequency
coverage_<kHz>.json, drift_<kHz>.json and labels_<kHz>.json (never keys/units/groups or raw audio).
"""
import json
import math
from pathlib import Path

import numpy as np

from m1lib import canary as cn
from m1lib import checks as ck
from m1lib import clock as clk
from m1lib import constants as C
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import interface
from m1lib import manifest as mf
from m1lib import taxonomy as tx
from m1lib import words as wd
from m1lib.contract import Refusal

REPO_DEFAULT = Path(__file__).resolve().parents[4]
SESSION_MANIFEST_REL = 'examples/dec05/m1-capture/results/session/session-manifest.json'
REGISTRY_REL = 'examples/dec05/m1-capture/results/session/recorded-blocks.txt'
BLOCKS_REL = 'examples/dec05/m1-capture/blocks'

WORD_VECTORS = ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart')


def _is_hex64(val):
    return isinstance(val, str) and len(val) == 64 and all(c in '0123456789abcdef' for c in val)


def _is_int(val):
    return isinstance(val, int) and not isinstance(val, bool)


def _is_int_eq(val, expected):
    return _is_int(val) and val == expected


def _as_nonneg_int(val, name='int'):
    if not _is_int(val) or val < 0:
        raise ValueError('%s must be non-negative non-bool int, got %r' % (name, val))
    return int(val)


def _as_nonneg_int_list(val, expected_len=None, name='list'):
    if not isinstance(val, list):
        raise ValueError('%s must be list' % name)
    if expected_len is not None and len(val) != expected_len:
        raise ValueError('%s has length %d, expected %d' % (name, len(val), expected_len))
    for item in val:
        if not _is_int(item) or item < 0:
            raise ValueError('%s contains non-integer or negative item %r' % (name, item))
    return np.asarray(val, dtype=np.int64)


def _validate_ratio_dict(val, name='ratio'):
    if not isinstance(val, dict):
        raise ValueError('%s must be dict' % name)
    num = _as_nonneg_int(val.get('num'), name + '.num')
    den = _as_nonneg_int(val.get('den'), name + '.den')
    rv = val.get('value')
    if rv is not None and (isinstance(rv, bool) or not isinstance(rv, (int, float)) or not math.isfinite(rv)):
        raise ValueError('%s.value must be finite number or null' % name)
    return num, den


def _r10(detail_reason, detail):
    return Refusal(['R10', detail_reason], detail, run_level=True)


def _rel_to_repo(repo_root, path):
    try:
        return Path(path).resolve().relative_to(Path(repo_root).resolve()).as_posix()
    except ValueError:
        return None


def _check_spec(repo_root, spec_path=None, *, git=None, require_git=True):
    repo_root = Path(repo_root)
    if spec_path is None:
        try:
            return cn.check_spec_sha256(repo_root, git=git, require_git=require_git)
        except Refusal as exc:
            raise Refusal(['R10'] + list(exc.reasons), exc.detail, run_level=True) from exc
    sp = Path(spec_path)
    if not sp.is_file():
        raise _r10('spec_sha256_mismatch', {'what': 'ANALYSIS-SPEC.md missing', 'path': str(sp)})
    if require_git:
        g = git or mf.GitRepo(repo_root)
        rel = _rel_to_repo(repo_root, sp)
        if rel is None or not g.in_head(rel) or not g.same_as_head(rel):
            raise _r10('spec_sha256_mismatch', {'what': 'ANALYSIS-SPEC.md is outside repo, untracked or modified relative to HEAD'})
    return contract.sha256_file(sp)


def _check_report_safe(rep, bid, path):
    try:
        interface.check_report(rep)
    except Refusal as exc:
        raise Refusal(['R10'] + list(exc.reasons), dict(exc.detail, block_id=bid, path=str(path)), run_level=True) from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise _r10('report_malformed', {'block_id': bid, 'path': str(path), 'what': str(exc)}) from exc
    consts = rep.get('constants') or {}
    for ck_name in contract.CONSTANTS:
        if isinstance(consts.get(ck_name), bool):
            raise Refusal(
                ['R10', 'constants_mismatch'],
                {'block_id': bid, 'path': str(path), 'constant': ck_name, 'value': consts.get(ck_name)},
                run_level=True,
            )


def _freq_entry_safe(rep, khz, bid):
    try:
        return interface.frequency_entry(rep, int(khz))
    except (ValueError, TypeError, KeyError) as exc:
        raise _r10('report_malformed', {'block_id': bid, 'khz': int(khz), 'what': str(exc)}) from exc


def read_recorded_blocks(registry_path):
    """Parse results/session/recorded-blocks.txt: block_id,start_utc,end_utc per non-empty line (4.9 item 0)."""
    reg_p = Path(registry_path)
    if not reg_p.is_file():
        raise _r10('registry_missing', {'what': 'recorded-blocks.txt missing', 'path': str(reg_p)})
    try:
        text = reg_p.read_bytes().decode('ascii')
    except UnicodeDecodeError as exc:
        raise _r10('registry_malformed', {'path': str(reg_p), 'what': 'non-ASCII bytes: %s' % exc}) from exc
    out = []
    seen = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(',')]
        if len(parts) != 3 or any(not p for p in parts):
            raise _r10('registry_malformed', {'path': str(reg_p), 'line': lineno, 'text': raw})
        bid, start_utc, end_utc = parts
        try:
            b0_ms = clk.utc_to_ms(start_utc)
            b1_ms = clk.utc_to_ms(end_utc)
        except ValueError as exc:
            raise _r10('registry_malformed', {'path': str(reg_p), 'line': lineno, 'what': str(exc)}) from exc
        if bid != start_utc.replace('-', '').replace(':', '') or b0_ms >= b1_ms:
            raise _r10('registry_malformed', {'path': str(reg_p), 'line': lineno, 'block_id': bid})
        if bid in seen:
            raise _r10('registry_duplicate', {'path': str(reg_p), 'line': lineno, 'block_id': bid})
        seen.add(bid)
        out.append({'block_id': bid, 'start_utc': start_utc, 'end_utc': end_utc, 'b0_ms': b0_ms, 'b1_ms': b1_ms})
    return out


def discover_committed_manifests(repo_root, blocks_dir, *, git=None, require_git=True):
    """Mechanically scan blocks/<block_id>/manifest.json under blocks_dir; validate schema and HEAD commit."""
    repo_root = Path(repo_root)
    blocks_dir = Path(blocks_dir)
    if not blocks_dir.is_dir():
        raise _r10('blocks_dir_missing', {'path': str(blocks_dir)})
    g = (git or mf.GitRepo(repo_root)) if require_git else None
    found = {}
    for entry in sorted(blocks_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir():
            continue
        mpath = entry / 'manifest.json'
        if not mpath.is_file():
            raise _r10('block_manifest_missing', {'block_id': entry.name, 'path': str(mpath)})
        if require_git:
            rel = _rel_to_repo(repo_root, mpath)
            if rel is None or not g.in_head(rel):
                raise _r10('manifest_uncommitted', {'block_id': entry.name, 'path': str(mpath)})
            if not g.same_as_head(rel):
                raise _r10('manifest_modified', {'block_id': entry.name, 'path': str(mpath)})
        raw = mpath.read_bytes()
        try:
            doc = json.loads(raw.decode('ascii'))
        except (ValueError, UnicodeDecodeError) as exc:
            raise _r10('manifest_malformed', {'block_id': entry.name, 'what': str(exc)}) from exc
        try:
            mf.validate_manifest_dict(doc)
        except Refusal as exc:
            raise Refusal(['R10'] + list(exc.reasons), dict(exc.detail, block_id=entry.name), run_level=True) from exc
        if doc['block_id'] != entry.name:
            raise _r10('manifest_malformed', {'block_id': entry.name, 'manifest_block_id': doc['block_id']})
        found[entry.name] = {
            'block_id': entry.name,
            'path': mpath,
            'sha256': contract.sha256_bytes(raw),
            'manifest': doc,
            'b0_ms': clk.utc_to_ms(doc['start_utc']),
            'date': doc['start_utc'][:10],
        }
    return found


def _validate_block_report(out_root, bid, minfo, spec_sha256):
    bdir = Path(out_root) / bid
    rpath = bdir / 'report.json'
    if not rpath.is_file():
        raise _r10('report_missing', {'block_id': bid, 'path': str(rpath)})
    rraw = rpath.read_bytes()
    try:
        rep = json.loads(rraw.decode('ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise _r10('report_malformed', {'block_id': bid, 'path': str(rpath), 'what': str(exc)}) from exc
    if not isinstance(rep, dict):
        raise _r10('report_malformed', {'block_id': bid, 'path': str(rpath)})
    _check_report_safe(rep, bid, rpath)
    if rep.get('dry_run') is not False:
        raise _r10('dry_run_report_refused', {'block_id': bid, 'dry_run': rep.get('dry_run')})
    if not _is_int_eq(rep.get('attempt'), 1):
        raise _r10('attempt2_cannot_enter_session_manifest', {'block_id': bid, 'attempt': rep.get('attempt')})
    if rep.get('spec_sha256') != spec_sha256:
        raise _r10('spec_sha256_mismatch', {'block_id': bid, 'report_spec': rep.get('spec_sha256'), 'spec': spec_sha256})

    bpath = bdir / 'block.json'
    if bpath.is_file():
        try:
            bdoc = json.loads(bpath.read_bytes().decode('ascii'))
        except (ValueError, UnicodeDecodeError) as exc:
            raise _r10('block_json_malformed', {'block_id': bid, 'what': str(exc)}) from exc
        if not isinstance(bdoc, dict) or bdoc.get('manifest') != minfo['manifest']:
            raise _r10('manifest_mismatch', {'block_id': bid, 'what': 'block.json copy differs from manifest'})

    listed_freqs = sorted(int(f) for f in minfo['manifest']['frequencies_khz'])
    try:
        rep_freqs = sorted(int(k) for k in rep['frequencies'])
    except (ValueError, TypeError) as exc:
        raise _r10('report_malformed', {'block_id': bid, 'what': 'invalid frequency key: %s' % exc}) from exc
    if rep_freqs != listed_freqs:
        raise _r10('block_frequencies_mismatch',
                   {'block_id': bid, 'manifest_freqs': listed_freqs, 'report_freqs': rep_freqs})
    for khz in listed_freqs:
        _freq_entry_safe(rep, khz, bid)

    return {
        'block_id': bid,
        'dir': bdir,
        'report_path': rpath,
        'report_sha256': contract.sha256_bytes(rraw),
        'report': rep,
    }


def _check_extra_out_dirs(out_root, expected_ids):
    out_root = Path(out_root)
    if not out_root.is_dir():
        return
    for d in sorted(out_root.iterdir(), key=lambda p: p.name):
        if d.is_dir() and d.name not in expected_ids and ((d / 'report.json').is_file() or (d / 'block.json').is_file()):
            raise _r10('block_not_in_manifest', {'directory': d.name, 'path': str(d)})


def _check_registry_matches_manifests(reg_blocks, manifests):
    for rb in reg_blocks:
        bid = rb['block_id']
        if bid not in manifests:
            raise _r10('recorded_block_missing_manifest', {'block_id': bid})
        man = manifests[bid]['manifest']
        if man['start_utc'] != rb['start_utc'] or man['end_utc'] != rb['end_utc']:
            raise _r10('registry_manifest_span_mismatch',
                       {'block_id': bid, 'registry': [rb['start_utc'], rb['end_utc']],
                        'manifest': [man['start_utc'], man['end_utc']]})


def build_session_manifest(repo_root, out_root, *, blocks_dir=None, registry_path=None, spec_path=None,
                           git=None, require_git=True):
    """Build deterministic session-manifest.json dict from committed manifests, recorded-blocks.txt and OUT_ROOT (4.9)."""
    repo_root = Path(repo_root)
    out_root = Path(out_root)
    blocks_dir = Path(blocks_dir) if blocks_dir is not None else repo_root / BLOCKS_REL
    registry_path = Path(registry_path) if registry_path is not None else repo_root / REGISTRY_REL

    spec_sha256 = _check_spec(repo_root, spec_path, git=git, require_git=require_git)
    reg_blocks = read_recorded_blocks(registry_path)
    manifests = discover_committed_manifests(repo_root, blocks_dir, git=git, require_git=require_git)
    _check_registry_matches_manifests(reg_blocks, manifests)
    if not manifests:
        raise _r10('no_blocks_in_session', {'blocks_dir': str(blocks_dir)})
    _check_extra_out_dirs(out_root, set(manifests))

    ordered = sorted(manifests.values(), key=lambda m: (m['date'], m['b0_ms'], m['block_id']))
    out_blocks = []
    for minfo in ordered:
        bid = minfo['block_id']
        rinfo = _validate_block_report(out_root, bid, minfo, spec_sha256)
        out_blocks.append({
            'block_id': bid,
            'manifest_sha256': minfo['sha256'],
            'report_sha256': rinfo['report_sha256'],
        })
    return {'version': 1, 'spec_sha256': spec_sha256, 'blocks': out_blocks}


def write_session_manifest(path, doc):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = contract.dumps_json(doc).encode('ascii')
    path.write_bytes(raw)
    return contract.sha256_bytes(raw)


def load_and_verify_session_manifest(session_manifest_path, repo_root, out_root, *, blocks_dir=None, registry_path=None,
                                     spec_path=None, git=None, require_committed=True, require_git=True):
    """Verify session-manifest.json against git HEAD, blocks/, recorded-blocks.txt and OUT_ROOT (R10)."""
    repo_root = Path(repo_root)
    out_root = Path(out_root)
    sm_path = Path(session_manifest_path)
    blocks_dir = Path(blocks_dir) if blocks_dir is not None else repo_root / BLOCKS_REL
    registry_path = Path(registry_path) if registry_path is not None else repo_root / REGISTRY_REL

    if not sm_path.is_file():
        raise _r10('session_manifest_missing', {'path': str(sm_path)})
    if require_committed and require_git:
        g = git or mf.GitRepo(repo_root)
        rel = _rel_to_repo(repo_root, sm_path)
        if rel is None or not g.in_head(rel):
            raise _r10('session_manifest_uncommitted', {'path': str(sm_path)})
        if not g.same_as_head(rel):
            raise _r10('session_manifest_modified', {'path': str(sm_path)})

    sm_raw = sm_path.read_bytes()
    try:
        sm = json.loads(sm_raw.decode('ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise _r10('session_manifest_malformed', {'path': str(sm_path), 'what': str(exc)}) from exc

    ok = (
        isinstance(sm, dict)
        and set(sm.keys()) == {'version', 'spec_sha256', 'blocks'}
        and _is_int_eq(sm.get('version'), 1)
        and _is_hex64(sm.get('spec_sha256'))
        and isinstance(sm.get('blocks'), list)
        and len(sm['blocks']) > 0
        and all(
            isinstance(b, dict)
            and set(b.keys()) == {'block_id', 'manifest_sha256', 'report_sha256'}
            and isinstance(b.get('block_id'), str)
            and _is_hex64(b.get('manifest_sha256'))
            and _is_hex64(b.get('report_sha256'))
            for b in sm['blocks']
        )
    )
    if not ok or len({b['block_id'] for b in sm['blocks']}) != len(sm['blocks']):
        raise _r10('session_manifest_malformed', {'path': str(sm_path)})

    spec_sha256 = _check_spec(repo_root, spec_path, git=git, require_git=require_git)
    if sm['spec_sha256'] != spec_sha256:
        raise _r10('spec_sha256_mismatch', {'session_manifest_spec': sm['spec_sha256'], 'spec': spec_sha256})

    reg_blocks = read_recorded_blocks(registry_path)
    manifests = discover_committed_manifests(repo_root, blocks_dir, git=git, require_git=require_git)
    _check_registry_matches_manifests(reg_blocks, manifests)

    listed_ids = [b['block_id'] for b in sm['blocks']]
    if set(listed_ids) != set(manifests):
        raise _r10('session_manifest_blocks_mismatch',
                   {'missing_from_session_manifest': sorted(set(manifests) - set(listed_ids)),
                    'extra_in_session_manifest': sorted(set(listed_ids) - set(manifests))})
    _check_extra_out_dirs(out_root, set(listed_ids))

    verified_blocks = []
    sort_keys = []
    for b in sm['blocks']:
        bid = b['block_id']
        minfo = manifests[bid]
        if minfo['sha256'] != b['manifest_sha256']:
            raise _r10('manifest_sha256_mismatch',
                       {'block_id': bid, 'expected': b['manifest_sha256'], 'got': minfo['sha256']})
        rinfo = _validate_block_report(out_root, bid, minfo, spec_sha256)
        if rinfo['report_sha256'] != b['report_sha256']:
            raise _r10('report_sha256_mismatch',
                       {'block_id': bid, 'expected': b['report_sha256'], 'got': rinfo['report_sha256']})
        sort_keys.append((minfo['date'], minfo['b0_ms'], bid))
        verified_blocks.append({'block_id': bid, 'manifest': minfo['manifest'], 'manifest_sha256': minfo['sha256'],
                                'report': rinfo['report'], 'report_sha256': rinfo['report_sha256'], 'dir': rinfo['dir'],
                                'date': minfo['date'], 'b0_ms': minfo['b0_ms']})

    if sort_keys != sorted(sort_keys):
        raise _r10('session_manifest_unsorted', {'blocks': listed_ids})
    return {'session_manifest': sm, 'session_manifest_sha256': contract.sha256_bytes(sm_raw),
            'spec_sha256': spec_sha256, 'blocks': verified_blocks}


# ----------------------------------------------------------------------------------------------------------------
# output json readers and integer reconstruction
# ----------------------------------------------------------------------------------------------------------------
def _read_checked_json(bdir, entry, name, bid):
    outputs = entry['outputs']
    want = outputs.get(name)
    fp = Path(bdir) / name
    if want is None or not fp.is_file():
        raise _r10('output_missing', {'block_id': bid, 'file': name, 'path': str(fp)})
    raw = fp.read_bytes()
    got = contract.sha256_bytes(raw)
    if got != want:
        raise _r10('output_sha256_mismatch', {'block_id': bid, 'file': name, 'expected': want, 'got': got})
    try:
        doc = json.loads(raw.decode('ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise _r10('output_malformed', {'block_id': bid, 'file': name, 'what': str(exc)}) from exc
    if not isinstance(doc, dict):
        raise _r10('output_malformed', {'block_id': bid, 'file': name})
    return doc


def _window_account_from_row(wrow, *, bid, khz):
    try:
        if not isinstance(wrow, dict):
            raise ValueError('window row must be dict')
        if not isinstance(wrow.get('start_utc'), str):
            raise ValueError('start_utc must be str')
        edge = wrow.get('edge')
        if not isinstance(edge, bool):
            raise ValueError('edge must be bool')
        counters = _as_nonneg_int(wrow['airtime_groups'], 'airtime_groups')
        if counters != C.COUNTERS_PER_WINDOW:
            raise ValueError('airtime_groups=%d != %d' % (counters, C.COUNTERS_PER_WINDOW))
        s_map = wrow['S']
        if not isinstance(s_map, dict):
            raise ValueError('S must be dict')
        S = {s: _as_nonneg_int(s_map[s], 'S.' + s) for s in tx.STATUS_IDS}
        if sum(S.values()) != counters:
            raise ValueError('sum(S) != airtime_groups')
        n1_unit = wrow['N1_unit']
        if not isinstance(n1_unit, dict):
            raise ValueError('N1_unit must be dict')
        units_held = _as_nonneg_int(n1_unit['num'], 'N1_unit.num')
        if units_held > 3 * counters:
            raise ValueError('units_held exceeds 3*counters')
        s14 = S['S1'] + S['S2'] + S['S3'] + S['S4']
        s5 = S['S5']
        tally = wd.WordTally()
        wdict = wrow['words']
        if not isinstance(wdict, dict):
            raise ValueError('words must be dict')
        for vec_name in WORD_VECTORS:
            arr = _as_nonneg_int_list(wdict[vec_name], wd.N_CLASSES, vec_name)
            setattr(tally, vec_name, arr)
        tally.other_e8_f7 = _as_nonneg_int(wdict['other_e8_f7'], 'other_e8_f7')
        wany = _as_nonneg_int_list(wdict['Wany'], wd.N_CLASSES, 'Wany')
        if not np.array_equal(wany, tally.Wany):
            raise ValueError('Wany mismatch')
        if _as_nonneg_int(wdict['E3'], 'E3') != tally.E3 or _as_nonneg_int(wdict['E3_8'], 'E3_8') != tally.E3_8:
            raise ValueError('E3 mismatch')
        wpart_sum = int(tally.Wpart.sum())
        if wpart_sum % wd.WORDS_PER_UNIT != 0:
            raise ValueError('Wpart sum not a multiple of WORDS_PER_UNIT')
        held_units_s5 = wpart_sum // wd.WORDS_PER_UNIT
        if held_units_s5 < 0 or held_units_s5 > 2 * s5 or held_units_s5 > units_held:
            raise ValueError('invalid held_units_s5')
        n1_site = wrow['N1_site']
        if not isinstance(n1_site, dict):
            raise ValueError('N1_site must be dict')
        site_alone = {}
        for s in cv.SITES:
            if not isinstance(n1_site.get(s), dict):
                raise ValueError('N1_site.%s must be dict' % s)
            site_alone[s] = _as_nonneg_int(n1_site[s]['num'], 'N1_site.' + s)
        in_time_raw = wrow.get('in_time')
        if in_time_raw is None:
            units_in_time = 0
        else:
            if not isinstance(in_time_raw, dict):
                raise ValueError('in_time must be dict')
            units_in_time = _as_nonneg_int(in_time_raw.get('units', 0), 'in_time.units')
        acc = cv.WindowAccount(
            index=None,
            start_ms=clk.utc_to_ms(wrow['start_utc']),
            edge=edge,
            counters=counters,
            S=S,
            S1_m8hi=_as_nonneg_int(wrow['S1_m8hi'], 'S1_m8hi'),
            S1_idle=_as_nonneg_int(wrow['S1_idle'], 'S1_idle'),
            S1_m8lo=_as_nonneg_int(wrow['S1_m8lo'], 'S1_m8lo'),
            S2_audit_fail=_as_nonneg_int(wrow['S2_audit_fail'], 'S2_audit_fail'),
            S2_margin_fail=_as_nonneg_int(wrow['S2_margin_fail'], 'S2_margin_fail'),
            rescue=_as_nonneg_int(wrow['rescue'], 'rescue'),
            mixed_receiver=_as_nonneg_int(wrow['mixed_receiver'], 'mixed_receiver'),
            site_alone=site_alone,
            units_held=units_held,
            units_in_time=units_in_time,
            groups_with_data=s14 + s5,
            held_units_s5=held_units_s5,
            tally=tally,
        )
        cv._check_identities(acc)
        return acc
    except (KeyError, ValueError, TypeError, AttributeError, cv.AccountingError, tx.PartitionError) as exc:
        raise _r10('coverage_row_invalid', {'block_id': bid, 'khz': int(khz), 'what': str(exc)}) from exc


def _drift_row_from_dict(d, *, bid, khz):
    try:
        if not isinstance(d, dict):
            raise ValueError('drift row must be dict')
        row = dr.DriftRow(
            windows=_as_nonneg_int(d['windows'], 'windows'),
            n=_as_nonneg_int(d['n'], 'n'),
            accepted=_as_nonneg_int(d['accepted'], 'accepted'),
            hist5=_as_nonneg_int_list(d['hist5'], None, 'hist5'),
            hist8=_as_nonneg_int_list(d['hist8'], None, 'hist8'),
            share20=_as_nonneg_int(d['share20'], 'share20'),
            audit_fail=_as_nonneg_int(d['audit_fail'], 'audit_fail'),
            alt_pass=_as_nonneg_int(d['alt_pass'], 'alt_pass'),
            rescue=_as_nonneg_int(d['rescue'], 'rescue'),
            margin_fail=_as_nonneg_int(d['margin_fail'], 'margin_fail'),
            idle=_as_nonneg_int(d['idle'], 'idle'),
            prev_used=_as_nonneg_int(d['prev_used'], 'prev_used'),
            mixed_receiver=_as_nonneg_int(d['mixed_receiver'], 'mixed_receiver'),
            S1_m8hi=_as_nonneg_int(d['S1_m8hi'], 'S1_m8hi'),
            S1_idle=_as_nonneg_int(d['S1_idle'], 'S1_idle'),
            choice_hist=_as_nonneg_int_list(d['choice_hist'], None, 'choice_hist'),
            Wrx=_as_nonneg_int_list(d['Wrx'], wd.N_CLASSES, 'Wrx'),
            Wkeyed=_as_nonneg_int_list(d['Wkeyed'], wd.N_CLASSES, 'Wkeyed'),
            Waf=_as_nonneg_int_list(d['Waf'], wd.N_CLASSES, 'Waf'),
            Wmf=_as_nonneg_int_list(d['Wmf'], wd.N_CLASSES, 'Wmf'),
        )
        row.check()
        return row
    except (KeyError, ValueError, TypeError, AttributeError, dr.DriftError) as exc:
        raise _r10('drift_row_invalid', {'block_id': bid, 'khz': int(khz), 'what': str(exc)}) from exc


def _validate_supplementary(supp_map, verified_blocks, spec_sha256):
    if not supp_map:
        return []
    by_id = {b['block_id']: b for b in verified_blocks}
    out = []
    for bid in sorted(supp_map):
        if bid not in by_id:
            raise _r10('unknown_supplementary_block', {'block_id': bid})
        binfo = by_id[bid]
        sp = Path(supp_map[bid])
        if not sp.is_file():
            raise _r10('supplementary_report_missing', {'block_id': bid, 'path': str(sp)})
        if sp.resolve() == (binfo['dir'] / 'report.json').resolve():
            raise _r10('supplementary_equals_first_report', {'block_id': bid, 'path': str(sp)})
        raw = sp.read_bytes()
        try:
            rep2 = json.loads(raw.decode('ascii'))
        except (ValueError, UnicodeDecodeError) as exc:
            raise _r10('supplementary_report_malformed', {'block_id': bid, 'what': str(exc)}) from exc
        if not isinstance(rep2, dict):
            raise _r10('supplementary_report_malformed', {'block_id': bid})
        _check_report_safe(rep2, bid, sp)
        if rep2.get('dry_run') is not False:
            raise _r10('supplementary_dry_run_refused', {'block_id': bid})
        if not _is_int_eq(rep2.get('attempt'), 2) or rep2.get('rerun_of') != binfo['report_sha256']:
            raise _r10('supplementary_not_attempt2_of_first',
                       {'block_id': bid, 'attempt': rep2.get('attempt'), 'rerun_of': rep2.get('rerun_of'),
                        'expected_rerun_of': binfo['report_sha256']})
        if rep2.get('spec_sha256') != spec_sha256:
            raise _r10('spec_sha256_mismatch', {'block_id': bid, 'supplementary_spec': rep2.get('spec_sha256')})
        listed_freqs = sorted(int(f) for f in binfo['manifest']['frequencies_khz'])
        try:
            rep2_freqs = sorted(int(k) for k in rep2['frequencies'])
        except (ValueError, TypeError) as exc:
            raise _r10('supplementary_report_malformed',
                       {'block_id': bid, 'what': 'invalid frequency key: %s' % exc}) from exc
        if rep2_freqs != listed_freqs:
            raise _r10('block_frequencies_mismatch', {'block_id': bid, 'what': 'supplementary frequencies differ'})
        freqs_out = {}
        for khz in listed_freqs:
            e2 = _freq_entry_safe(rep2, khz, bid)
            finished = bool(e2['valid'] is True and e2['partial'] is False and e2['stage'] == 'done')
            tot = e2['totals'] if finished else {}
            if finished:
                try:
                    if 'windows' in tot:
                        _as_nonneg_int(tot['windows'], 'totals.windows')
                    if 'N1' in tot:
                        _validate_ratio_dict(tot['N1'], 'totals.N1')
                    if 'N2' in tot:
                        _validate_ratio_dict(tot['N2'], 'totals.N2')
                except (ValueError, TypeError) as exc:
                    raise _r10('supplementary_report_malformed',
                               {'block_id': bid, 'khz': khz, 'what': str(exc)}) from exc
            freqs_out[str(khz)] = {
                'stage': e2['stage'],
                'partial': bool(e2['partial']),
                'valid': bool(e2['valid']),
                'reasons': list(e2['reasons']),
                'totals': {k: tot[k] for k in ('windows', 'airtime_groups', 'S', 'N1', 'N2', 'N3_committer') if k in tot},
            }
        out.append({
            'block_id': bid,
            'report_sha256': contract.sha256_bytes(raw),
            'attempt': 2,
            'rerun_of': rep2['rerun_of'],
            'rerun_hash_match': rep2.get('rerun_hash_match'),
            'frequencies': freqs_out,
            'enters_sums': False,
        })
    return out


# ----------------------------------------------------------------------------------------------------------------
# session aggregation
# ----------------------------------------------------------------------------------------------------------------
def _non_edge_accounts_from_coverage(cov_doc, *, bid, khz, spec_sha256):
    if (
        not _is_int_eq(cov_doc.get('frequency_khz'), int(khz))
        or cov_doc.get('spec_sha256') != spec_sha256
        or cov_doc.get('valid') is not True
    ):
        raise _r10('coverage_header_mismatch', {'block_id': bid, 'khz': int(khz)})
    wins = cov_doc.get('windows')
    if not isinstance(wins, list):
        raise _r10('coverage_row_invalid', {'block_id': bid, 'khz': int(khz), 'what': 'windows must be list'})
    accs = []
    by_start = {}
    for wrow in wins:
        acc = _window_account_from_row(wrow, bid=bid, khz=khz)
        if not acc.edge:
            accs.append(acc)
            by_start[wrow['start_utc']] = acc
    return accs, by_start


def _check_labels_alignment(lbl_doc, cov_doc, *, bid, khz):
    if not _is_int_eq(lbl_doc.get('frequency_khz'), int(khz)):
        raise _r10('labels_header_mismatch', {'block_id': bid, 'khz': int(khz)})
    l_wins = lbl_doc.get('windows')
    c_wins = cov_doc.get('windows')
    if not isinstance(l_wins, list) or not isinstance(c_wins, list) or len(l_wins) != len(c_wins):
        raise _r10('labels_coverage_window_mismatch', {'block_id': bid, 'khz': int(khz)})
    for lr, cr in zip(l_wins, c_wins):
        try:
            if (
                not isinstance(lr, dict)
                or not isinstance(cr, dict)
                or not isinstance(lr.get('start_utc'), str)
                or not isinstance(lr.get('label'), str)
                or not isinstance(lr.get('edge'), bool)
                or not isinstance(cr.get('edge'), bool)
                or lr['start_utc'] != cr.get('start_utc')
                or lr['edge'] != cr['edge']
                or lr['label'] != cr.get('label')
            ):
                raise ValueError('window alignment mismatch')
            _as_nonneg_int(lr['words'], 'words')
            _as_nonneg_int(lr['hq'], 'hq')
            _as_nonneg_int(lr['tcx20'], 'tcx20')
        except (KeyError, ValueError, TypeError) as exc:
            raise _r10('labels_coverage_window_mismatch',
                       {'block_id': bid, 'khz': int(khz), 'start_utc': cr.get('start_utc') if isinstance(cr, dict) else None,
                        'what': str(exc)}) from exc
    l_non_edge = [r for r in l_wins if not r['edge']]
    progs = lbl_doc.get('programmes')
    c_progs = cov_doc.get('programmes')
    if not isinstance(progs, list) or not isinstance(c_progs, list) or len(progs) != len(c_progs):
        raise _r10('labels_coverage_programme_mismatch', {'block_id': bid, 'khz': int(khz)})
    for p_lbl, p_cov in zip(progs, c_progs):
        try:
            if (
                not isinstance(p_lbl, dict)
                or not isinstance(p_cov, dict)
                or not isinstance(p_lbl.get('start_utc'), str)
                or not isinstance(p_lbl.get('label'), str)
                or not _is_int(p_lbl.get('windows'))
                or p_lbl['windows'] <= 0
                or not _is_int_eq(p_lbl['windows'], p_cov.get('windows'))
                or isinstance(p_cov.get('minutes'), bool)
                or not isinstance(p_cov.get('minutes'), (int, float))
                or not math.isfinite(p_cov['minutes'])
                or p_cov['minutes'] <= 0
                or p_lbl['start_utc'] != p_cov.get('start_utc')
                or p_lbl['label'] != p_cov.get('label')
            ):
                raise ValueError('programme alignment mismatch')
            clk.utc_to_ms(p_lbl['start_utc'])
        except (KeyError, ValueError, TypeError) as exc:
            raise _r10('labels_coverage_programme_mismatch',
                       {'block_id': bid, 'khz': int(khz),
                        'programme': p_lbl.get('start_utc') if isinstance(p_lbl, dict) else None,
                        'what': str(exc)}) from exc
    try:
        n_q, m_q = cv.music_counts(
            [
                clk.Window(
                    index=clk.utc_to_ms(r['start_utc']) // clk.W_MS,
                    start_ms=clk.utc_to_ms(r['start_utc']),
                    end_ms=clk.utc_to_ms(r['start_utc']) + clk.W_MS,
                    edge=r['edge'],
                )
                for r in l_wins
            ],
            l_wins,
            progs,
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise _r10('labels_coverage_window_mismatch', {'block_id': bid, 'khz': int(khz), 'what': str(exc)}) from exc
    return l_non_edge, progs, n_q, m_q


def aggregate_session(session_manifest_path, repo_root, out_root, *, blocks_dir=None, registry_path=None,
                      spec_path=None, git=None, require_committed=True, require_git=True,
                      supplementary_reports=None):
    """Aggregate M1 session across committed blocks (ANALYSIS-SPEC 4.9, T18, T26; A2, A15)."""
    loaded = load_and_verify_session_manifest(
        session_manifest_path, repo_root, out_root, blocks_dir=blocks_dir, registry_path=registry_path,
        spec_path=spec_path, git=git, require_committed=require_committed, require_git=require_git,
    )
    spec_sha256 = loaded['spec_sha256']
    verified_blocks = loaded['blocks']
    supp_list = _validate_supplementary(supplementary_reports, verified_blocks, spec_sha256)

    all_freqs = sorted({int(f) for b in verified_blocks for f in b['manifest']['frequencies_khz']})
    freq_reports = {}

    for khz in all_freqs:
        measured_blocks = []
        not_measured_blocks = []
        absent_blocks = []

        non_edge_pairs = []      # (label_row, WindowAccount) across measured blocks in ascending time
        programmes_out = []
        drift_block_rows = []
        drift_label_rows = {lab: [] for lab in cv.LABEL_CLASSES}
        drift_flags = []
        music_q_n = 0
        music_q_m = 0
        hq_sum = 0
        tcx_sum = 0
        sessions_by_date = {}

        for binfo in verified_blocks:
            bid = binfo['block_id']
            listed = [int(f) for f in binfo['manifest']['frequencies_khz']]
            if khz not in listed:
                absent_blocks.append({'block_id': bid, 'status': 'not_recorded'})
                continue
            entry = _freq_entry_safe(binfo['report'], khz, bid)
            if entry is None:
                raise _r10('block_frequencies_mismatch', {'block_id': bid, 'khz': khz})
            if entry['valid'] is False or entry['partial'] is True or entry['stage'] != 'done':
                reasons = list(entry['reasons'])
                if entry['valid'] is False and 'valid_false' not in reasons and not reasons:
                    reasons.append('valid_false')
                if entry['partial'] is True and 'partial' not in reasons:
                    reasons.append('partial')
                not_measured_blocks.append({
                    'block_id': bid,
                    'valid': bool(entry['valid']),
                    'partial': bool(entry['partial']),
                    'stage': entry['stage'],
                    'reasons': reasons,
                })
                continue

            # Measured frequency-block: read ONLY report, coverage, drift, labels (SHA-checked against outputs)
            cov_doc = _read_checked_json(binfo['dir'], entry, 'coverage_%d.json' % khz, bid)
            drift_doc = _read_checked_json(binfo['dir'], entry, 'drift_%d.json' % khz, bid)
            lbl_doc = _read_checked_json(binfo['dir'], entry, 'labels_%d.json' % khz, bid)

            accs, acc_by_start = _non_edge_accounts_from_coverage(cov_doc, bid=bid, khz=khz, spec_sha256=spec_sha256)
            l_non_edge, progs, n_q, m_q = _check_labels_alignment(lbl_doc, cov_doc, bid=bid, khz=khz)
            if len(accs) != len(l_non_edge):
                raise _r10('labels_coverage_window_mismatch', {'block_id': bid, 'khz': khz})

            measured_blocks.append({'block_id': bid, 'date': binfo['date'], 'start_utc': binfo['manifest']['start_utc']})
            sessions_by_date.setdefault(binfo['date'], []).append(bid)

            music_q_n += n_q
            music_q_m += m_q
            for lr, acc in zip(l_non_edge, accs):
                non_edge_pairs.append((lr, acc))
                hq_sum += int(lr['hq'])
                tcx_sum += int(lr['tcx20'])

            # Programmes strictly within this single block (never merged across blocks, 4.9 item 3)
            c_progs = cov_doc.get('programmes') or []
            for p_lbl, p_cov in zip(progs, c_progs):
                start_epoch = clk.utc_to_ms(p_lbl['start_utc']) // clk.W_MS
                w_count = int(p_lbl['windows'])
                prog_accs = []
                for lr in l_non_edge:
                    w_idx = clk.utc_to_ms(lr['start_utc']) // clk.W_MS
                    if start_epoch <= w_idx < start_epoch + w_count:
                        prog_accs.append(acc_by_start[lr['start_utc']])
                if len(prog_accs) != w_count:
                    raise _r10('programme_windows_missing', {'block_id': bid, 'khz': khz, 'start_utc': p_lbl['start_utc']})
                try:
                    prow = cv.make_row(prog_accs)
                except tx.PartitionError as exc:
                    raise _r10('coverage_row_invalid', {'block_id': bid, 'khz': khz, 'what': str(exc)}) from exc
                prow['block_id'] = bid
                prow['start_utc'] = p_cov['start_utc']
                prow['minutes'] = int(p_cov['minutes'])
                prow['windows'] = w_count
                prow['label'] = p_cov['label']
                prow['hq_share_of_transform'] = p_cov['hq_share_of_transform']
                programmes_out.append(prow)

            # Drift integers summed across blocks (4.9 item 4); per-block flags preserved without pooling tests
            if drift_doc.get('valid') is not True or ('frequency_khz' in drift_doc and not _is_int_eq(drift_doc.get('frequency_khz'), int(khz))):
                raise _r10('drift_header_mismatch', {'block_id': bid, 'khz': khz})
            d_block = drift_doc.get('block')
            if not isinstance(d_block, dict):
                raise _r10('drift_row_invalid', {'block_id': bid, 'khz': khz, 'what': 'missing block drift dict'})
            drift_block_rows.append(_drift_row_from_dict(d_block, bid=bid, khz=khz))
            dlabs = drift_doc.get('label_classes')
            if not isinstance(dlabs, dict):
                raise _r10('drift_row_invalid', {'block_id': bid, 'khz': khz, 'what': 'missing label_classes dict'})
            for lab in cv.LABEL_CLASSES:
                d_lab = dlabs.get(lab)
                if not isinstance(d_lab, dict):
                    raise _r10('drift_row_invalid', {'block_id': bid, 'khz': khz, 'label': lab})
                drift_label_rows[lab].append(_drift_row_from_dict(d_lab, bid=bid, khz=khz))
            raw_flags = drift_doc.get('flags')
            if raw_flags is not None:
                if not isinstance(raw_flags, list) or not all(isinstance(fl, dict) for fl in raw_flags):
                    raise _r10('drift_row_invalid', {'block_id': bid, 'khz': khz, 'what': 'flags must be list of dicts'})
                for fl in raw_flags:
                    drift_flags.append(dict(fl, block_id=bid))

        n_meas = len(measured_blocks)
        m_list = n_meas + len(not_measured_blocks)

        def _cap(row):
            row['label_caveat'] = cv.caveat(music_q_n, music_q_m)
            row['music_qualified'] = {'n': int(music_q_n), 'm': int(music_q_m)}
            return row

        try:
            total_row = cv.make_row([acc for _lr, acc in non_edge_pairs])
            label_classes_out = {}
            for lab in cv.LABEL_CLASSES:
                row = cv.make_row([acc for lr, acc in non_edge_pairs if lr['label'] == lab])
                label_classes_out[lab] = _cap(row) if lab in cv.MUSIC_LABELS else row
            music_row = _cap(cv.make_row([acc for lr, acc in non_edge_pairs if lr['label'] in cv.MUSIC_LABELS]))
        except tx.PartitionError as exc:
            raise _r10('coverage_row_invalid', {'khz': khz, 'what': str(exc)}) from exc
        for prow in programmes_out:
            _cap(prow)

        c11_in = {'total': total_row, 'music': music_row}
        c11_in.update({'label:' + lab: label_classes_out[lab] for lab in cv.LABEL_CLASSES})
        c11_in.update({'prog:%s:%s' % (p['block_id'], p['start_utc']): p for p in programmes_out})
        c11_res = ck.c11(c11_in)

        d_blk = dr.sum_rows(drift_block_rows)
        d_blk_out = dr.row_dict(d_blk)
        d_blk_out['word_classes'] = dr.word_class_table(d_blk)
        d_labs_out = {}
        for lab in cv.LABEL_CLASSES:
            dl = dr.sum_rows(drift_label_rows[lab])
            dd = dr.row_dict(dl)
            dd['word_classes'] = dr.word_class_table(dl)
            d_labs_out[lab] = dd

        nights = sorted(sessions_by_date)
        tcx_heavy = sum(1 for p in programmes_out if p['label'] == 'music-TCX-heavy')
        hq_heavy = sum(1 for p in programmes_out if p['label'] == 'music-HQ-heavy')
        cond5 = {
            'nights': len(nights),
            'night_dates': nights,
            'sessions': [{'date': d, 'blocks': sessions_by_date[d]} for d in nights],
            'min_nights': 2,
            'meets_nights': len(nights) >= 2,
            'programmes': len(programmes_out),
            'min_programmes': 3,
            'meets_programmes': len(programmes_out) >= 3,
            'tcx_heavy_programmes': tcx_heavy,
            'hq_heavy_programmes': hq_heavy,
            'has_tcx_heavy': tcx_heavy >= 1,
            'has_hq_heavy': hq_heavy >= 1,
            'hq_share_per_programme': [
                {'block_id': p['block_id'], 'start_utc': p['start_utc'], 'label': p['label'],
                 'minutes': p['minutes'], 'hq_share_of_transform': p['hq_share_of_transform']}
                for p in programmes_out
            ],
            'hq_share_frequency': cv.ratio(hq_sum, hq_sum + tcx_sum),
            'meets_condition_5': bool(
                len(nights) >= 2 and len(programmes_out) >= 3 and tcx_heavy >= 1 and hq_heavy >= 1
            ),
        }

        freq_reports[str(khz)] = {
            'frequency_khz': khz,
            'blocks_measured': {
                'n': n_meas,
                'm': m_list,
                'line': '%d of %d blocks measured' % (n_meas, m_list),
            },
            'measured_blocks': measured_blocks,
            'not_measured_blocks': not_measured_blocks,
            'absent_blocks': absent_blocks,
            'total': total_row,
            'label_classes': label_classes_out,
            'music': music_row,
            'programmes': programmes_out,
            'c11_bias': c11_res,
            'condition_5': cond5,
            'drift': {
                'block': d_blk_out,
                'label_classes': d_labs_out,
                'flags': drift_flags,
            },
        }

    doc = {
        'version': 1,
        'spec_sha256': spec_sha256,
        'session_manifest_sha256': loaded['session_manifest_sha256'],
        'blocks_in_session': [
            {
                'block_id': b['block_id'],
                'start_utc': b['manifest']['start_utc'],
                'end_utc': b['manifest']['end_utc'],
                'frequencies_khz': [int(f) for f in b['manifest']['frequencies_khz']],
                'manifest_sha256': b['manifest_sha256'],
                'report_sha256': b['report_sha256'],
            }
            for b in verified_blocks
        ],
        'frequencies': freq_reports,
        'supplementary': supp_list,
    }
    dr.assert_finite(doc)
    return doc


def _fmt_ratio(r):
    v = r.get('value')
    v_str = 'null' if v is None else ('%.4f' % v)
    return '%d/%d (%s)' % (int(r['num']), int(r['den']), v_str)


def format_text_summary(doc):
    """Deterministic ASCII summary lines of the aggregated M1 report (no pooled night count)."""
    lines = ['M1 aggregate report spec=%s' % doc['spec_sha256']]
    for khz_s, f in sorted(doc['frequencies'].items(), key=lambda kv: int(kv[0])):
        lines.append('frequency %s kHz: %s' % (khz_s, f['blocks_measured']['line']))
        for nm in f['not_measured_blocks']:
            lines.append('  NOT MEASURED %s: %s' % (nm['block_id'], ','.join(nm['reasons']) or nm['stage']))
        for ab in f['absent_blocks']:
            lines.append('  ABSENT %s: not recorded' % ab['block_id'])
        c5 = f['condition_5']
        lines.append(
            '  condition_5: nights=%d (%s) programmes=%d tcx_heavy=%d hq_heavy=%d hq_share=%s meets=%s' % (
                c5['nights'], ','.join(c5['night_dates']) or 'none',
                c5['programmes'], c5['tcx_heavy_programmes'], c5['hq_heavy_programmes'],
                _fmt_ratio(c5['hq_share_frequency']), c5['meets_condition_5'],
            )
        )
        tot = f['total']
        lines.append(
            '  total: N1=%s N2=%s N3_committer=%s N3_solved=%s' % (
                _fmt_ratio(tot['N1']), _fmt_ratio(tot['N2']),
                _fmt_ratio(tot['N3_committer']['group']), tot['N3_solved'],
            )
        )
    for sp in doc.get('supplementary') or []:
        parts = []
        for k, fe in sorted(sp['frequencies'].items(), key=lambda kv: int(kv[0])):
            tot = fe.get('totals') or {}
            if isinstance(tot, dict) and isinstance(tot.get('N1'), dict) and isinstance(tot.get('N2'), dict):
                parts.append(
                    '%s:stage=%s,partial=%s,valid=%s,windows=%s,N1=%s,N2=%s' % (
                        k, fe['stage'], fe['partial'], fe['valid'],
                        tot.get('windows', 0), _fmt_ratio(tot['N1']), _fmt_ratio(tot['N2']),
                    )
                )
            else:
                parts.append('%s:stage=%s,partial=%s,valid=%s' % (k, fe['stage'], fe['partial'], fe['valid']))
        lines.append('SUPPLEMENTARY attempt=2 %s [%s] (enters no sum)' % (sp['block_id'], '; '.join(parts)))
    return '\n'.join(lines) + '\n'
