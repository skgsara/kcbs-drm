"""B0 carousel-period check: registered inputs, the planted-edit builder, scoring and checks (protocol.md).

Importing this module reads no data file.  run_b0.py (the driver), summarize_b0.py and tests/test_b0.py use it.

Conventions are those of scripts/recover_carousel_keys.py (v1, frozen at 996bbe4):
  tick t = 3*c + p for group counter c and phase p in 0..2;
  a data unit (DU) is 716 bytes; its text-tail block is du[698:714] = plaintext(t) XOR key(c)[0..15];
  du[1] >> 4 is the phase, and du[714:716] is the CRC-16 (tail_fill_audit.crc) of du[:714], big-endian.

Planted edit (protocol section 4.2).  Output tick t takes the plaintext of source tick s(t):
  t <  E                 s = t                                   (before the edit nothing changes)
  delete k, t >= E       s = E + j + k * (j // (P0 - k) + 1),     j = t - E
                         (the k blocks at E + n*P0 .. E + n*P0 + k - 1 are skipped in every pass: period P0 - k)
  insert k, t >= E       n, r = divmod(j, P0 + k); r < k: an inserted 0xBB fill block, else s = E + n*P0 + (r - k)
                         (k fill blocks enter at the start of every pass after E: period P0 + k)
Each output tick is then re-encrypted with the key of its own group t // 3.  A tick is present only when it was
received, its own group is labelled (and not excluded), and its source plaintext is known (source tick received,
source group labelled); an inserted fill block needs only the first two.  The matched null of a cell keeps exactly
the edited cell's present ticks but takes s(t) = t, so it differs from the edited cell only by the edit.
"""
import binascii
from collections import Counter, defaultdict
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[2]

# ----------------------------------------------------------------------------------------------- registered inputs

TOOL = 'scripts/recover_carousel_keys.py'
SALVAGE = 'scripts/salvage_msc_packets.py'
# path: (commit it must equal, git blob id, sha256).  The tool imports the next two; the benchmark salvaged DEV with
# salvage_msc_packets.py at split.json's git_head 9ad95df, and it is unchanged since (its blob is the same at 996bbe4).
FROZEN_CODE = {
    'scripts/recover_carousel_keys.py': ('996bbe4fcee4e075c243f4839feba72b35a8df5c',
                                         'eb5e60d4b96526d2bf410758fe2441a4b28ce48d',
                                         '154ba5f3ec3ea4d9063dff442da202bed745c129160e02046dc0eee67eba6ad1'),
    'scripts/parse_text_records.py': ('996bbe4fcee4e075c243f4839feba72b35a8df5c',
                                      '9a8a451c32cc00110a5151bbaebb0f76801897ea',
                                      'cb724e5c64413d41b2cfbd0289eebe075c9e0c8f336595d3a8ce0041be1be2f6'),
    'scripts/tail_fill_audit.py': ('996bbe4fcee4e075c243f4839feba72b35a8df5c',
                                   'c3d63a4100e30919c7ed10f6754ee1d948a2ce37',
                                   'e488d2448c484e082c2ee1a06d6a1a79cd7aa38abac3db7ee45da9ebf7b09123'),
    'scripts/salvage_msc_packets.py': ('9ad95dfb1ea6dfcfacb09e5d57b712ecd8b32415',
                                       '2033fc98c341fa946c0f470f25cc4bb2fae3d119',
                                       'de976480dc1ba2fa6fc10352c1b8bd40a9a3cf7c9fb8a362f05dfa61754bf77e'),
}
SPLIT = 'examples/nov28/blind-mask-benchmark/split.json'
SPLIT_SHA256 = 'b9708ca4c58bce9f4dddad8ce7d3311bfde53731808b186f25e68d7634bfebeb'
SUSPECT_RECEIPT = 'examples/nov30/a3h/tcx20/results/wrong_key_check.json'
SUSPECT_SHA256 = '67f0a61c546a1d4e050b72ddd33de87adce332c399e9020a87006faab4ccb7a7'
# The two DEV phrase sources.  Pinned by git blob id (from `git ls-tree HEAD -- <path>`, a metadata read; their
# content was not opened or hashed while B0 was designed).  The driver checks, before the tool reads them, that each
# is tracked, unmodified against HEAD and has this blob id, then records its sha256 and its 'tag' field, which must
# equal the file-name tag (contrib/kcbsdrm/scripts/pair_records.py writes items_<TAG>.json with tag=<TAG>).
CORPUS_3205 = 'contrib/kcbsdrm/reference/items_2026-11-25.json'
CORPUS_6140 = 'contrib/kcbsdrm/reference/items_2026-11-25_1246KST_merged.json'
CORPUS_BLOB = {
    CORPUS_3205: 'dd691ca767197592bf7e02494be73e3f564a3713',
    CORPUS_6140: '91947121f87b0e9dc4a5ad4fe58b0fbf28119be1',
}
CORPUS_TAG = {CORPUS_3205: '2026-11-25', CORPUS_6140: '2026-11-25_1246KST_merged'}
# Same window as recover_carousel_keys.SEALED_COUNTER_WINDOWS (sealed TEST captures nov25-2242 .. nov26-1008).
SEALED_WINDOWS = ((43_730_000, 43_772_000),)

# The registered DEV captures (split.json 'dev').  Values are checked against split.json at run time as well.
CAPTURES = (
    dict(id='nov25-0448+0457-3205-hik', short='3205',
         dumps=(('contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin', 1267824,
                 '5d1630fdeb585b343f1d7e6a7134741f39deef3f96ebc714777c348390740be0'),
                ('contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin', 2262612,
                 'c0ff7cfb023c45e065ec3745d90a3accac35aa873f1fa5244906409da36a811e')),
         keys=('contrib/kcbsdrm/keys/keys_2026-11-25.npz',
               '4f09ba2ddf55c9b03a39a5f634bcbbf2d415fcf257e2fcb350724fad38afece8',
               '8cec166f740ab877cc8ad2cda986fbcc79bf6b8184d6f550f68863c58c6c5ec0'),
         groups=1357, candidates=1114, labelled=1104,
         corpus_i1=(CORPUS_6140,), corpus_i2=(CORPUS_3205, CORPUS_6140)),
    dict(id='nov25-1246-6140-merged', short='6140',
         dumps=(('contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin', 1498404,
                 'd25689296e129309890bd6e19518a30a5b3d25599d903c0470d9a38862ebd321'),),
         keys=('contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz',
               '719f10b1570a56b4b32f588adade78e0be32d204e17eeea6ecec0e7f29d6cbe6',
               'fa6dd54ca73b04cb46215c2ee10d5f25ff0d85f74b57f02e2fcd95b4588c3288'),
         groups=682, candidates=586, labelled=582,
         corpus_i1=(CORPUS_3205,), corpus_i2=(CORPUS_3205, CORPUS_6140)),
)
# Reported by 996bbe4's commit message (the only receipt): "leave-one-capture-out seedless runs agree with the
# frozen labels on 623/623 and 365/365 overlapping groups with no wrong key; 50% holdout recovers 423/553 and
# 226/294 held-out groups, none wrong."  623 exceeds the 6140 capture's 582 labels, so 623 is the 3205 capture.
EXPECTED_OVERLAP = {'3205': 623, '6140': 365}
# Denominators of the seeded 50% holdout (seeds were the benchmark labels; B0 loads no seeds).  B0 reports only the
# denominator check and its seedless recovery on the same held-out half (descriptive).
EXPECTED_HOLDOUT_GROUPS = {'3205': 553, '6140': 294}
HOLDOUT_FRACTION = 0.5
HOLDOUT_SALT = 'carousel-holdout'      # the tool's default --holdout-salt

# ----------------------------------------------------------------------------------------------- design constants

KS = (1, 2, 3, 5)
OPS = ('del', 'ins')
FRACTIONS = (0.25, 0.50, 0.75)
SPLIT_FRACTION = 0.50             # the oracle-split arm S (descriptive) is run at this fraction only
MIN_PERIOD_DISTANCE = 60          # as the tool: repeat distances below this are not carousel periods
MIN_SIDE_KEYS = 10                # a cell is evaluable when its matched null has >= this many correct keys per side
HANDLED_RATIO = 0.5               # a side survives when edited correct keys >= this share of the matched null's
TOOL_TIMEOUT_S = 600              # no single tool or salvage run may exceed 10 minutes
TOOL_FLAGS = ('--holdout', '0.5')  # the memo's flag; a no-op without --seeds (protocol section 7, departure 1)
SALVAGE_FLAGS = ('--transport-only', '--save-packets')   # = build_mask_benchmark.assemble_capture's call
FORBIDDEN_FLAGS = ('--allow-sealed-input', '--seeds', '--capture-id', '--evs-check', '--proposal-cache',
                   '--period', '--no-phrases', '--link-rule', '--no-xorlink', '--keep-ambiguous-sources',
                   '--link-any-trusted-source', '--no-seed-audit', '--phrase-exclude', '--min-period-distance',
                   '--rounds', '--holdout-salt', '--split-json')
FILL = np.full(16, 0xBB, np.uint8)
ZERO = np.zeros(16, np.uint8)
TAIL = slice(698, 714)
DU_BYTES = 716


def frac_tag(f):
    """'f25', 'f50', 'f75': avoids digit runs such as 0500 that the tool's path guard refuses."""
    return 'f%02d' % int(round(100 * f))


# ----------------------------------------------------------------------------------------------- hashing and git

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def npz_content_sha256(path):
    """build_mask_benchmark.npz_content_sha256: name, dtype, shape and bytes of every array, sorted by name."""
    h = hashlib.sha256()
    with np.load(path, allow_pickle=False) as d:
        for name in sorted(d.files):
            a = np.ascontiguousarray(d[name])
            h.update(f'{name}|{a.dtype.str}|{a.shape}|'.encode())
            h.update(a.tobytes())
    return h.hexdigest()


def keys_content_sha256(counters, ks):
    """recover_carousel_keys.content_sha256: counters as u32 little-endian || ks (N, 16) u8."""
    return hashlib.sha256(np.asarray(counters, '<u4').tobytes()
                          + np.ascontiguousarray(ks, np.uint8).tobytes()).hexdigest()


def git(*args, root=None):
    return subprocess.run(['git', '-C', str(root or ROOT)] + list(args), capture_output=True, text=True)


def committed_unmodified(rel, root=None):
    """True if rel is tracked, present in HEAD and identical to HEAD in the working tree (run_v2.py pattern)."""
    return (git('ls-files', '--error-unmatch', rel, root=root).returncode == 0 and
            git('cat-file', '-e', 'HEAD:' + rel, root=root).returncode == 0 and
            git('diff', '--quiet', 'HEAD', '--', rel, root=root).returncode == 0)


def check_frozen_code():
    """Each frozen script equals its commit's blob and its recorded sha256.  Returns (ok, receipt)."""
    rows, ok = [], True
    for rel, (commit, blob, sha) in FROZEN_CODE.items():
        at_commit = git('rev-parse', f'{commit}:{rel}').stdout.strip()
        worktree = git('hash-object', rel).stdout.strip()
        got_sha = sha256_file(ROOT/rel) if (ROOT/rel).exists() else None
        good = at_commit == blob and worktree == blob and got_sha == sha
        ok &= good
        rows.append(dict(path=rel, commit=commit, blob_at_commit=at_commit, blob_worktree=worktree,
                         sha256=got_sha, expected_blob=blob, expected_sha256=sha, ok=good))
    return ok, rows


def check_corpus_blob(rel, blob, root=None):
    """Before a corpus file is read: tracked, unmodified against HEAD, HEAD's blob and the working file's blob both
    equal the pinned id.  Returns (ok, receipt row)."""
    head_blob = git('rev-parse', f'HEAD:{rel}', root=root).stdout.strip()
    work_blob = git('hash-object', rel, root=root).stdout.strip()
    unmodified = committed_unmodified(rel, root=root)
    ok = unmodified and head_blob == blob and work_blob == blob
    return ok, dict(path=rel, expected_blob=blob, head_blob=head_blob, worktree_blob=work_blob,
                    committed_unmodified=unmodified, ok=ok)


# ----------------------------------------------------------------------------------------------- CRC and DUs

def crc16(data):
    """tail_fill_audit.crc (CRC-16/X.25 style used by the DUs and text records)."""
    return binascii.crc_hqx(bytes(data), 0xFFFF) ^ 0xFFFF


def with_tail(row, tail):
    """A copy of a DU row with its text tail replaced and its DU CRC recomputed."""
    out = np.array(row, np.uint8, copy=True)
    out[TAIL] = tail
    out[714:716] = list(crc16(out[:714]).to_bytes(2, 'big'))
    return out


def du_crc_ok(row):
    return crc16(row[:714]) == int.from_bytes(bytes(row[714:716]), 'big')


def write_units(path, units):
    """Write {tick: DU row} as a data_units.npz the tool reads (counters u32, phases u8, du (N, 716) u8)."""
    ticks = sorted(units)
    du = (np.stack([units[t] for t in ticks]).astype(np.uint8) if ticks
          else np.zeros((0, DU_BYTES), np.uint8))
    for t, row in zip(ticks, du):
        if row[1] >> 4 != t % 3 or not du_crc_ok(row):
            raise ValueError(f'tick {t}: phase field or DU CRC inconsistent')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, counters=np.array([t // 3 for t in ticks], np.uint32),
                        phases=np.array([t % 3 for t in ticks], np.uint8), du=du)
    return dict(ticks=len(ticks), groups=len({t // 3 for t in ticks}),
                groups_ge2_phases=sum(1 for n in Counter(t // 3 for t in ticks).values() if n >= 2))


def benchmark_groups(packets_npz):
    """build_mask_benchmark.assemble_capture's group set: every counter with any CRC-good packet (packets.npz)."""
    with np.load(packets_npz, allow_pickle=False) as d:
        ticks = d['ticks'].astype(np.int64)
    return {int(c) for c in np.unique(ticks // 3)}


# ----------------------------------------------------------------------------------------------- labels

def in_sealed_window(counters):
    counters = np.asarray(counters, np.int64)
    return int(sum(((counters >= lo) & (counters <= hi)).sum() for lo, hi in SEALED_WINDOWS))


def load_labels(path, sha256, content_sha256, dropped, groups):
    """Labels from a contrib key archive, after the registered checks (protocol section 2.3).

    Order: the file's sha256 is checked before it is opened; its counters are checked against the sealed TEST window
    before its key bytes are read; then its content hash.  As build_mask_benchmark.build_real does, only rows whose
    counter is one of the capture's benchmark groups (`groups`) take part; other rows are counted, never kept.
    candidates = those rows with all 16 bytes crc_supported; L = candidates minus split.json's dropped counters.
    Returns (L, reference, info): reference holds the other in-capture rows (dropped or partially supported) for
    descriptive comparison only.
    """
    got = sha256_file(path)
    if got != sha256:
        raise SystemExit(f'{path}: sha256 {got} != registered {sha256}; refusing to open it')
    with np.load(path, allow_pickle=False) as z:
        counters = z['counters'].astype(np.int64)
        inside = in_sealed_window(counters)
        if inside:
            raise SystemExit(f'{path}: {inside} rows have counters in a sealed TEST window; key bytes not read')
        ks = z['ks'].astype(np.uint8)
        sup = z['crc_supported'].astype(bool)
    content = npz_content_sha256(path)
    if content != content_sha256:
        raise SystemExit(f'{path}: content sha256 {content} != registered {content_sha256}')
    if len(set(counters.tolist())) != len(counters):
        raise SystemExit(f'{path}: duplicate counters')
    dropped = set(int(c) for c in dropped)
    groups = set(int(c) for c in groups)
    full = sup.all(axis=1)
    L, reference = {}, {}
    not_received = candidates = dropped_applied = 0
    for c, k, s, f in zip(counters.tolist(), ks, sup, full):
        if c not in groups:
            not_received += 1
            continue
        candidates += int(f)
        if f and c not in dropped:
            L[c] = k.copy()
        else:
            dropped_applied += int(f and c in dropped)
            reference[c] = dict(key=k.copy(), supported=s.copy(), dropped=c in dropped, full=bool(f))
    info = dict(path=str(path), sha256=got, content_sha256=content, rows=int(len(counters)),
                rows_not_in_capture_groups=not_received, candidates=candidates,
                dropped_registered=len(dropped), dropped_applied=dropped_applied,
                dropped_not_candidates=sorted(dropped - set(L) - {c for c, r in reference.items() if r['full']}),
                labels=len(L))
    return L, reference, info


def holdout_half(labels, received, fraction=HOLDOUT_FRACTION, salt=HOLDOUT_SALT):
    """The groups recover_carousel_keys.holdout_split would hold out had `labels` (restricted to the DU-received
    groups, as the tool restricts seeds) been passed as seeds.  Same hash rule as the tool."""
    seeds = {c for c in labels if c in received}
    return {c for c in seeds
            if int.from_bytes(hashlib.sha256(f'{salt}:{c}'.encode()).digest()[:8], 'big') < fraction * 2 ** 64}


# ----------------------------------------------------------------------------------------------- planted edits

def source_of(t, E, P0, op, k):
    """Source tick whose plaintext lands at output tick t, or None for an inserted fill block (module docstring)."""
    if op is None or k == 0 or t < E:
        return t
    j = t - E
    if op == 'del':
        if not 0 < k < P0:
            raise ValueError('need 0 < k < P0')
        return E + j + k * (j // (P0 - k) + 1)
    if op == 'ins':
        n, r = divmod(j, P0 + k)
        return None if r < k else E + n * P0 + (r - k)
    raise ValueError(f'unknown op {op!r}')


def plaintexts(units, labels):
    """{tick: plaintext} for every received tick of a labelled group."""
    return {t: units[t][TAIL] ^ labels[t // 3] for t in units if t // 3 in labels}


def build_cell(units, labels, E, P0, op, k):
    """Edited capture, its matched null and construction counts.  units: {tick: DU row}; labels: {counter: key}."""
    plain = plaintexts(units, labels)
    edited, null, edited_plain = {}, {}, {}
    n = Counter()
    for t in sorted(units):
        g = t // 3
        if g not in labels:
            n['unlabelled_tick'] += 1
            continue
        s = source_of(t, E, P0, op, k)
        if s is None:
            m = FILL
            n['inserted_present'] += 1
        elif s in plain:
            m = plain[s]
        else:
            n['source_unknown'] += 1
            continue
        edited[t] = with_tail(units[t], m ^ labels[g])
        null[t] = with_tail(units[t], plain[t] ^ labels[g])
        edited_plain[t] = m
    n['present_ticks'] = len(edited)
    n['present_groups'] = len({t // 3 for t in edited})
    return edited, null, edited_plain, dict(n)


def split_at(units, E):
    """Oracle segmentation for arm S: (ticks < E, ticks >= E)."""
    return ({t: r for t, r in units.items() if t < E}, {t: r for t, r in units.items() if t >= E})


def repeat_distances(plain, min_distance=MIN_PERIOD_DISTANCE, lo=None):
    """Histogram of distances from each block to its next identical copy >= min_distance away (fill and zero
    blocks skipped).  With lo, only blocks at ticks >= lo take part."""
    positions = defaultdict(list)
    for t in sorted(plain):
        if lo is not None and t < lo:
            continue
        b = plain[t]
        if np.array_equal(b, FILL) or np.array_equal(b, ZERO):
            continue
        positions[b.tobytes()].append(t)
    hist = Counter()
    for ts in positions.values():
        for i, a in enumerate(ts):
            nxt = next((b for b in ts[i + 1:] if b - a >= min_distance), None)
            if nxt is not None:
                hist[nxt - a] += 1
    return hist


def period_from_plaintext(plain, min_distance=MIN_PERIOD_DISTANCE, lo=None):
    """Most common repeat distance (ties: the smaller), or None; plus the top-8 histogram."""
    hist = repeat_distances(plain, min_distance, lo)
    if not hist:
        return None, []
    best = max(hist.items(), key=lambda kv: (kv[1], -kv[0]))[0]
    return int(best), [[int(d), int(c)] for d, c in hist.most_common(8)]


def edit_point(ticks, f):
    """E = lo + floor(f * (hi - lo + 1)) over the present ticks of the capture's labelled-only null."""
    lo, hi = min(ticks), max(ticks)
    return int(lo + int(np.floor(f * (hi - lo + 1))))


def side_of(counter, E):
    if 3 * counter + 2 < E:
        return 'pre'
    if 3 * counter >= E:
        return 'post'
    return 'straddle'


def planted_period(P0, op, k):
    return P0 if (op is None or k == 0) else (P0 - k if op == 'del' else P0 + k)


def construction_check(edited_plain, E, P0, op, k):
    """The post-edit region's own repeat-distance mode must be the planted period P0 -/+ k when it recurs at all."""
    want = planted_period(P0, op, k)
    got, top = period_from_plaintext(edited_plain, lo=E)
    status = 'not_applicable' if got is None else ('ok' if got == want else 'failed')
    return dict(expected_post_period=int(want), post_period=got, post_histogram_top=top, status=status)


# ----------------------------------------------------------------------------------------------- scoring

def load_keys_npz(path):
    with np.load(path, allow_pickle=False) as z:
        return ([int(c) for c in z['counters']], z['ks'].astype(np.uint8),
                [str(p) for p in z['provenance']], str(z['content_sha256']))


def score_keys(path, truth, E=None, suspect=(), subset=None):
    """Score a tool keys.npz against truth {counter: key}.  A key on a truth counter that differs in any byte is
    wrong.  With E, also split by side of the edit point (pre, straddle, post).  With subset (a set of counters),
    also report the keys on that subset (the held-out half)."""
    counters, ks, prov, content = load_keys_npz(path)
    if keys_content_sha256(counters, ks) != content:
        raise ValueError(f'{path}: content_sha256 does not match its arrays')
    suspect = set(suspect)
    out = dict(keys=len(counters), in_truth=0, agree=0, wrong=0, outside_truth=0, content_sha256=content,
               by_provenance={}, wrong_list=[])
    sides = {s: dict(keys=0, agree=0, wrong=0) for s in ('pre', 'straddle', 'post')} if E is not None else None
    sub = dict(groups=len(subset), recovered=0, agree=0, wrong=0) if subset is not None else None
    for c, key, p in zip(counters, ks, prov):
        bp = out['by_provenance'].setdefault(p, dict(keys=0, agree=0, wrong=0, outside_truth=0))
        bp['keys'] += 1
        if c not in truth:
            out['outside_truth'] += 1
            bp['outside_truth'] += 1
            continue
        out['in_truth'] += 1
        ok = bool(np.array_equal(key, truth[c]))
        out['agree' if ok else 'wrong'] += 1
        bp['agree' if ok else 'wrong'] += 1
        if not ok:
            out['wrong_list'].append(dict(counter=int(c), provenance=p,
                                          bytes_differing=int((key != truth[c]).sum()), suspect=c in suspect))
        if sides is not None:
            s = sides[side_of(c, E)]
            s['keys'] += 1
            s['agree' if ok else 'wrong'] += 1
        if sub is not None and c in subset:
            sub['recovered'] += 1
            sub['agree' if ok else 'wrong'] += 1
    if sides is not None:
        out['by_side'] = sides
    if sub is not None:
        out['subset'] = sub
    return out


def compare_outside(path, truth, reference):
    """Descriptive: tool keys on groups outside truth, compared with the key file's other in-capture rows (dropped
    or partially supported).  Never counted as right or wrong."""
    counters, ks, _, _ = load_keys_npz(path)
    n = Counter()
    for c, key in zip(counters, ks):
        if c in truth:
            continue
        ref = reference.get(c)
        if ref is None:
            n['no_key_file_row'] += 1
            continue
        kind = 'dropped' if ref['dropped'] else 'partial'
        sup = ref['supported']
        same = bool(np.array_equal(key[sup], ref['key'][sup]))
        n[f'{kind}_{"agree" if same else "disagree"}_on_supported_bytes'] += 1
    return dict(n)


def tool_summary(report):
    """The fields of a tool report.json that B0 records."""
    period = report.get('period', {}) or {}
    p = period.get('period')
    rec = period.get('gate_a_recurring_records') or {}
    ctl = period.get('gate_a_controls') or {}
    at_p = rec.get(str(p)) if p is not None else None
    best_ctl = max(ctl.values()) if ctl else None
    best_off = (max(ctl, key=lambda o: (ctl[o], o)) if ctl else None)
    signature_m = bool(report.get('status') == 'no_confirmed_period' and at_p and best_ctl is not None
                       and best_ctl >= 0.5 * at_p)
    xl = report.get('xorlink', {}) or {}
    out = report.get('output', {}) or {}
    return dict(status=report.get('status'), received_groups=report.get('received_groups'),
                proposals=report.get('proposals'), proposals_by_class=report.get('proposals_by_class'),
                period=p, confirmed=period.get('confirmed'), period_reason=period.get('reason'),
                recurring_at_period=at_p, controls=ctl, best_control=best_ctl, best_control_offset=best_off,
                candidates_recurring=rec, distance_histogram_top=period.get('distance_histogram_top'),
                signature_m=signature_m,
                xorlink_blocked=xl.get('blocked'), xorlink_links=xl.get('links'),
                keys=out.get('keys'), by_provenance=out.get('by_provenance'),
                content_sha256=out.get('content_sha256'),
                seeds=report.get('seeds'), holdout_block=('holdout' in report),
                corpus_files=[f.get('path') for f in (report.get('corpus', {}) or {}).get('files', [])],
                corpus_phrases=(report.get('corpus', {}) or {}).get('phrases'),
                inputs=report.get('inputs'), git_head=report.get('git_head'))


def planted_control(summary, planted):
    """Which period the tool chose relative to P0 and the planted period, and the control count at the other one
    when it lies within the tool's +-3 controls (the session-M mechanism).  Descriptive."""
    p = summary.get('period')
    if p is None or planted is None:
        return dict(chose_planted=None, offset_to_planted=None, control_at_planted=None)
    return dict(chose_planted=(p == planted), offset_to_planted=planted - p,
                control_at_planted=(summary.get('controls') or {}).get(f'{planted - p:+d}'))


def classify_cell(edit_score, null_score, min_side=MIN_SIDE_KEYS, ratio=HANDLED_RATIO, construction='ok'):
    """Protocol section 5.3: WRONG / NOT_EVALUABLE / HANDLED / ONE_SIDED / FAILED for one planted-edit cell."""
    if edit_score['wrong'] or null_score['wrong']:
        return 'WRONG', {}
    if construction == 'failed':
        return 'NOT_EVALUABLE', dict(reason='construction check failed')
    n_pre, n_post = null_score['by_side']['pre']['agree'], null_score['by_side']['post']['agree']
    if n_pre < min_side or n_post < min_side:
        return 'NOT_EVALUABLE', dict(reason=f'matched null has {n_pre} pre / {n_post} post correct keys (< {min_side})')
    r_pre = edit_score['by_side']['pre']['agree'] / n_pre
    r_post = edit_score['by_side']['post']['agree'] / n_post
    good = (r_pre >= ratio) + (r_post >= ratio)
    cls = {2: 'HANDLED', 1: 'ONE_SIDED', 0: 'FAILED'}[good]
    return cls, dict(ratio_pre=r_pre, ratio_post=r_post)


def suspects_from_receipt(path):
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    return {int(c): v.get('capture') for c, v in d['groups'].items()}
