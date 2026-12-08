"""The Dec-4 end-to-end dry run of ANALYSIS-SPEC 6.9 (test T12): its inputs, their check against fixture dev_inputs.json, the dry-run
manifest and the arrival chain of the development cells.

Inputs (6.9): the cold-pass transports work/reflabel/keyed/<cell>/rx (rx/transport/data_units.npz and provenance.json, rx/rf/msc.bin; the
cold pass reproduces them byte for byte, so they are used as they lie), the receipts work/dec04-pack/iq-receipts/<cell>.wav.json, the IQ wavs
work/streams/probe-2000/iq/<cell>.wav (for the timing pass; no timing csv exists for Dec-4, so the clock map is K2 and the arrival tier A2) and
the span [2026-12-04T22:00:00Z, 2026-12-04T22:30:00Z). The pair of the dry run is jl1edu 22:00:59 + edo 22:07:57 on 6140 kHz; the five
Dec-4 cells (the pair and three more) are replayed separately for the comparison of 3.10 and 5.3 (two of them lie outside the span: the five
cells are a comparison set, not a block, and have no manifest).

The run is REFUSED when an input file is missing or differs from the sha256 of fixture dev_inputs.json (6.5, 6.9). The spec names no reason id
for either; the ids used here, dev_input_missing and dev_input_mismatch, are the nearest the refusal vocabulary of 6.10 allows (spec issue
reported in Step 4c). A refusal never says "not applicable" and never weakens a comparison: it names the files and what could not be
reproduced without them.

Importing this module has no side effect; no input is read until a function is called."""
import json
from dataclasses import dataclass, field
from pathlib import Path

from m1lib import arrival as ar
from m1lib import cells as cl
from m1lib import clock as clk
from m1lib import contract
from m1lib.contract import Refusal

M1 = Path(__file__).resolve().parents[1]
REPO = M1.parents[2]
FIXTURES = M1 / 'results' / 'spec-evidence' / 'analysis'
DEV_INPUTS_PATH = FIXTURES / 'dev_inputs.json'
CANONICAL_REPO_ROOT = '/home/user/kcbs-drm'

PAIR = ('jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z')
FIVE = ('jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z', 'edo-6140-20261204T214752Z',
        'jl1edu-6140-20261204T222105Z', 'edo-6140-20261204T222802Z')
FREQUENCY_KHZ = 6140
SPAN_START_UTC = '2026-12-04T22:00:00Z'
SPAN_END_UTC = '2026-12-04T22:30:00Z'
B0_MS = clk.utc_to_ms(SPAN_START_UTC)
B1_MS = clk.utc_to_ms(SPAN_END_UTC)
BLOCK_ID = '20261204T220000Z'
INPUT_KINDS = ('wav', 'receipt', 'data_units_npz', 'provenance_json', 'msc_bin')
SHA_KEY = {'wav': 'wav_sha256', 'receipt': 'receipt_sha256', 'data_units_npz': 'data_units_npz_sha256',
           'provenance_json': 'provenance_json_sha256', 'msc_bin': 'msc_bin_sha256'}

# what each part of T12 needs, for the sentence that says what could not be reproduced
PARTS = {
    'dry_run_pair': ('the statuses, S1_m8, S2 split, rescue, mixed_receiver, words, the 552 keys, the arrivals, Kd, the drift histograms and '
                     'the files of the dry run (fixtures dryrun_table_4_8.csv, dryrun_words.json, dryrun_keys.csv, worked_examples.json, '
                     'dryrun_drift_reference.json, kd_cells.csv)', PAIR),
    'merged_batch_comparison': ('the accept set equal to the merged batch run (506 = 506, 1 key difference in ks[0..10], 2 in role-1 bytes '
                                'only; fixture merged_pair_comparison_3_10.json)', PAIR),
    'a3_what_if': ('check C13 what-if runs (T14: 0 status flips, 0 accept flips, shifts 27 ms and 56 ms; fixture a3_sensitivity.json)', PAIR),
    'five_cell_comparison': ('the 693 of 693 accept totals with the 2 flips over the five Dec-4 cells replayed separately (fixtures '
                             'merged_pair_comparison_3_10.json, batch_reference_5_3.json, rule_variants_3_5.json)', FIVE),
}


# ----------------------------------------------------------------------------------------------------------------
# dev_inputs.json and the check of the files
# ----------------------------------------------------------------------------------------------------------------
def load_dev_inputs(path=None):
    """The 'cells' dict of fixture dev_inputs.json: {stem: {wav, receipt, wav_bytes, wav_sha256, receipt_sha256, data_units_npz_sha256,
    provenance_json_sha256, msc_bin_sha256}}."""
    doc = json.loads(Path(path or DEV_INPUTS_PATH).read_text())
    cells = doc['cells']
    for stem, entry in cells.items():
        cl.parse_stem(stem)
        for key in ('wav', 'receipt', 'wav_bytes') + tuple(SHA_KEY.values()):
            if key not in entry:
                raise ValueError('dev_inputs.json: cell %s lacks %s' % (stem, key))
    return cells


def input_paths(stem, entry, repo=None):
    """{kind: Path} of the five input files of a cell (wav and receipt as dev_inputs.json lists them, the transport files under
    work/reflabel/keyed/<stem>/rx)."""
    repo = Path(repo or REPO)
    rx = repo / 'work' / 'reflabel' / 'keyed' / stem / 'rx'
    return {'wav': repo / entry['wav'], 'receipt': repo / entry['receipt'],
            'data_units_npz': rx / 'transport' / 'data_units.npz', 'provenance_json': rx / 'transport' / 'provenance.json',
            'msc_bin': rx / 'rf' / 'msc.bin'}


@dataclass
class InputCheck:
    """The result of check_inputs: missing [(stem, kind, path)], mismatched [(stem, kind, path, expected, got)] (a sha256 or a wav size
    that differs), unlisted [stem] (a stem that dev_inputs.json does not list), checked: the number of files whose sha256 was compared."""
    stems: tuple
    missing: list = field(default_factory=list)
    mismatched: list = field(default_factory=list)
    unlisted: list = field(default_factory=list)
    checked: int = 0

    @property
    def ok(self):
        return not (self.missing or self.mismatched or self.unlisted)

    def restricted(self, stems):
        """The same check seen from the cells in stems only (what a test of one part of T12 depends on)."""
        keep = set(stems)
        return InputCheck(tuple(s for s in self.stems if s in keep), [m for m in self.missing if m[0] in keep],
                          [m for m in self.mismatched if m[0] in keep], [s for s in self.unlisted if s in keep], self.checked)

    def cells_with_problems(self):
        bad = {s for s, *_ in self.missing} | {s for s, *_ in self.mismatched} | set(self.unlisted)
        return bad

    def not_reproduced(self):
        """{part: what could not be reproduced} for every part of T12 whose cells include one with a problem."""
        bad = self.cells_with_problems()
        return {name: text for name, (text, need) in PARTS.items() if bad & set(need)}

    def describe(self):
        """One text that names exactly which input is missing or differs and what could not be reproduced because of it."""
        lines = []
        for stem, kind, path in self.missing:
            lines.append('missing %s of cell %s: %s' % (kind, stem, path))
        for stem, kind, path, want, got in self.mismatched:
            lines.append('%s of cell %s differs from dev_inputs.json: %s (expected %s, read %s)' % (kind, stem, path, want, got))
        for stem in self.unlisted:
            lines.append('cell %s is not listed in dev_inputs.json' % stem)
        for name, text in self.not_reproduced().items():
            lines.append('not reproduced (%s): %s' % (name, text))
        return '; '.join(lines)


def _provenance_matches_canonical(path, repo_root, stem, expected_sha):
    """Accept provenance.json whose sole difference from dev_inputs.json is the absolute checkout path before
    /work/reflabel/keyed/<stem>/rx/rf/msc.bin."""
    repo_root = Path(repo_root).resolve()
    repo_str = str(repo_root)
    if repo_str == CANONICAL_REPO_ROOT:
        return False
    expected_msc = str((repo_root / 'work' / 'reflabel' / 'keyed' / stem / 'rx' / 'rf' / 'msc.bin').resolve())
    try:
        raw = path.read_bytes()
        doc = json.loads(raw.decode('utf-8'))
    except (OSError, UnicodeDecodeError, ValueError):
        return False
    if not isinstance(doc, dict):
        return False
    for entries in doc.values():
        if not isinstance(entries, list):
            return False
        for item in entries:
            if not (isinstance(item, list) and len(item) == 2 and item[0] == expected_msc):
                return False
    return contract.sha256_bytes(raw.replace(repo_str.encode('utf-8'), CANONICAL_REPO_ROOT.encode('utf-8'))) == expected_sha


def check_inputs(stems, *, repo=None, dev_inputs=None, hash_file=contract.sha256_file):
    """Check every input file of the cells in stems against dev_inputs.json: present, the wav of the listed size, the sha256 equal.
    Nothing is read that is not listed; a missing file is recorded and the others are still checked."""
    cells = dev_inputs if dev_inputs is not None else load_dev_inputs()
    repo_root = repo or REPO
    out = InputCheck(tuple(stems))
    for stem in stems:
        entry = cells.get(stem)
        if entry is None:
            out.unlisted.append(stem)
            continue
        for kind, path in input_paths(stem, entry, repo).items():
            if not path.is_file():
                out.missing.append((stem, kind, str(path)))
                continue
            if kind == 'wav' and path.stat().st_size != entry['wav_bytes']:
                out.mismatched.append((stem, 'wav_bytes', str(path), entry['wav_bytes'], path.stat().st_size))
                continue
            got = hash_file(path)
            out.checked += 1
            if got != entry[SHA_KEY[kind]]:
                if kind == 'provenance_json' and hash_file is contract.sha256_file and _provenance_matches_canonical(
                        path, repo_root, stem, entry[SHA_KEY[kind]]):
                    continue
                out.mismatched.append((stem, kind, str(path), entry[SHA_KEY[kind]], got))
    return out


def require_inputs(stems, **kw):
    """check_inputs, then Refusal (run level) when anything is missing (dev_input_missing), differs or is unlisted
    (dev_input_mismatch); the detail names every file. Returns the InputCheck when everything is in order."""
    check = check_inputs(stems, **kw)
    if check.ok:
        return check
    reasons = []
    if check.missing:
        reasons.append('dev_input_missing')
    if check.mismatched or check.unlisted:
        reasons.append('dev_input_mismatch')
    raise Refusal(reasons, {'missing': [list(m) for m in check.missing], 'mismatched': [list(m) for m in check.mismatched],
                            'unlisted': list(check.unlisted), 'not_reproduced': check.not_reproduced(),
                            'text': check.describe()}, run_level=True)


# ----------------------------------------------------------------------------------------------------------------
# the manifest of the dry run and the sidecar cells
# ----------------------------------------------------------------------------------------------------------------
def dry_run_manifest(stems=PAIR, dev_inputs=None):
    """The block manifest of 1.6 the driver builds for the dry run (written to OUT/dry_run_manifest.json, never placed under blocks/):
    block_id = the START stamp, the span of 6.9, frequencies_khz [6140], start_end_sha256 null, the cells sorted by stem with the sha256
    of the wav and the receipt and a null timing csv. A cell whose stamp lies outside [B0, B1) is refused (rule 1 of 1.6): the five-cell
    comparison set cannot be a manifest, only the pair can."""
    cells = dev_inputs if dev_inputs is not None else load_dev_inputs()
    out = []
    for stem in sorted(stems):
        ident = cl.parse_stem(stem)
        t = clk.stamp_to_ns(ident.stamp) // 1000000
        if not B0_MS <= t < B1_MS:
            raise ValueError('cell %s lies outside the span [%s, %s)' % (stem, SPAN_START_UTC, SPAN_END_UTC))
        e = cells[stem]
        out.append({'stem': stem, 'site': ident.site, 'khz': ident.khz, 'wav_bytes': e['wav_bytes'], 'wav_sha256': e['wav_sha256'],
                    'receipt_sha256': e['receipt_sha256'], 'timing_csv_sha256': None})
    return {'manifest_version': 1, 'block_id': BLOCK_ID, 'start_utc': SPAN_START_UTC, 'end_utc': SPAN_END_UTC,
            'frequencies_khz': sorted({c['khz'] for c in out}), 'start_end_sha256': None, 'cells': out}


def sidecar_cells(stems, dev_inputs=None):
    """The cells of the units sidecar (6.2) for the dry run: stem and the sha256 of the wav, the receipt, the timing csv (null: none exists
    for Dec-4), rx/transport/data_units.npz and rx/rf/msc.bin, all from dev_inputs.json."""
    cells = dev_inputs if dev_inputs is not None else load_dev_inputs()
    return [{'stem': s, 'wav_sha256': cells[s]['wav_sha256'], 'receipt_sha256': cells[s]['receipt_sha256'], 'timing_csv_sha256': None,
             'data_units_npz_sha256': cells[s]['data_units_npz_sha256'], 'msc_bin_sha256': cells[s]['msc_bin_sha256']}
            for s in sorted(stems)]


# ----------------------------------------------------------------------------------------------------------------
# the arrival chain of the development cells
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class Arrivals:
    """arrivals {stem: CellArrival} with Kd resolved over the given cells (2.4), preps {stem: PreparedCell}, coverage_cells
    [clock.CoverageCell] (the recorded span of each cell: K2 span, resolved Kd), clocks {stem: clock map}, choices {stem: KdChoice}."""
    arrivals: dict
    preps: dict
    coverage_cells: list
    clocks: dict
    choices: dict

    def sources(self, stems=None):
        return [self.arrivals[s] for s in (stems or sorted(self.arrivals))]

    def coverage(self, stems=None):
        keep = set(stems or self.arrivals)
        return [c for c in self.coverage_cells if c.stem in keep]


def prepare_arrivals(stems, E_by_stem, timing_msc_by_stem, *, repo=None, receipt_dir=None):
    """The arrival chain of the Dec-4 cells (no timing csv survives: K2, tier A2): the cold-pass transport of each cell, the receipt, the
    receipt-linear clock map, the E of its timing pass (E_by_stem[stem], the parse of its strace log) and the msc.bin of that pass
    (timing_msc_by_stem[stem], compared with the cold pass's msc.bin: check C5), the own Kd, the Kd fallback order over the cells given and
    the placement of every unit. Raises ValueError for a cell whose cold pass is not state ok (the dry run has no such cell)."""
    repo = Path(repo or REPO)
    receipt_dir = Path(receipt_dir or repo / 'work' / 'dec04-pack' / 'iq-receipts')
    preps, clocks = {}, {}
    for stem in stems:
        ident = cl.parse_stem(stem)
        receipt = cl.load_receipt(receipt_dir / ('%s.wav.json' % stem))
        sel = clk.select_clock_map(receipt=receipt, rows=None, stamp=ident.stamp, wav_sample_pairs=receipt['sample_pairs'])
        rx = repo / 'work' / 'reflabel' / 'keyed' / stem / 'rx'
        state = cl.cold_pass_state(rx)
        if state.state != 'ok':
            raise ValueError('cell %s: cold pass state %s' % (stem, state.state))
        t = state.transport
        msc = rx / 'rf' / 'msc.bin'
        preps[stem] = ar.prepare_cell(ar.CellInput(
            stem, ident.site, ident.khz, t.counters, t.phases, t.du, t.provenance, str(msc), receipt['sample_pairs'], clock=sel.clock,
            E=E_by_stem[stem], n_msc_records=msc.stat().st_size // 732,
            msc_identity=ar.msc_identity(str(msc), str(timing_msc_by_stem[stem]))))
        clocks[stem] = sel.clock
    choices = ar.resolve_kd([(s, p.cell.site, p.cell.khz, p.own_kd_ns) for s, p in preps.items()])
    arrivals = {s: ar.finish_cell(preps[s], choices[s]) for s in preps}
    coverage = [clk.CoverageCell(s, clocks[s].spans(), arrivals[s].kd_ns) for s in preps]
    return Arrivals(arrivals, preps, coverage, clocks, choices)
