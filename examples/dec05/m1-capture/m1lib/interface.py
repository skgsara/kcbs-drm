"""The replay output contract as a consumer reads it (ANALYSIS-SPEC 6.2, contract C-1; ROLE1-TRUTH-SPEC 3.1;
LISTEN-SESSION-SPEC 2.1 to 2.4), and the writer side that produces one frequency's files.

Reader (what the ROLE1 audit and the LISTEN generator each do with a block output tree):
  check_report            report.json top-level keys, constants (equal to the spec's and ACCEPT_MARGIN equal to the
                          frozen module and to 5.0), pins and canary present
  frequency_entry         frequencies[<kHz>] with its keys valid, reasons, partial, stage, outputs, checks, totals
  read_frequency_block    refuses a frequency-block with valid=false (valid_false) or partial=true (partial) before it
                          reads a file; checks the sha256 of every file read against report.json outputs
                          (manifest_mismatch); checks the units sidecar; reads keys (legacy_choice, margin8_missing),
                          groups (missing_column_<name>) and units; applies the padding rule (a counter with a units row
                          and no keys row is accepted false and in no table) and refuses an accepted group that lacks a
                          phase (units_incomplete)
Refusals carry reasons and a run_level flag (contract.Refusal): run-level refusals stop a run, the others make one
frequency-block NOT MEASURED while the other blocks and frequencies go on.

Writer: write_frequency_block writes keys, units (npz and sidecar) and groups for one frequency and returns the sha256
of each file as report.json lists it under outputs. The report itself and the other files belong to the driver.

Importing this module has no side effects.
"""
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import contract, groups, keys, units
from .contract import Refusal

ROLE1_GROUPS_REQUIRED = ('counter', 'prov', 'rescue', 'mixed_rx')     # ROLE1-TRUTH-SPEC 3.1
ROLE1_GROUPS_REQUIRED_WITH_LABELS = ('window_ms', 'edge')              # added when labels_<kHz>.json exists (3.1, T8)


# ----------------------------------------------------------------------------------------------------------------
# report.json
# ----------------------------------------------------------------------------------------------------------------
def check_report(report):
    """Structure and constants of report.json. A missing top-level member is a ValueError; constants that differ from
    the spec's table (T_REF_MS, C_REF, W_MS, D_MS, LAMBDA_MS, ACCEPT_MARGIN), or an ACCEPT_MARGIN that differs from the
    value imported from the frozen module or from 5.0, are the run-level refusal constants_mismatch."""
    for k in contract.REPORT_KEYS:
        if k not in report:
            raise ValueError('report.json lacks %s' % k)
    consts = report['constants']
    if not isinstance(consts, dict) or consts != contract.CONSTANTS:
        raise Refusal(['constants_mismatch'], {'report': consts, 'expected': contract.CONSTANTS}, run_level=True)
    if float(consts['ACCEPT_MARGIN']) != keys.accept_margin():
        raise Refusal(['constants_mismatch'], {'ACCEPT_MARGIN': consts['ACCEPT_MARGIN']}, run_level=True)
    if not isinstance(report['pins'], dict):
        raise ValueError('report.json pins is not an object')
    if report['canary'] is None:
        raise ValueError('report.json canary is null')
    if not isinstance(report['frequencies'], dict):
        raise ValueError('report.json frequencies is not an object')


def frequency_entry(report, frequency_khz):
    """report['frequencies'][<kHz>], validated, or None when the block has no entry for the frequency (absent, which is
    not a refusal)."""
    entry = report['frequencies'].get(str(int(frequency_khz)))
    if entry is None:
        return None
    for k in contract.FREQUENCY_ENTRY_KEYS:
        if k not in entry:
            raise ValueError('frequencies[%d] lacks %s' % (frequency_khz, k))
    if not isinstance(entry['valid'], bool) or not isinstance(entry['partial'], bool):
        raise ValueError('valid and partial are booleans')
    if not isinstance(entry['reasons'], list) or not all(isinstance(r, str) for r in entry['reasons']):
        raise ValueError('reasons is a list of strings')
    if entry['stage'] not in contract.STAGES:
        raise ValueError('stage %r is not one of %s' % (entry['stage'], list(contract.STAGES)))
    for k in ('outputs', 'checks', 'totals'):
        if not isinstance(entry[k], dict):
            raise ValueError('%s is not an object' % k)
    return entry


def not_measured_reasons(entry):
    """[] when the frequency-block is measured; valid_false when valid is false and partial when partial is true (both,
    in that order, when both)."""
    reasons = []
    if entry['valid'] is False:
        reasons.append('valid_false')
    if entry['partial'] is True:
        reasons.append('partial')
    return reasons


# ----------------------------------------------------------------------------------------------------------------
# padding rule, units completeness, cross-file consistency
# ----------------------------------------------------------------------------------------------------------------
def pad_keys(table, units_table):
    """The padding rule (ROLE1-TRUTH-SPEC 3.1, LISTEN-SESSION-SPEC 4.1): work over the union of the counters of the
    keys file and the units file; a counter with a units row and no keys row has accepted false and ks all zero.
    Returns (counters int64, accepted bool, ks uint8 (N,16))."""
    union = np.union1d(table.counters, units_table.counters).astype(np.int64)
    accepted = np.zeros(union.shape[0], bool)
    ks = np.zeros((union.shape[0], 16), np.uint8)
    pos = np.searchsorted(union, table.counters)
    accepted[pos] = table.accepted
    ks[pos] = table.ks
    return union, accepted, ks


def units_incomplete(accepted_counters, units_table):
    """The accepted groups that do not have all three phases among the rows with held and in_time true."""
    bits = units_table.usable_bits()
    return [int(c) for c in accepted_counters if bits.get(int(c), 0) != 7]


def keys_groups_mismatches(table, grp):
    """Cross-checks between keys_<kHz>.npz and groups_<kHz>.csv. Returns {name: [counters]} with empty lists for the
    checks that hold: row_set (keys rows are exactly the groups with a non-empty choice, i.e. the complete_in groups),
    accepted, choice, alt_choice, rescue (npz stored field against the csv column: the anomaly
    rescue_field_mismatch), margin5, margin8 (text spelling of the float32 value; an idle +inf is an empty field),
    prev_used, t_complete_ns."""
    out = {k: [] for k in ('row_set', 'accepted', 'choice', 'alt_choice', 'rescue', 'margin5', 'margin8', 'prev_used',
                           't_complete_ns')}
    rows = grp.by_counter()
    in_csv = sorted(c for c, r in rows.items() if r.get('choice', '') != '')
    in_keys = table.counters.tolist()
    if in_csv != in_keys:
        out['row_set'] = sorted(set(in_csv) ^ set(in_keys))
    for c, rescue in ((c, r.get('rescue', '')) for c, r in rows.items() if r.get('choice', '') == ''):
        if rescue not in ('', '0'):
            out['rescue'].append(c)
    for i, c in enumerate(in_keys):
        r = rows.get(c)
        if r is None:
            continue
        if r['accepted'] != ('1' if table.accepted[i] else '0'):
            out['accepted'].append(c)
        if r['choice'] != str(int(table.choice[i])):
            out['choice'].append(c)
        if r['alt_choice'] != str(int(table.alt_choice[i])):
            out['alt_choice'].append(c)
        if r['rescue'] != str(int(table.rescue[i])):
            out['rescue'].append(c)
        if r['margin5'] != contract.margin_text(table.margin5_f32[i]):
            out['margin5'].append(c)
        if r['margin8'] != contract.margin_text(table.margin8_f32[i]):
            out['margin8'].append(c)
        if r['prev_used'] != ('1' if table.prev_used[i] else '0'):
            out['prev_used'].append(c)
        if r['t_complete_ns'] != str(int(table.t_complete_ns[i])):
            out['t_complete_ns'].append(c)
    return {k: sorted(set(v)) for k, v in out.items()}


def units_groups_mismatches(units_table, grp):
    """B6-style cross-check of units_<kHz>.npz against groups_<kHz>.csv: the held rows of a counter equal its admitted
    bits (bit p = phase p); every csv held bit (merged_any) has a units row; held implies in_time (also checked on
    read). Returns {name: [counters]}: admitted, held_has_row."""
    held = units_table.held_bits()
    rows_by = {}
    for c, p in zip(units_table.counters.tolist(), units_table.phases.tolist()):
        rows_by[c] = rows_by.get(c, 0) | (1 << p)
    out = {'admitted': [], 'held_has_row': []}
    seen = set()
    for r in grp.rows:
        c = int(r['counter'])
        seen.add(c)
        adm = int(r['admitted']) if r['admitted'] != '' else 0
        if held.get(c, 0) != adm:
            out['admitted'].append(c)
        hb = int(r['held']) if r['held'] != '' else 0
        if hb & ~rows_by.get(c, 0):
            out['held_has_row'].append(c)
    out['admitted'].extend(c for c in held if c not in seen)
    return {k: sorted(set(v)) for k, v in out.items()}


# ----------------------------------------------------------------------------------------------------------------
# reading one frequency-block
# ----------------------------------------------------------------------------------------------------------------
@dataclass(eq=False)
class FrequencyBlock:
    """One measured frequency-block as the consumers read it. counters/accepted/ks: the padded union of keys and units
    counters; accepted_counters: the counters of the accepted groups (the audit population before its own filters);
    anomalies: {name: [counters]} (no effect on any status); mixed_rx_counters: groups with mixed_rx = 1."""
    frequency_khz: int
    entry: dict
    keys: object
    units: object
    groups: object
    sidecar: dict
    counters: np.ndarray
    accepted: np.ndarray
    ks: np.ndarray
    accepted_counters: list
    anomalies: dict
    mixed_rx_counters: list


def _output_path(out_dir, name):
    return Path(out_dir) / name


def _check_output_hash(out_dir, entry, name):
    path = _output_path(out_dir, name)
    listed = entry['outputs'].get(name)
    if listed is None or not path.is_file():
        raise Refusal(['manifest_mismatch'], {'what': 'output not listed or not on disk', 'file': name}, run_level=True)
    got = contract.sha256_file(path)
    if got != listed:
        raise Refusal(['manifest_mismatch'], {'what': 'outputs sha256', 'file': name, 'listed': listed, 'read': got},
                      run_level=True)
    return path


def groups_required_for(out_dir, frequency_khz):
    """The required columns of groups_<kHz>.csv (ROLE1-TRUTH-SPEC 3.1): counter, prov, rescue and mixed_rx always, and
    window_ms and edge when labels_<kHz>.json exists. The spec does not say where it must exist; the reading here is the
    literal one, a file of that name in the block output directory next to groups_<kHz>.csv (spec_issues of Step 2)."""
    required = ROLE1_GROUPS_REQUIRED
    if _output_path(out_dir, 'labels_%d.json' % int(frequency_khz)).is_file():
        required = required + ROLE1_GROUPS_REQUIRED_WITH_LABELS
    return required


def read_frequency_block(out_dir, frequency_khz, report, groups_required=None):
    """Read frequency frequency_khz of the block output tree out_dir against its report (a dict). groups_required None
    means groups_required_for(out_dir, frequency_khz); a caller may pass its own list of column names.

    Returns a FrequencyBlock, or returns None when the report has no entry for the frequency (absent, not a refusal).
    Raises Refusal: run_level (constants_mismatch, manifest_mismatch) or block-level with reasons valid_false, partial
    (decided from the report before any file is read: a partial frequency publishes no file), legacy_choice,
    margin8_missing, missing_column_<name>, units_incomplete (counters listed in detail)."""
    khz = int(frequency_khz)
    check_report(report)
    entry = frequency_entry(report, khz)
    if entry is None:
        return None
    reasons = not_measured_reasons(entry)
    if reasons:
        raise Refusal(reasons, {'report_reasons': list(entry['reasons']), 'stage': entry['stage']})
    kp = _check_output_hash(out_dir, entry, 'keys_%d.npz' % khz)
    up = _check_output_hash(out_dir, entry, 'units_%d.npz' % khz)
    sp = _check_output_hash(out_dir, entry, 'units_%d.json' % khz)
    gp = _check_output_hash(out_dir, entry, 'groups_%d.csv' % khz)
    side = units.read_sidecar(sp)
    units.check_sidecar(side, khz, up)
    if side['spec_sha256'] != report['spec_sha256']:
        raise Refusal(['manifest_mismatch'], {'what': 'sidecar spec_sha256 differs from report.json'}, run_level=True)
    if groups_required is None:
        groups_required = groups_required_for(out_dir, khz)
    reasons, detail = [], {}
    ktab = grp = None
    try:
        ktab = keys.read_keys_npz(kp)
    except Refusal as e:
        reasons += e.reasons
        detail.update(e.detail)
    try:
        grp = groups.read_groups_csv(gp, groups_required)
    except Refusal as e:
        reasons += e.reasons
        detail.update(e.detail)
    if reasons:
        raise Refusal(reasons, detail)
    utab = units.read_units_npz(up)
    counters, accepted, ks = pad_keys(ktab, utab)
    acc_counters = [int(c) for c in counters[accepted]]
    missing = units_incomplete(acc_counters, utab)
    if missing:
        raise Refusal(['units_incomplete'], {'counters': missing})
    anomalies = dict(ktab.anomalies)
    if 'rescue' in grp.header:
        bad = keys_groups_mismatches(ktab, grp)['rescue']
        if bad:
            anomalies['rescue_field_mismatch'] = sorted(set(anomalies.get('rescue_field_mismatch', [])) | set(bad))
    return FrequencyBlock(frequency_khz=khz, entry=entry, keys=ktab, units=utab, groups=grp, sidecar=side,
                          counters=counters, accepted=accepted, ks=ks, accepted_counters=acc_counters,
                          anomalies=anomalies, mixed_rx_counters=grp.mixed_rx_counters())


# ----------------------------------------------------------------------------------------------------------------
# writing one frequency's files
# ----------------------------------------------------------------------------------------------------------------
def write_frequency_block(out_dir, frequency_khz, key_records, unit_rows, group_rows, cells, manifest_commit,
                          spec_sha256):
    """Write keys_<kHz>.npz, units_<kHz>.npz, units_<kHz>.json and groups_<kHz>.csv into out_dir (it must exist).

    key_records: GroupKey records of the complete_in groups (keys.build_keys_arrays); unit_rows: (counter, phase, du or
    None, in_time) rows (units.build_units_arrays); group_rows: dicts for groups.groups_csv_text; cells: the sidecar
    cells (units.build_sidecar). Returns {file name: sha256}, the dict report.json lists under outputs."""
    khz = int(frequency_khz)
    out_dir = Path(out_dir)
    outputs = {}
    outputs['keys_%d.npz' % khz] = keys.write_keys_npz(out_dir / ('keys_%d.npz' % khz), key_records)
    written = units.write_units(out_dir, khz, unit_rows, cells, manifest_commit, spec_sha256)
    outputs['units_%d.npz' % khz] = written['npz'][1]
    outputs['units_%d.json' % khz] = written['json'][1]
    outputs['groups_%d.csv' % khz] = groups.write_groups_csv(out_dir / ('groups_%d.csv' % khz), group_rows)
    return outputs


def load_report(path):
    """report.json as a dict (no check; check_report and read_frequency_block do that)."""
    return json.loads(Path(path).read_text(encoding='ascii'))
