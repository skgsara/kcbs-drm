"""Shared helpers of the step-8a tests (LISTEN generator, phase select). Not a test module.

What lives here
  * byte-level constants and a few functions written independently of the code under test (the class of a mode byte, the counter span
    of a programme in integer arithmetic), so that the tests assert against the spec's words and not against the implementation;
  * a builder of replay-output trees (keys, units, groups, labels, report.json) for synthetic groups, and of a temporary local git
    repository that tracks the block manifests, session-manifest.json and listen-manifest.json (the tracked-and-unchanged checks of
    2.2 item 2 read git; nothing here touches the real repository);
  * the "tile" programme: 25-group tiles of which the first 8 are one eligible window and the rest are S6 rows, so that the number
    of selectable windows of a programme (n_p) and the gap and fill of each are fixed by construction;
  * rows of units_<kHz>.npz that are not held (a group's `late` rows: a copy after the cutoff, or dropped by a conflict), which real
    data has and the generator must ignore (2.3, 7.1), and mutators of the written units file and groups csv (units_held, units_drop_row,
    csv_set) that keep the sidecar consistent, so that only the cross-file build check B6 can see them;
  * the csv `held` column: equal to `admitted` by default, a superset of it (the phases of the late rows too, as real replay output has it)
    for a group made with csv_held_late; groups whose keys row and csv accepted bit contradict their status (with_accepted_bit).

Development data only (work/devsets, results/spec-evidence); no registered data, no network, no audio.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = HERE.parents[3]
for _p in (str(M1), str(REPO / 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FIX_LISTEN = M1 / 'results' / 'spec-evidence' / 'listen'
SPEC = M1 / 'LISTEN-SESSION-SPEC.md'
ANALYSIS_SPEC = M1 / 'ANALYSIS-SPEC.md'
SPEC_SHA = hashlib.sha256(ANALYSIS_SPEC.read_bytes()).hexdigest()

from m1lib import clock, contract, detnpz, groups, interface, keys  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402

# the spec's numbers, typed here (ANALYSIS-SPEC 1.4, LISTEN-SESSION-SPEC 6.1)
T_REF_MS = 1795934381232
C_REF = 44000000
W_MS = 300000

# mode bytes (LISTEN-SESSION-SPEC 2.1 and 6.3): ACELP/INACTIVE 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF
TCX, HQ, ACELP = 0xFC, 0xF8, 0x60
OTHER_BYTE = 0x30


def naive_class(m):
    """The word class of a mode byte as the spec writes it (independent of mode_mix.classify): 'acelp', 'hq', 'tcx', 'other'."""
    if 0x50 <= m <= 0x9F:
        return 'acelp'
    if 0xF8 <= m <= 0xFB:
        return 'hq'
    if m >= 0xFC:
        return 'tcx'
    return 'other'


def counter_span(start_utc, windows):
    """(c_lo, c_hi) of 6.1 in integer arithmetic: c_lo = C_REF + ceil((start_ms - T_REF_MS) / 1200), c_hi = c_lo + 250 windows - 1."""
    import calendar
    import time
    secs = calendar.timegm(time.strptime(start_utc, '%Y-%m-%dT%H:%M:%SZ'))
    start_ms = 1000 * secs
    c_lo = C_REF + -((-(start_ms - T_REF_MS)) // 1200)
    return c_lo, c_lo + 250 * windows - 1


def mm():
    return clock._mode_mix()


def modes60(base=TCX, plant=()):
    """60 mode bytes (3 units x 20 words; word w = 20 p + j, role = w mod 4). plant: a list of (role, byte): the k-th planted word of a role
    goes to the k-th word of that role (w = role, role + 4, ...)."""
    m = np.full(60, base, np.uint8)
    used = [0, 0, 0, 0]
    for role, byte in plant:
        m[role + 4 * used[role]] = byte
        used[role] += 1
    return m


def make_du(modes, phase):
    """716 bytes of unit `phase` with the clear mode bytes of its 20 words in place and every other byte a fixed filler."""
    du = np.full(contract.DU_BYTES, 0x11, np.uint8)
    du[mm().POS] = np.asarray(modes, np.uint8)[20 * phase:20 * phase + 20]
    return du


# ----------------------------------------------------------------------------------------------------------------
# group specs: dicts
#   counter, status 'S1'..'S7', stratum 'hi' | 'lo' | 'idle' (S1 only), modes (60,), phases (held and admitted phases), edge, mixed_rx
# ----------------------------------------------------------------------------------------------------------------
def grp(counter, status='S1', stratum='hi', modes=None, phases=None, edge=0, mixed_rx=0, margin8=None, late=(), csv_held_late=False):
    """late: ((phase, in_time), ...): rows of units_<kHz>.npz that are NOT held (held false, du None, bytes zero): a copy that arrived
    after the cutoff (in_time false) or was dropped by a conflict (in_time true). They are not admitted units and never in `phases`.
    csv_held_late: the `held` column of groups_<kHz>.csv also has the bits of the late rows (held a superset of admitted, as the replay
    writes it when a copy exists that was not admitted); False: held equals admitted."""
    if phases is None:
        phases = (0, 1, 2) if status in ('S1', 'S2') else ()
    late = tuple((int(p), bool(t)) for p, t in late)
    assert not {p for p, _ in late} & set(phases), 'a phase is either admitted or a late row'
    return dict(counter=int(counter), status=status, stratum=stratum, modes=modes if modes is not None else modes60(),
                phases=tuple(phases), edge=edge, mixed_rx=mixed_rx, margin8=margin8, record=None, du=None, late=late,
                csv_held_late=bool(csv_held_late))


def with_accepted_bit(g, accepted):
    """The group dict g (status S1 or S2) with a keys row and a csv accepted column that both say `accepted`, whatever the status of the
    group: the two files agree with each other and contradict the status written in the csv (S1 iff accepted, build check B6)."""
    g = dict(g)
    g['record'] = _record(dict(g, record=None, status='S1' if accepted else 'S2'))
    return g


def _m8(g):
    if g['margin8'] is not None:
        return np.float32(g['margin8'])
    return {'hi': np.float32(40.0), 'lo': np.float32(3.0), 'idle': np.float32(np.inf)}[g['stratum']]


def _record(g):
    if g.get('record') is not None:
        return g['record']
    acc = g['status'] == 'S1'
    c = g['counter']
    if acc:
        idle = g['stratum'] == 'idle'
        m5 = np.float32(np.inf) if idle else np.float32(40.0)
        return keys.GroupKey(counter=c, ks=bytes([c % 251] * 16), accepted=True, choice=0, alt_choice=-1, rescue=0, margin5=m5,
                             margin8=_m8(g), margin5_f64=float(m5), prov='idle' if idle else 'text', prev_used=False,
                             t_complete_ns=1796000000000000000 + c, flags=(), ncands=1)
    return keys.GroupKey(counter=c, ks=bytes([c % 251] * 16), accepted=False, choice=-1, alt_choice=-1, rescue=0,
                         margin5=np.float32(0.5), margin8=np.float32(0.5), margin5_f64=0.5, prov='text', prev_used=False,
                         t_complete_ns=1796000000000000000 + c, flags=(), ncands=1)


def _sidecar_cells(khz):
    out = []
    for site in ('jl1edu', 'edo'):
        h = lambda tag: hashlib.sha256(('s8a|%s|%s' % (site, tag)).encode()).hexdigest()  # noqa: E731
        out.append(dict(stem='%s-%d-20261206T180000Z' % (site, khz), wav_sha256=h('wav'), receipt_sha256=h('rc'),
                        timing_csv_sha256=None, data_units_npz_sha256=h('du'), msc_bin_sha256=h('msc')))
    return out


def group_rows(gs):
    rows = []
    for g in sorted(gs, key=lambda g: g['counter']):
        c = g['counter']
        bits = sum(1 << p for p in g['phases'])
        held = bits | (sum(1 << p for p, _ in g['late']) if g.get('csv_held_late') else 0)
        base = dict(counter=c, window_ms=(T_REF_MS + 1200 * (c - C_REF)) // W_MS * W_MS, edge=g['edge'], status=g['status'], held=held,
                    admitted=bits, mixed_rx=g['mixed_rx'])
        if g['status'] in ('S1', 'S2'):
            r = _record(g)
            base.update(t_complete_ns=r.t_complete_ns, prev_used=0, prov=r.prov, margin5=r.margin5, margin8=r.margin8,
                        choice=r.choice, accepted=int(r.accepted), alt_choice=r.alt_choice, rescue=r.rescue)
        else:
            base.update(prov='', accepted=0)
        rows.append(base)
    return rows


def write_frequency(out_dir, khz, gs, programmes, spec_sha=SPEC_SHA, *, valid=True, partial=False, reasons=(), labels=True,
                    mutate=(), constants=None, stage='done', prebuilt=None):
    """Write the replay output of one frequency into out_dir (must exist) and return its report.json entry. gs: group dicts; programmes:
    [{start_utc, windows, minutes, label}]. valid False / partial True write the entry only (partial: no file at all, as 6.4 of the
    analysis spec says; valid false: the files and labels exist). mutate: callables (out_dir, khz) -> None applied to the written files before
    they are hashed (a hash after the mutation is what report.json lists, so a mutation models a replay that wrote that file)."""
    out_dir = Path(out_dir)
    if partial:
        outs = {}
        if labels == 'partial':           # a partial frequency whose labels file exists and is listed (the spec does not say it cannot)
            name = 'labels_%d.json' % khz
            raw = contract.dumps_json({'windows': [], 'programmes': list(programmes), 'thresholds': {}}).encode('ascii')
            (out_dir / name).write_bytes(raw)
            outs[name] = contract.sha256_bytes(raw)
        return {'valid': bool(valid), 'reasons': list(reasons), 'partial': True, 'stage': 'timing', 'outputs': outs, 'checks': {},
                'totals': {}}
    if prebuilt is not None:                  # copy the files of an earlier write_frequency (src_dir, its entry) instead of writing them again
        import shutil
        src, tmpl = prebuilt
        for name in tmpl['outputs']:
            shutil.copyfile(Path(src) / name, out_dir / name)
        for fn in mutate:
            fn(out_dir, khz)
        outputs = {name: contract.sha256_file(out_dir / name) for name in tmpl['outputs']}
        return {'valid': bool(valid), 'reasons': list(reasons), 'partial': False, 'stage': stage, 'outputs': outputs, 'checks': {},
                'totals': {}}
    gs = sorted(gs, key=lambda g: g['counter'])
    recs = [_record(g) for g in gs if g['status'] in ('S1', 'S2')]
    unit_rows = []
    for g in gs:
        for p in g['phases']:
            du = g['du'][p] if g.get('du') is not None else make_du(g['modes'], p)
            unit_rows.append((g['counter'], p, bytes(du), True))
        for p, in_time in g.get('late', ()):                 # a row for every (counter, phase) with any copy: held false, no bytes
            unit_rows.append((g['counter'], p, None, in_time))
    outputs = interface.write_frequency_block(out_dir, khz, recs, unit_rows, group_rows(gs), _sidecar_cells(khz), None, spec_sha)
    if labels:
        name = 'labels_%d.json' % khz
        raw = contract.dumps_json({'windows': [], 'programmes': list(programmes), 'thresholds': {'MIN_WORDS': 2000}}).encode('ascii')
        (out_dir / name).write_bytes(raw)
        outputs[name] = contract.sha256_bytes(raw)
    for fn in mutate:
        fn(out_dir, khz)
    outputs = {name: contract.sha256_file(out_dir / name) for name in outputs}
    return {'valid': bool(valid), 'reasons': list(reasons), 'partial': False, 'stage': stage, 'outputs': outputs, 'checks': {},
            'totals': {}}


# --- mutations of written files ---------------------------------------------------------------------------------
def drop_groups_column(column):
    def fn(out_dir, khz):
        p = Path(out_dir) / ('groups_%d.csv' % khz)
        lines = p.read_text().rstrip('\n').split('\n')
        cols = lines[0].split(',')
        keep = [i for i, c in enumerate(cols) if c != column]
        p.write_text('\n'.join(','.join(line.split(',')[i] for i in keep) for line in lines) + '\n')
    return fn


def legacy_choice_row(index=0):
    """A keys file with a row of choice > 0 (a legacy batch-format file)."""
    def fn(out_dir, khz):
        p = Path(out_dir) / ('keys_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        a['choice'] = a['choice'].copy()
        a['choice'][index] = 2
        detnpz.write_npz(p, a)
    return fn


def drop_keys_field(name):
    def fn(out_dir, khz):
        p = Path(out_dir) / ('keys_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k] for k in z.files if k != name}
        detnpz.write_npz(p, a)
    return fn


def drop_keys_row(counter):
    """Remove the keys row of one counter (a complete_in group without a keys row)."""
    def fn(out_dir, khz):
        p = Path(out_dir) / ('keys_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        keep = a['counters'] != counter
        detnpz.write_npz(p, {k: v[keep] for k, v in a.items()})
    return fn


def keys_accepted(counter, value):
    """Rewrite the accepted flag of one keys row only (the csv keeps its own bit: a contradiction between the two files)."""
    def fn(out_dir, khz):
        p = Path(out_dir) / ('keys_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        i = int(np.flatnonzero(a['counters'] == counter)[0])
        a['accepted'] = a['accepted'].copy()
        a['accepted'][i] = value
        detnpz.write_npz(p, a)
    return fn


def units_edit(edit):
    """Rewrite units_<kHz>.npz through edit(arrays) (a dict of writable arrays: counters, phases, du, held, in_time) and the npz_sha256 of
    the sidecar with it, so that only the cross-file checks (B6) can see the change."""
    def fn(out_dir, khz):
        p = Path(out_dir) / ('units_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k].copy() for k in z.files}
        edit(a)
        detnpz.write_npz(p, a)
        sp = Path(out_dir) / ('units_%d.json' % khz)
        d = json.loads(sp.read_text())
        d['npz_sha256'] = contract.sha256_file(p)
        sp.write_text(contract.dumps_json(d))
    return fn


def units_held(counter, phase, held):
    """Set the held bit of one row of units_<kHz>.npz (cleared: the bytes are zeroed; set: a filler unit, in_time true)."""
    def edit(a):
        i = int(np.flatnonzero((a['counters'] == counter) & (a['phases'] == phase))[0])
        a['held'][i] = bool(held)
        a['in_time'][i] = True if held else a['in_time'][i]
        a['du'][i] = 0x11 if held else 0
    return units_edit(edit)


def units_drop_row(counter, phase):
    """Remove one row of units_<kHz>.npz."""
    def edit(a):
        keep = ~((a['counters'] == counter) & (a['phases'] == phase))
        for k in list(a):
            a[k] = a[k][keep]
    return units_edit(edit)


def csv_set(counter, column, value):
    """Rewrite one cell of groups_<kHz>.csv."""
    def fn(out_dir, khz):
        gp = Path(out_dir) / ('groups_%d.csv' % khz)
        lines = gp.read_text().rstrip('\n').split('\n')
        cols = lines[0].split(',')
        for k, line in enumerate(lines[1:], 1):
            f = line.split(',')
            if int(f[cols.index('counter')]) == counter:
                f[cols.index(column)] = str(value)
                lines[k] = ','.join(f)
        gp.write_text('\n'.join(lines) + '\n')
    return fn


def sidecar_cutoff(cutoff):
    def fn(out_dir, khz):
        p = Path(out_dir) / ('units_%d.json' % khz)
        d = json.loads(p.read_text())
        d['cutoff'] = cutoff
        p.write_text(contract.dumps_json(d))
    return fn


def keys_margin8(counter, value):
    """Rewrite the margin8 of one keys row (and the groups csv text of that counter) to the float32 `value`."""
    def fn(out_dir, khz):
        p = Path(out_dir) / ('keys_%d.npz' % khz)
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        i = int(np.flatnonzero(a['counters'] == counter)[0])
        a['margin8'] = a['margin8'].copy()
        a['margin8'][i] = np.float32(value)
        detnpz.write_npz(p, a)
        gp = Path(out_dir) / ('groups_%d.csv' % khz)
        lines = gp.read_text().rstrip('\n').split('\n')
        cols = lines[0].split(',')
        for k, line in enumerate(lines[1:], 1):
            f = line.split(',')
            if int(f[cols.index('counter')]) == counter:
                f[cols.index('margin8')] = contract.margin_text(np.float32(value))
                lines[k] = ','.join(f)
        gp.write_text('\n'.join(lines) + '\n')
    return fn


def dec4_groups():
    """The 552 complete groups of the Dec-4 merged pair (6140 kHz, speech content; development data, as DRY-1 of ROLE1-TRUTH-SPEC 6.11 and
    the step-2 tests use it): keys fields from results/spec-evidence/role1/keys_dec4merged.csv, units from the merged transports under
    work/reflabel/keyed. S1 iff accepted, else S2; mixed_rx from the fixture. Returns None when the transports are not restored."""
    import step2_support as S2
    if S2.dev_data_missing():
        return None
    recs, rows = S2.records_from_keys_fixture()
    store = S2.merged_store()
    out = []
    for rec, fx in zip(recs, rows):
        g = grp(rec.counter, 'S1' if rec.accepted else 'S2', 'hi', phases=(0, 1, 2), mixed_rx=int(fx['mixed_rx']))
        g['record'] = rec
        g['du'] = np.stack([np.frombuffer(bytes(store.get_unit(rec.counter, p)), np.uint8) for p in range(3)])
        out.append(g)
    return out


# ----------------------------------------------------------------------------------------------------------------
# tile programmes
# ----------------------------------------------------------------------------------------------------------------
def tile(n_s2=0, a1=0, stratum='hi', a2=0, a3=0):
    """One eligible window of 8 groups: pos 0 S1, then n_s2 S2 groups (positions 1..n_s2), the rest S1; every S1 group carries a1 ACELP
    role-1 words, a2 role-2 and a3 role-3 (mode byte 0x60), every other word TCX20. gap_words = 60 n_s2, fill_slots = a1 (8 - n_s2) when
    the stratum is hi or idle."""
    assert 0 <= n_s2 <= 4
    return dict(n_s2=n_s2, a1=a1, a2=a2, a3=a3, stratum=stratum)


def programme_groups(c_lo, windows, tiles):
    """The group dicts of the counters c_lo .. c_lo + 250 windows - 1: tile k (a key of `tiles`) occupies c_lo + 25 k .. + 7, every other
    counter of the span is an S6 row with no unit. At most 10 tiles per window of the programme, so a programme with n_p tiles has
    n_p selectable windows (every eligible window is a tile start; two tiles are 25 groups apart)."""
    out = []
    for o in range(250 * windows):
        c = c_lo + o
        k, pos = divmod(o, 25)
        t = tiles.get(k)
        if t is None or pos >= 8:
            out.append(grp(c, 'S6'))
            continue
        if pos == 0 or pos > t['n_s2']:
            plant = [(1, ACELP)] * t['a1'] + [(2, ACELP)] * t['a2'] + [(3, ACELP)] * t['a3']
            out.append(grp(c, 'S1', t['stratum'], modes60(plant=plant)))
        else:
            out.append(grp(c, 'S2'))
    return out


def tiles_n(n, **kw):
    """n identical tiles at the tile indices 0..n-1."""
    return {k: tile(**kw) for k in range(n)}


def programme_entry(start_utc, windows, minutes, label):
    return {'start_utc': start_utc, 'windows': windows, 'minutes': minutes, 'label': label}


# ----------------------------------------------------------------------------------------------------------------
# a night: blocks in a temporary git repository, outputs outside it
# ----------------------------------------------------------------------------------------------------------------
def _git_env():
    env = dict(os.environ)
    env['GIT_CONFIG_NOSYSTEM'] = '1'
    env['GIT_CONFIG_GLOBAL'] = os.devnull
    return env


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-c',
                           'commit.gpgsign=false'] + list(args), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env=_git_env())


def jwrite(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(contract.dumps_json(obj).encode('ascii'))


class Night:
    """blocks: {block_id: {khz: freq}} where freq is a dict with the arguments of write_frequency: gs, programmes and the options
    (valid, partial, reasons, labels, mutate). report_constants: override of the constants of every report (a LAMBDA_MS test).
    The repository root is tmp_path/'repo' (tracked: the block manifests, session-manifest.json, listen-manifest.json), the output root
    tmp_path/'out' (OUTROOT/<block_id>/...). untracked_manifest: block ids whose manifest is written but not added. listen_blocks:
    the block ids of listen-manifest.json (default every block, the rest omitted with a reason). untracked_session / untracked_listen: the
    session-manifest.json / listen-manifest.json is written but not tracked."""

    def __init__(self, tmp_path, blocks, *, report_constants=None, untracked_manifest=(), listen_blocks=None, commit=True,
                 spec_sha=SPEC_SHA, untracked_session=False, report_spec_sha=None, untracked_listen=False):
        self.tmp = Path(tmp_path)
        self.repo = self.tmp / 'repo'
        self.out = self.tmp / 'out'
        self.m1 = self.repo / 'examples' / 'dec05' / 'm1-capture'
        self.spec_sha = spec_sha
        self.blocks = blocks
        self.repo.mkdir(parents=True)
        git(self.repo, 'init', '-q')
        self.m1.mkdir(parents=True)
        (self.m1 / 'LISTEN-SESSION-SPEC.md').write_bytes(SPEC.read_bytes())
        self.manifest_sha, self.report_sha, self.entries = {}, {}, {}
        for bid, freqs in blocks.items():
            mpath = self.m1 / 'blocks' / bid / 'manifest.json'
            jwrite(mpath, {'block_id': bid, 'frequencies_khz': sorted(freqs)})
            self.manifest_sha[bid] = contract.sha256_file(mpath)
            bdir = self.out / bid
            bdir.mkdir(parents=True)
            entries = {}
            for khz, f in sorted(freqs.items()):
                kw = {k: v for k, v in f.items() if k not in ('gs', 'programmes')}
                entries[str(khz)] = write_frequency(bdir, khz, f.get('gs', ()), f.get('programmes', ()), report_spec_sha or spec_sha, **kw)
            consts = dict(contract.CONSTANTS) if report_constants is None else dict(report_constants)
            jwrite(bdir / 'report.json', {'spec_sha256': report_spec_sha or spec_sha, 'constants': consts, 'pins': {}, 'canary': {},
                                          'frequencies': entries})
            self.report_sha[bid] = contract.sha256_file(bdir / 'report.json')
        self.session_path = self.m1 / 'results' / 'session' / 'session-manifest.json'
        self.listen_path = self.m1 / 'results' / 'listen' / 'listen-manifest.json'
        self.untracked = set(untracked_manifest)
        self.untracked_session = untracked_session
        self.untracked_listen = untracked_listen
        self.listen_blocks = list(blocks) if listen_blocks is None else list(listen_blocks)
        self.write_session()
        self.write_listen()
        if commit:
            self.commit_all()

    def block_list(self, ids):
        return [{'block_id': b, 'manifest_sha256': self.manifest_sha[b], 'report_sha256': self.report_sha[b]} for b in ids]

    def write_session(self, spec_sha=None):
        jwrite(self.session_path, {'version': 1, 'spec_sha256': spec_sha or self.spec_sha, 'blocks': self.block_list(self.blocks)})
        self.session_sha = contract.sha256_file(self.session_path)

    def write_listen(self, session_sha=None, blocks=None, omitted=None, spec_sha=None):
        ids = self.listen_blocks if blocks is None else blocks
        om = omitted if omitted is not None else [{'block_id': b, 'reason': 'test: omitted'} for b in self.blocks if b not in ids]
        jwrite(self.listen_path, {'version': 1, 'session_manifest_sha256': session_sha or self.session_sha,
                                  'analysis_spec_sha256': spec_sha or self.spec_sha, 'blocks': blocks_as(self, ids), 'omitted': om})

    def commit_all(self):
        git(self.repo, 'add', '-A')
        for bid in self.untracked:
            git(self.repo, 'rm', '-q', '--cached', '-r', '--', str((self.m1 / 'blocks' / bid).relative_to(self.repo)))
        if self.untracked_session:
            git(self.repo, 'rm', '-q', '--cached', '--', str(self.session_path.relative_to(self.repo)))
        if self.untracked_listen:
            git(self.repo, 'rm', '-q', '--cached', '--', str(self.listen_path.relative_to(self.repo)))
        git(self.repo, 'commit', '-q', '-m', 'night')

    def read(self, **kw):
        from m1lib import listen_inputs as LI
        return LI.read_inputs(self.repo, self.out, **kw)

    def commit_one(self, path, message='edit'):
        git(self.repo, 'add', '--', str(Path(path).relative_to(self.repo)))
        git(self.repo, 'commit', '-q', '-m', message)


def blocks_as(night, ids):
    return night.block_list(ids)


def flip_byte(path, offset=-1):
    b = bytearray(Path(path).read_bytes())
    b[offset] ^= 0x01
    Path(path).write_bytes(bytes(b))


# ----------------------------------------------------------------------------------------------------------------
# tables and programmes without files (the pass-1 functions take objects)
# ----------------------------------------------------------------------------------------------------------------
def table_of(gs):
    """A GroupTable from group dicts, built from the raw python structures (not through the files)."""
    from m1lib import listen_groups as G
    gs = sorted(gs, key=lambda g: g['counter'])
    strat = {'hi': G.STRATUM_HI, 'idle': G.STRATUM_IDLE, 'lo': G.STRATUM_LO}
    ucs, udu = [], []
    for g in gs:
        for p in g['phases']:
            ucs.append(g['counter'])
            udu.append(g['du'][p] if g.get('du') is not None else make_du(g['modes'], p))
    return G.GroupTable.build([g['counter'] for g in gs], [int(g['status'][1:]) for g in gs], [bool(g['edge']) for g in gs],
                              [strat[g['stratum']] if g['status'] == 'S1' else 0 for g in gs], [bool(g['mixed_rx']) for g in gs], ucs,
                              np.array(udu, np.uint8).reshape(-1, contract.DU_BYTES))


def synth_programme(block, khz, start_utc, label, minutes, tiles, windows=1):
    """A listen_select.Programme over a table built from `tiles` (see programme_groups): the number of selectable windows is len(tiles)."""
    from m1lib import listen_select as LS
    c_lo, _ = counter_span(start_utc, windows)
    gs = programme_groups(c_lo, windows, tiles)
    table = table_of(gs)
    adm = [g['counter'] for g in gs if g['phases']]
    ref = LS.BlockRef(table, int(table.counters[0]), int(table.counters[-1]), np.array(adm, np.int64))
    return LS.programme_from_table(block, khz, programme_entry(start_utc, windows, minutes, label), ref)
