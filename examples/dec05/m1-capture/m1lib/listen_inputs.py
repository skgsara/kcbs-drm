"""The input stage of the LISTEN generator (LISTEN-SESSION-SPEC.md section 2, build check B15): what is read, what is refused.

Reads only replay outputs (ANALYSIS-SPEC 6.2: report.json, groups_<kHz>.csv, keys_<kHz>.npz, units_<kHz>.npz and .json,
labels_<kHz>.json), the committed block manifests, results/session/session-manifest.json and results/listen/listen-manifest.json.
Never IQ, never the receiver, never audio.

Run-level refusals (Refusal with run_level True: the build stops, nothing is written for the owner), 2.2 items 2 to 4:
  session_manifest_missing / session_manifest_malformed   results/session/session-manifest.json absent or not of the shape of 4.9
  manifest_mismatch    a manifest (session, listen or block) that is not committed or differs from HEAD or from the hash another file
                       names; a block of listen-manifest.json missing from session-manifest.json or differing in manifest_sha256 or
                       report_sha256; a block whose report.json or output file differs from the hash the manifest or report.json
                       names; a report produced against another spec sha256 than the one pinned in listen-manifest.json; a
                       listen-manifest.json that is not a partition of the blocks of session-manifest.json (blocks + omitted);
                       replay files that contradict each other (build check B6: accepted bit, admitted units); the detail
                       key `what` names the cause (the spec names no reason id for items 2 and 4: spec issue)
  constants_mismatch   report.json constants (LAMBDA_MS included), the ACCEPT_MARGIN of the frozen module, the units sidecar cutoff
Frequency-block refusals (the other blocks and frequencies are read as usual; the frequency-block is listed with its reasons,
its programmes count as unused with reason frequency_invalid and as part of K), 2.2 items 1, 5, 6:
  valid_false, partial, legacy_choice, missing_column_mixed_rx (and the other reasons m1lib.interface.read_frequency_block names:
  missing_column_<name> for the other required columns, margin8_missing, units_incomplete)

The reader of the files is m1lib.interface.read_frequency_block (step 2, accepted); this module adds the committed-and-unchanged
checks of 2.2 item 2, the manifests of 2.3, the cross-file checks of B6 and the per-group tables of m1lib.listen_groups.

Importing this module has no side effects; git is called (read-only: rev-parse, cat-file, diff, show) only by GitView methods.
"""
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import constants as C
from . import contract, interface, keys
from . import listen_constants as K
from . import listen_groups as G
from .contract import Refusal


# ----------------------------------------------------------------------------------------------------------------
# git (read-only)
# ----------------------------------------------------------------------------------------------------------------
class GitView:
    """The few read-only git questions 2.2 asks about a repository root: HEAD, is a path in HEAD, does the working file equal
    HEAD. Nothing is fetched, written, staged or committed."""

    def __init__(self, root):
        self.root = Path(root)

    def _run(self, *args):
        try:
            return subprocess.run(['git', '-C', str(self.root), '-c', 'core.quotepath=off'] + list(args),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        except OSError as e:
            raise Refusal(['manifest_mismatch'], {'what': 'git is not available', 'error': str(e)}, run_level=True)

    def head(self):
        r = self._run('rev-parse', 'HEAD')
        if r.returncode != 0:
            raise Refusal(['manifest_mismatch'], {'what': 'not a git repository with a HEAD commit', 'root': str(self.root)},
                          run_level=True)
        return r.stdout.decode('ascii').strip()

    def in_head(self, rel):
        return self._run('cat-file', '-e', 'HEAD:%s' % rel).returncode == 0

    def same_as_head(self, rel):
        """True iff the working file (and the index) equal the blob of HEAD."""
        return self._run('diff', '--quiet', 'HEAD', '--', rel).returncode == 0

    def blob(self, rel):
        r = self._run('show', 'HEAD:%s' % rel)
        if r.returncode != 0:
            raise Refusal(['manifest_mismatch'], {'what': 'path not in HEAD', 'path': rel}, run_level=True)
        return r.stdout


def _rel(root, path):
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()


def require_committed(git, root, path, what):
    """2.2 items 2 and 4: the file must be tracked (in HEAD) and equal to HEAD. Run-level refusal manifest_mismatch otherwise."""
    rel = _rel(root, path)
    if not Path(path).is_file():
        raise Refusal(['manifest_mismatch'], {'what': what + ' is missing', 'path': rel}, run_level=True)
    if not git.in_head(rel):
        raise Refusal(['manifest_mismatch'], {'what': what + ' is not committed (untracked)', 'path': rel}, run_level=True)
    if not git.same_as_head(rel):
        raise Refusal(['manifest_mismatch'], {'what': what + ' differs from HEAD', 'path': rel}, run_level=True)


def _is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and all(c in '0123456789abcdef' for c in s)


# ----------------------------------------------------------------------------------------------------------------
# results
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class FrequencyBlockInput:
    """One (block, frequency) of listen-manifest.json. measured False: refused or absent (reasons says why, detail the evidence);
    table/labels/first_counter/last_counter/admitted_counters/mixed_receiver_all are set only when measured.
    programmes: the music programmes (label begins with 'music-') of labels_<kHz>.json, read for a measured block and, when the file
    is listed and readable, for a refused one (they count in K); labels_available says whether the file could be read."""
    block_id: str
    frequency_khz: int
    measured: bool
    reasons: list = field(default_factory=list)
    detail: dict = field(default_factory=dict)
    table: object = None
    labels: object = None
    programmes: list = field(default_factory=list)
    labels_available: bool = False
    first_counter: int = None
    last_counter: int = None
    admitted_counters: object = None
    mixed_receiver_all: dict = None
    replay_sha256: dict = field(default_factory=dict)
    absent: bool = False         # the report has no entry for the frequency (not a refusal: 'not recorded', 1.6 rule 4)


@dataclass
class ListenInputs:
    repo_root: Path
    head: str
    session_manifest_sha256: str
    listen_manifest_sha256: str
    analysis_spec_sha256: str
    blocks: list                 # [{block_id, manifest_sha256, report_sha256, frequencies_khz}] as listen-manifest.json lists them
    omitted: list
    freq_blocks: list            # FrequencyBlockInput, in the order of the blocks, then ascending frequency
    report_sha256: dict          # {block_id: sha256 of report.json read}
    constants: dict

    def refused(self):
        return [fb for fb in self.freq_blocks if not fb.measured and not fb.absent]

    def n_of_m(self):
        """Per frequency: m = the blocks of listen-manifest.json whose manifest lists the frequency, n = those measured for it
        (2.2 item 1). A block whose manifest does not list the frequency is not recorded for it and counts in neither."""
        out = {}
        for fb in self.freq_blocks:
            e = out.setdefault(fb.frequency_khz, {'n': 0, 'm': 0, 'measured': [], 'not_measured': []})
            e['m'] += 1
            if fb.measured:
                e['n'] += 1
                e['measured'].append(fb.block_id)
            else:
                e['not_measured'].append({'block_id': fb.block_id, 'reasons': list(fb.reasons)})
        return {k: out[k] for k in sorted(out)}

    def replay_hashes(self):
        """{block_id: {file name: sha256}}: report.json and every replay file read (and listed by report.json)."""
        out = {}
        for b in self.blocks:
            out[b['block_id']] = {'report.json': self.report_sha256[b['block_id']]}
        for fb in self.freq_blocks:
            out[fb.block_id].update(fb.replay_sha256)
        return {k: dict(sorted(v.items())) for k, v in out.items()}

    def mixed_receiver_all(self):
        """[{block_id, frequency_khz, mixed_receiver, complete_in}] over all complete_in groups of every measured frequency-block
        (2.4)."""
        return [{'block_id': fb.block_id, 'frequency_khz': fb.frequency_khz, 'mixed_receiver': fb.mixed_receiver_all['mixed_receiver'],
                 'complete_in': fb.mixed_receiver_all['complete_in']} for fb in self.freq_blocks if fb.measured]


# ----------------------------------------------------------------------------------------------------------------
# the manifests (2.2 items 2 and 4, 2.3)
# ----------------------------------------------------------------------------------------------------------------
def _load_json(path, what):
    try:
        return json.loads(Path(path).read_bytes().decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise Refusal(['manifest_mismatch'], {'what': what + ' is not readable JSON', 'path': str(path)}, run_level=True)


def read_session_manifest(git, root, path):
    """results/session/session-manifest.json (ANALYSIS-SPEC 4.9 item 0): committed and equal to HEAD, shape {version: 1, spec_sha256,
    blocks: [{block_id, manifest_sha256, report_sha256}]}. Returns (data, sha256 of the file)."""
    path = Path(path)
    if not path.is_file():
        raise Refusal(['session_manifest_missing'], {'path': str(path)}, run_level=True)
    require_committed(git, root, path, 'results/session/session-manifest.json')
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode('utf-8'))
        ok = (isinstance(data, dict) and data.get('version') == 1 and _is_hex64(data.get('spec_sha256'))
              and isinstance(data.get('blocks'), list) and len(data['blocks']) > 0
              and all(isinstance(b, dict) and isinstance(b.get('block_id'), str) and _is_hex64(b.get('manifest_sha256'))
                      and _is_hex64(b.get('report_sha256')) for b in data['blocks']))
        ok = ok and len({b['block_id'] for b in data['blocks']}) == len(data['blocks'])
    except (ValueError, UnicodeDecodeError):
        ok = False
    if not ok:
        raise Refusal(['session_manifest_malformed'], {'path': str(path)}, run_level=True)
    return data, contract.sha256_bytes(raw)


def read_listen_manifest(git, root, path, session_sha256, session):
    """results/listen/listen-manifest.json (2.3): {version: 1, session_manifest_sha256, analysis_spec_sha256, blocks: [...],
    omitted: [{block_id, reason}]}, committed before the generator runs. It must name the session-manifest.json read, be a subset
    of its blocks with the same hashes, and every block of the session manifest must be either listed or omitted with a reason
    (so a block cannot drop out after its numbers are seen). Returns (data, sha256 of the file)."""
    path = Path(path)
    require_committed(git, root, path, 'results/listen/listen-manifest.json')
    raw = path.read_bytes()
    data = _load_json(path, 'listen-manifest.json')
    bad = (not isinstance(data, dict) or data.get('version') != 1 or not _is_hex64(data.get('session_manifest_sha256'))
           or not _is_hex64(data.get('analysis_spec_sha256')) or not isinstance(data.get('blocks'), list)
           or not isinstance(data.get('omitted'), list))
    if not bad:
        bad = not all(isinstance(b, dict) and isinstance(b.get('block_id'), str) and _is_hex64(b.get('manifest_sha256'))
                      and _is_hex64(b.get('report_sha256')) for b in data['blocks'])
        bad = bad or not all(isinstance(o, dict) and isinstance(o.get('block_id'), str) and isinstance(o.get('reason'), str)
                             and o['reason'] != '' for o in data['omitted'])
    if bad:
        raise Refusal(['manifest_mismatch'], {'what': 'listen-manifest.json is malformed (2.3)', 'path': str(path)}, run_level=True)
    if data['session_manifest_sha256'] != session_sha256:
        raise Refusal(['manifest_mismatch'], {'what': 'listen-manifest.json names another session-manifest.json sha256',
                                              'named': data['session_manifest_sha256'], 'read': session_sha256}, run_level=True)
    if data['analysis_spec_sha256'] != session['spec_sha256']:
        raise Refusal(['manifest_mismatch'], {'what': 'listen-manifest.json pins another analysis spec sha256 than '
                                                       'session-manifest.json', 'listen': data['analysis_spec_sha256'],
                                              'session': session['spec_sha256']}, run_level=True)
    in_session = {b['block_id']: b for b in session['blocks']}
    listed = [b['block_id'] for b in data['blocks']]
    omitted = [o['block_id'] for o in data['omitted']]
    if len(set(listed)) != len(listed) or len(set(omitted)) != len(omitted) or set(listed) & set(omitted):
        raise Refusal(['manifest_mismatch'], {'what': 'a block is listed twice in listen-manifest.json (blocks and omitted)'},
                      run_level=True)
    for b in data['blocks']:
        s = in_session.get(b['block_id'])
        if s is None:
            raise Refusal(['manifest_mismatch'], {'what': 'a block of listen-manifest.json is missing from session-manifest.json',
                                                  'block_id': b['block_id']}, run_level=True)
        if s['manifest_sha256'] != b['manifest_sha256'] or s['report_sha256'] != b['report_sha256']:
            raise Refusal(['manifest_mismatch'], {'what': 'a block of listen-manifest.json differs from session-manifest.json in '
                                                           'manifest_sha256 or report_sha256', 'block_id': b['block_id']},
                          run_level=True)
    unknown = [x for x in omitted if x not in in_session]
    missing = [x for x in in_session if x not in listed and x not in omitted]
    if unknown or missing:
        raise Refusal(['manifest_mismatch'], {'what': 'listen-manifest.json is not a partition of the blocks of '
                                                       'session-manifest.json (every block is listed or omitted with a reason)',
                                              'omitted_but_not_in_session': unknown, 'neither_listed_nor_omitted': missing},
                      run_level=True)
    return data, contract.sha256_bytes(raw)


def listen_spec_sha256(git, root, rel=None):
    """9.3: spec_sha256 is the sha256 of LISTEN-SESSION-SPEC.md as committed: the generator reads the blob at HEAD and refuses (run-level
    manifest_mismatch) if the file is not tracked or the working-tree file differs from it."""
    rel = rel or K.SPEC_REL
    path = Path(root) / rel
    if not path.is_file():
        raise Refusal(['manifest_mismatch'], {'what': K.SPEC_NAME + ' is missing', 'path': rel}, run_level=True)
    if not git.in_head(rel):
        raise Refusal(['manifest_mismatch'], {'what': K.SPEC_NAME + ' is not committed (untracked)', 'path': rel}, run_level=True)
    if not git.same_as_head(rel):
        raise Refusal(['manifest_mismatch'], {'what': K.SPEC_NAME + ' differs from HEAD', 'path': rel}, run_level=True)
    return contract.sha256_bytes(git.blob(rel))


# ----------------------------------------------------------------------------------------------------------------
# build check B6 on the replay files of one frequency-block
# ----------------------------------------------------------------------------------------------------------------
def check_b6(fb_read):
    """B6 on the files as read: for every counter, accepted of keys_<kHz>.npz equals the accepted bit of groups_<kHz>.csv (the keys
    rows are exactly the complete_in groups, the groups with status S1 or S2); the held rows of units_<kHz>.npz equal the admitted
    bits of the csv; the status S1 holds iff the csv accepted bit is 1; and, when the csv has the column margin8, its text is the
    float32 value of the keys file (the stratum is read from the keys file). Raises Refusal manifest_mismatch (what 'B6') with the
    offending counters. Returns the anomalies that stop nothing (a stored rescue that differs from the rule of ANALYSIS-SPEC 3.6
    item 4)."""
    rows = fb_read.groups.by_counter()
    kt = fb_read.keys
    bad = {}
    in_keys = kt.counters.tolist()
    complete = sorted(c for c, r in rows.items() if r['status'] in ('S1', 'S2'))
    if complete != in_keys:
        bad['row_set'] = sorted(set(complete) ^ set(in_keys))
    acc_bad, m8_bad = [], []
    has_m8 = 'margin8' in fb_read.groups.header
    for i, c in enumerate(in_keys):
        r = rows.get(c)
        if r is None:
            continue
        if r['accepted'] != ('1' if kt.accepted[i] else '0'):
            acc_bad.append(c)
        if has_m8 and r['margin8'] != contract.margin_text(kt.margin8_f32[i]):
            m8_bad.append(c)
    if acc_bad:
        bad['accepted'] = acc_bad
    if m8_bad:
        bad['margin8'] = m8_bad
    ug = interface.units_groups_mismatches(fb_read.units, fb_read.groups)
    for k in ('admitted', 'held_has_row'):
        if ug.get(k):
            bad['units_' + k] = ug[k]
    inconsistent = sorted(c for c, r in rows.items() if (r['status'] == 'S1') != (r['accepted'] == '1'))
    if inconsistent:
        bad['status_accepted'] = inconsistent
    if bad:
        raise Refusal(['manifest_mismatch'], {'what': 'build check B6: replay files contradict each other',
                                              'mismatches': {k: v[:20] for k, v in bad.items()}}, run_level=True)
    return dict(fb_read.anomalies)


# ----------------------------------------------------------------------------------------------------------------
# per-group table of one frequency-block
# ----------------------------------------------------------------------------------------------------------------
def build_group_table(fb_read, accept_margin=None):
    """The GroupTable of a read frequency-block: statuses, edge, mixed_rx and prov from groups_<kHz>.csv, the margin8 of the S1
    groups from keys_<kHz>.npz (counters cast to int64, margins to float64 exactly, the 5.0 test on the float32 value, 2.4), the
    admitted units from the held rows of units_<kHz>.npz."""
    am = keys.accept_margin() if accept_margin is None else accept_margin
    rows = fb_read.groups.rows
    n = len(rows)
    counters = np.empty(n, np.int64)
    status = np.empty(n, np.int8)
    edge = np.empty(n, bool)
    mixed = np.empty(n, bool)
    prov = []
    for i, r in enumerate(rows):
        counters[i] = int(r['counter'])
        if r['status'] not in G.STATUS_CODE:
            raise ValueError('counter %s: status %r is not S1..S7' % (r['counter'], r['status']))
        status[i] = G.STATUS_CODE[r['status']]
        if r['edge'] not in ('0', '1') or r['mixed_rx'] not in ('0', '1'):
            raise ValueError('counter %s: edge and mixed_rx are 0 or 1' % r['counter'])
        edge[i] = r['edge'] == '1'
        mixed[i] = r['mixed_rx'] == '1'
        prov.append(r['prov'])
    kt = fb_read.keys
    kpos = {int(c): i for i, c in enumerate(kt.counters.tolist())}
    stratum = np.zeros(n, np.int8)
    for i in np.flatnonzero(status == 1):
        c = int(counters[i])
        j = kpos.get(c)
        if j is None:
            raise ValueError('S1 group %d has no keys row' % c)
        stratum[i] = G.stratum_of(prov[i], kt.margin8_f32[j], am)
    ut = fb_read.units
    m = ut.held
    return G.GroupTable.build(counters, status, edge, stratum, mixed, ut.counters[m], ut.du[m])


def complete_in_counts(fb_read):
    """mixed_receiver_all of 2.4: {mixed_receiver, complete_in} over ALL complete_in groups of groups_<kHz>.csv (the groups with
    status S1 or S2), mixed_receiver = those with mixed_rx = 1."""
    rows = fb_read.groups.rows
    complete = [r for r in rows if r['status'] in ('S1', 'S2')]
    return {'mixed_receiver': sum(1 for r in complete if r['mixed_rx'] == '1'), 'complete_in': len(complete)}


# ----------------------------------------------------------------------------------------------------------------
# programmes (6.1)
# ----------------------------------------------------------------------------------------------------------------
def music_programmes(labels):
    """The programmes of labels_<kHz>.json whose label begins with 'music-' (6.1), each {start_utc, windows, minutes, label}."""
    out = []
    for p in labels.get('programmes', []):
        lab = p.get('label', '')
        if isinstance(lab, str) and lab.startswith('music-'):
            out.append({'start_utc': p['start_utc'], 'windows': int(p['windows']), 'minutes': p['minutes'], 'label': lab})
    return out


def programme_counter_span(start_utc, windows):
    """(c_lo, c_hi) of 6.1, integers only: start_ms = 1000 * start_epoch; c_lo = C_REF + (start_ms - T_REF_MS + 1199) // 1200
    (ceil((start_ms - T_REF_MS) / 1200)); c_hi = c_lo + 250 * windows - 1."""
    from . import clock as clk
    start_ms = clk.utc_to_ms(start_utc)
    c_lo = C.C_REF + (start_ms - C.T_REF_MS + 1199) // 1200
    return c_lo, c_lo + C.COUNTERS_PER_WINDOW * int(windows) - 1


# ----------------------------------------------------------------------------------------------------------------
# the stage
# ----------------------------------------------------------------------------------------------------------------
GROUPS_REQUIRED = ('counter', 'window_ms', 'edge', 'status', 'held', 'admitted', 'accepted', 'prov', 'rescue', 'mixed_rx')


def _read_labels(out_dir, entry, khz):
    """labels_<kHz>.json as listed in report.json outputs and checked against its sha256 (run-level manifest_mismatch when it is
    not listed, not on disk or differs). Returns (labels dict, sha256)."""
    name = 'labels_%d.json' % khz
    listed = entry['outputs'].get(name)
    path = Path(out_dir) / name
    if listed is None or not path.is_file():
        raise Refusal(['manifest_mismatch'], {'what': 'output not listed or not on disk', 'file': name}, run_level=True)
    raw = path.read_bytes()
    got = contract.sha256_bytes(raw)
    if got != listed:
        raise Refusal(['manifest_mismatch'], {'what': 'outputs sha256', 'file': name, 'listed': listed, 'read': got}, run_level=True)
    try:
        labels = json.loads(raw.decode('ascii'))
    except (ValueError, UnicodeDecodeError):
        raise Refusal(['manifest_mismatch'], {'what': 'labels file is not readable JSON', 'file': name}, run_level=True)
    if not isinstance(labels, dict) or not isinstance(labels.get('programmes'), list):
        raise Refusal(['manifest_mismatch'], {'what': 'labels file has no programmes list', 'file': name}, run_level=True)
    return labels, got


def read_frequency_block_input(out_dir, block_id, khz, report, accept_margin=None):
    """One (block, frequency): a FrequencyBlockInput, measured or refused. Run-level refusals propagate."""
    try:
        entry = interface.frequency_entry(report, khz)
    except ValueError as e:
        raise Refusal(['manifest_mismatch'], {'what': 'report.json entry of %d kHz is malformed: %s' % (khz, e), 'block_id': block_id},
                      run_level=True)
    if entry is None:
        return FrequencyBlockInput(block_id, khz, False, ['not_in_report'], {'what': 'report.json has no entry for a frequency '
                                                                                  'the manifest lists'}, absent=True)
    try:
        fb_read = interface.read_frequency_block(out_dir, khz, report, GROUPS_REQUIRED)
    except Refusal as r:
        if r.run_level:
            raise
        out = FrequencyBlockInput(block_id, khz, False, list(r.reasons), dict(r.detail))
        # a refused frequency-block still counts its programmes in K when its labels file can be read (6.5 step 7, 11.6)
        name = 'labels_%d.json' % khz
        if name in entry['outputs'] and (Path(out_dir) / name).is_file():
            try:
                labels, sha = _read_labels(out_dir, entry, khz)
            except Refusal:
                return out
            out.programmes = music_programmes(labels)
            out.labels_available = True
        return out
    anomalies = check_b6(fb_read)
    labels, labels_sha = _read_labels(out_dir, entry, khz)
    table = build_group_table(fb_read, accept_margin)
    held = fb_read.units.held
    admitted_counters = np.unique(fb_read.units.counters[held]).astype(np.int64)
    hashes = {name: entry['outputs'][name] for name in ('keys_%d.npz' % khz, 'units_%d.npz' % khz, 'units_%d.json' % khz,
                                                         'groups_%d.csv' % khz)}
    hashes['labels_%d.json' % khz] = labels_sha
    out = FrequencyBlockInput(
        block_id, khz, True, [], {'anomalies': anomalies} if anomalies else {}, table=table, labels=labels,
        programmes=music_programmes(labels), labels_available=True, first_counter=int(table.counters[0]),
        last_counter=int(table.counters[-1]), admitted_counters=admitted_counters,
        mixed_receiver_all=complete_in_counts(fb_read), replay_sha256=hashes)
    return out


def read_inputs(repo_root, out_root, session_manifest=None, listen_manifest=None, blocks_dir=None, git=None, accept_margin=None):
    """The whole input stage (6.9 step 1 without the pins, which are build check B14). repo_root: the repository (git root);
    out_root: OUTROOT with the replay output tree OUTROOT/<block_id>/ of every block (the layout ROLE1-TRUTH-SPEC 3.13 reads; LISTEN
    names none: spec issue). Raises Refusal (run_level) for 2.2 items 2 to 4 and for B6; frequency-blocks refused under items 1, 5
    and 6 are returned in the result (not measured) and listed."""
    root = Path(repo_root)
    m1 = root / K.M1_REL
    session_manifest = Path(session_manifest) if session_manifest else root / K.SESSION_MANIFEST_REL
    listen_manifest = Path(listen_manifest) if listen_manifest else root / K.LISTEN_MANIFEST_REL
    blocks_dir = Path(blocks_dir) if blocks_dir else root / K.BLOCKS_REL
    git = git or GitView(root)
    out_root = Path(out_root)
    head = git.head()
    session, session_sha = read_session_manifest(git, root, session_manifest)
    listen, listen_sha = read_listen_manifest(git, root, listen_manifest, session_sha, session)
    # 2.2 item 3: the constants of this spec's replay (the frozen module's ACCEPT_MARGIN is asserted equal to 5.0 by keys.accept_margin)
    keys.accept_margin()
    blocks, freq_blocks, report_sha = [], [], {}
    for b in listen['blocks']:
        bid = b['block_id']
        mpath = blocks_dir / bid / 'manifest.json'
        require_committed(git, root, mpath, 'block manifest of %s' % bid)
        mraw = mpath.read_bytes()
        if contract.sha256_bytes(mraw) != b['manifest_sha256']:
            raise Refusal(['manifest_mismatch'], {'what': 'block manifest sha256 differs from listen-manifest.json', 'block_id': bid},
                          run_level=True)
        manifest = _load_json(mpath, 'block manifest of %s' % bid)
        freqs = manifest.get('frequencies_khz') if isinstance(manifest, dict) else None
        if not isinstance(freqs, list) or not all(isinstance(f, int) for f in freqs):
            raise Refusal(['manifest_mismatch'], {'what': 'block manifest has no frequencies_khz list', 'block_id': bid},
                          run_level=True)
        bdir = out_root / bid
        rpath = bdir / 'report.json'
        if not rpath.is_file():
            raise Refusal(['manifest_mismatch'], {'what': 'report.json is missing', 'block_id': bid}, run_level=True)
        rraw = rpath.read_bytes()
        if contract.sha256_bytes(rraw) != b['report_sha256']:
            raise Refusal(['manifest_mismatch'], {'what': 'report.json differs from the report_sha256 of the manifests',
                                                  'block_id': bid}, run_level=True)
        try:
            report = json.loads(rraw.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            raise Refusal(['manifest_mismatch'], {'what': 'report.json is not readable JSON', 'block_id': bid}, run_level=True)
        if not isinstance(report, dict):
            raise Refusal(['manifest_mismatch'], {'what': 'report.json is not an object', 'block_id': bid}, run_level=True)
        try:
            interface.check_report(report)
        except ValueError as e:
            raise Refusal(['manifest_mismatch'], {'what': 'report.json is malformed: %s' % e, 'block_id': bid}, run_level=True)
        if report['spec_sha256'] != listen['analysis_spec_sha256']:
            raise Refusal(['manifest_mismatch'], {'what': 'the analysis output was produced against another spec sha256 than the one '
                                                           'pinned in listen-manifest.json', 'block_id': bid,
                                                  'report': report['spec_sha256'], 'pinned': listen['analysis_spec_sha256']},
                          run_level=True)
        report_sha[bid] = b['report_sha256']
        blocks.append({'block_id': bid, 'manifest_sha256': b['manifest_sha256'], 'report_sha256': b['report_sha256'],
                       'frequencies_khz': sorted(freqs)})
        for khz in sorted(freqs):
            freq_blocks.append(read_frequency_block_input(bdir, bid, khz, report, accept_margin))
    return ListenInputs(repo_root=root, head=head, session_manifest_sha256=session_sha, listen_manifest_sha256=listen_sha,
                        analysis_spec_sha256=listen['analysis_spec_sha256'], blocks=blocks, omitted=list(listen['omitted']),
                        freq_blocks=freq_blocks, report_sha256=report_sha, constants=dict(contract.CONSTANTS))
