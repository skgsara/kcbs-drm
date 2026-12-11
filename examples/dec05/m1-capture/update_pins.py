#!/usr/bin/env python3
"""Single-source pin and manifest updater / verifier for M1 (contract C-3).

Reads current disk SHA-256 digests and computes the EVS C source tree hash,
then verifies (--check) or atomically regenerates (--write) all pinned hash
tables, JSON pin records, audit/canary wrapper pin constants, and manifests
under examples/dec05/m1-capture.

Stdlib-only by design so both work/venv311 and work/venv313 can execute it
and so the LISTEN runtime import closure (B14) stays unaffected.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence


class PinError(RuntimeError):
    """Raised when pin verification or spec/manifest parsing fails."""


M1_DIR_REL = 'examples/dec05/m1-capture'
WRAPPER_REL = 'examples/dec05/m1-capture/receiver_m8.py'

ANALYSIS_SPEC_REL = 'examples/dec05/m1-capture/ANALYSIS-SPEC.md'
ROLE1_SPEC_REL = 'examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md'
LISTEN_SPEC_REL = 'examples/dec05/m1-capture/LISTEN-SESSION-SPEC.md'

ANALYSIS_PINS_REL = 'examples/dec05/m1-capture/results/spec-evidence/analysis/pins.json'
LISTEN_PINS_REL = 'examples/dec05/m1-capture/results/spec-evidence/listen/pins.json'
LISTEN_EVS_TREE_CSV_REL = 'examples/dec05/m1-capture/results/spec-evidence/listen/evs-c-tree.csv'

ANALYSIS_MANIFEST_REL = 'examples/dec05/m1-capture/results/spec-evidence/analysis/MANIFEST.json'
ROLE1_MANIFEST_REL = 'examples/dec05/m1-capture/results/spec-evidence/role1/MANIFEST.json'
LISTEN_MANIFEST_REL = 'examples/dec05/m1-capture/results/spec-evidence/listen/MANIFEST.json'

ROLE1_AUDIT_REL = 'examples/dec05/m1-capture/role1_audit.py'
CANARY_PY_REL = 'examples/dec05/m1-capture/m1lib/canary.py'

EVS_C_ROOT_REL = 'work/ref/evs/src/c-code'
TRACED_BIN_REL = 'work/evs_traced/EVS_dec_traced'
TRACED_SRC_REL = 'work/evs_traced/decoder_traced.c'
MODEL_REL = 'models/kcbs-text-keys-v1.npz'

ANALYSIS_HARD_PINS_BASE: tuple[str, ...] = (
    'scripts/group_text_keys.py',
    'scripts/group_key_audit.py',
    'scripts/group_store.py',
    'scripts/keyed_listen.py',
    'models/kcbs-text-keys-v1.npz',
    'examples/dec05/m1-capture/mode_mix.py',
)

ANALYSIS_INFO_ONLY: tuple[str, ...] = (
    'build/apply_kcbs_patch.py',
    'build/dream-src/dream',
    'scripts/receive_drm_iq.py',
    'scripts/record_ubersdr_iq.py',
    'work/evs_gcc_independent/EVS_dec',
    'work/evs_traced/EVS_dec_traced',
    'work/evs_traced/decoder_traced.c',
)

ROLE1_BASE_ORDER: tuple[str, ...] = (
    'scripts/group_text_keys.py',
    'scripts/group_key_audit.py',
    'models/kcbs-text-keys-v1.npz',
    'scripts/group_store.py',
    'scripts/keyed_listen.py',
    'examples/dec05/m1-capture/mode_mix.py',
    'work/evs_traced/EVS_dec_traced',
)

LISTEN_31_FILES: tuple[str, ...] = (
    'scripts/keyed_listen.py',
    'scripts/group_key_audit.py',
    'examples/dec04/scheduler/scheduler.py',
    'examples/dec04/scheduler/frame_policy.py',
    'examples/dec03/live-v2/hidden_listen_v2.py',
    'examples/dec03/live/hidden_listen.py',
    'examples/dec03/syn/syn_listen.py',
    'examples/dec03/v4-k64/null_summary.py',
    'scripts/group_text_keys.py',
    'scripts/group_store.py',
    'scripts/project_evs_group.py',
    'scripts/estimate_kcbs_music.py',
    'scripts/kcbs_music_waveform.py',
    'scripts/estimate_kcbs_speech.py',
    'models/kcbs-music-estimator-v1.npz',
    'work/evs_gcc_independent/EVS_dec',
    'work/phase1/streams/eval/nov27-programme.npz',
    'work/phase1/streams/eval/wangjaesan-02-seashore.npz',
    'work/phase1/streams/prior/wjs-01-happy-country.npz',
    'work/phase1/streams/prior/wjs-07-wellside.npz',
    'examples/dec05/m1-capture/mode_mix.py',
)

LISTEN_32_FILES: tuple[str, ...] = (
    'work/dec03-rerank/model-v3-signed-nostatic.pkl',
    'examples/dec03/lsf-pair/lsf_joint.py',
    'examples/dec03/lsf-pair/lsf_solve.py',
    'examples/dec03/lsf-pair/lsf_sweep.py',
    'examples/dec03/lsf-pair/rerank.py',
    'examples/dec03/pitch-byte/pitch_solve.py',
    'examples/dec03/pitch-byte/pitch_dev2.py',
    'examples/dec03/gain-bytes/gain_solve.py',
    'scripts/mask_method_params.py',
    'work/devsets/devvals.npz',
    'work/devsets/dev0448.npz',
    'work/devsets/dev1246.npz',
    'work/dec03-lsf/EVS_dec_lsfsweep',
    'work/ref/evs/src/c-code/lib_com/rom_com.c',
)

LISTEN_35_FILES_BASE: tuple[str, ...] = (
    'scripts/build_evs_gcc_independent.py',
    'scripts/check_evs_origin.py',
    'scripts/compare_evs_group.py',
    'scripts/evs_direct_acoustics.py',
    'scripts/evs_direct_tcx.py',
    'scripts/received_evs_packets.py',
    'scripts/render_continuous.py',
    'scripts/tail_fill_audit.py',
)

LISTEN_PINS_JSON_BASE_ORDER: tuple[str, ...] = (
    LISTEN_31_FILES[:15]
    + ('examples/dec05/m1-capture/mode_mix.py',)
    + LISTEN_31_FILES[15:20]
    + LISTEN_32_FILES
    + LISTEN_35_FILES_BASE
)

ROLE1_WRAPPER_ROLE = (
    'pin only: M8 gate wrapper (rule RF, ANALYSIS-SPEC 3.12); required for --rf-gate gated'
)
LISTEN_WRAPPER_WHY = (
    'M8 gate wrapper (rule RF, ANALYSIS-SPEC 3.12); pinned at freeze commit'
)
DEFAULT_NOT_YET_PINNED = {
    'file': WRAPPER_REL,
    'exists': False,
    'reason': (
        'stage-2 deliverable of the ANALYSIS spec (3.12); the one pin script '
        'fills its row in 3.5 and here when the file exists (freeze commit)'
    ),
}

_HEX64_RE = re.compile(r'^[0-9a-f]{64}$')
_HEX40_RE = re.compile(r'^[0-9a-f]{40}$')
_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_EVS_TREE_PROSE_RE = re.compile(
    r'(listing:\s+)(\d+)(\s+files\s+\(\*\.c and \*\.h\),\s+`sha256sum`\s+lines\s+with\s+a\s+\./\s+prefix\s+sorted\s+by\s+path\s+under\s+LC_ALL=C;\s+the\s+sha256\s+of\s+that\s+listing\s+is\s+)([0-9a-f]{64})(\s+\(per-file hashes in `evs-c-tree\.csv`\)\.)'
)
_HARD_PINS_HDR_RE = re.compile(
    r'^(Hard pins \()(six|seven)( files, sha256, verified )(\d{4}-\d{2}-\d{2})(;.*)$'
)
_TRACED_PROSE_RE = re.compile(r'(EVS_dec_traced \(sha256 )([0-9a-f]{64})(\))')
_TRACED_SRC_PROSE_RE = re.compile(r'(decoder_traced\.c \(sha256 )([0-9a-f]{64})(;)')


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    if not path.is_file():
        raise PinError(f'Missing required pinned file: {path}')
    h = hashlib.sha256()
    with path.open('rb') as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _read_text_lf(path: Path) -> str:
    if not path.is_file():
        raise PinError(f'Missing required target file: {path}')
    try:
        text = path.read_bytes().decode('utf-8')
    except UnicodeDecodeError as exc:
        raise PinError(f'Invalid UTF-8 in {path}: {exc}') from exc
    if '\r' in text:
        raise PinError(f'Unexpected CR/CRLF line ending in {path}')
    return text


def _read_json(path: Path) -> tuple[bytes, dict[str, Any]]:
    if not path.is_file():
        raise PinError(f'Missing required JSON file: {path}')
    raw = path.read_bytes()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise PinError(f'Invalid UTF-8 in {path}: {exc}') from exc
    if '\r' in text:
        raise PinError(f'Unexpected CR/CRLF line ending in {path}')
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PinError(f'Invalid JSON in {path}: {exc}') from exc
    if not isinstance(doc, dict):
        raise PinError(f'Expected JSON object at top level of {path}')
    return raw, doc


def compute_evs_c_tree(repo_root: Path) -> tuple[str, str, int]:
    """Compute (csv_text, tree_sha256, file_count) for work/ref/evs/src/c-code."""
    evs_dir = repo_root / EVS_C_ROOT_REL
    if not evs_dir.is_dir():
        raise PinError(f'Missing EVS C source directory: {evs_dir}')
    candidates = [
        p
        for p in evs_dir.rglob('*')
        if p.is_file() and p.suffix in ('.c', '.h')
    ]
    if not candidates:
        raise PinError(f'No .c/.h files found under {evs_dir}')
    items = sorted(
        (('./' + p.relative_to(evs_dir).as_posix(), p) for p in candidates),
        key=lambda item: item[0].encode('utf-8'),
    )
    csv_lines = ['file,sha256\n']
    sum_lines: list[str] = []
    for rel_dot, path in items:
        digest = sha256_file(path)
        csv_lines.append(f'{rel_dot},{digest}\n')
        sum_lines.append(f'{digest}  {rel_dot}\n')
    csv_text = ''.join(csv_lines)
    tree_sha256 = sha256_bytes(''.join(sum_lines).encode('utf-8'))
    return csv_text, tree_sha256, len(items)


def compute_disk_hashes(repo_root: Path, pin_wrapper: bool) -> dict[str, str]:
    """Hash every required pinned/info file strictly by explicit path."""
    paths = set(ANALYSIS_HARD_PINS_BASE)
    paths.update(ANALYSIS_INFO_ONLY)
    paths.update(LISTEN_31_FILES)
    paths.update(LISTEN_32_FILES)
    paths.update(LISTEN_35_FILES_BASE)
    if pin_wrapper:
        paths.add(WRAPPER_REL)
    return {rel: sha256_file(repo_root / rel) for rel in sorted(paths)}


def _parse_pipe_row(raw_line: str, expected_cols: int, context: str) -> list[str]:
    stripped = raw_line.strip()
    if not (stripped.startswith('|') and stripped.endswith('|')):
        raise PinError(f'Malformed markdown table row in {context}: {raw_line!r}')
    cells = [c.strip() for c in stripped[1:-1].split('|')]
    if len(cells) != expected_cols:
        raise PinError(
            f'Expected {expected_cols} columns in {context}, got {len(cells)}: {raw_line!r}'
        )
    if not _HEX64_RE.fullmatch(cells[1]):
        raise PinError(f'Invalid 64-hex sha256 in {context} for {cells[0]!r}: {cells[1]!r}')
    return cells


def _rewrite_table_at(
    lines: list[str],
    header_idx: int,
    header_exact: str,
    sep_exact: str,
    expected_cols: int,
    allowed_orders: Sequence[tuple[str, ...]],
    target_order: Sequence[str],
    hashes: dict[str, str],
    context: str,
    new_row_tail: dict[str, list[str]] | None = None,
) -> list[str]:
    if lines[header_idx].strip() != header_exact:
        raise PinError(f'Unexpected table header in {context}: {lines[header_idx]!r}')
    if header_idx + 1 >= len(lines) or lines[header_idx + 1].strip() != sep_exact:
        raise PinError(f'Missing table separator after header in {context}')

    data_start = header_idx + 2
    data_end = data_start
    while data_end < len(lines) and lines[data_end].lstrip().startswith('|'):
        data_end += 1

    if data_end == data_start:
        raise PinError(f'Empty pin table in {context}')

    parsed_rows: dict[str, list[str]] = {}
    observed_keys: list[str] = []
    for idx in range(data_start, data_end):
        cells = _parse_pipe_row(lines[idx], expected_cols, context)
        key = cells[0]
        if key in parsed_rows:
            raise PinError(f'Duplicate pin row {key!r} in {context}')
        parsed_rows[key] = cells[2:]
        observed_keys.append(key)

    if tuple(observed_keys) not in allowed_orders:
        raise PinError(
            f'Unexpected pin row set/order in {context}: {observed_keys}'
        )

    new_lines: list[str] = []
    for key in target_order:
        if key in parsed_rows:
            tail = parsed_rows[key]
        elif new_row_tail is not None and key in new_row_tail:
            tail = new_row_tail[key]
        else:
            raise PinError(f'No trailing metadata available for new row {key!r} in {context}')
        cells = [key, hashes[key], *tail]
        new_lines.append('| ' + ' | '.join(cells) + ' |')

    return lines[:data_start] + new_lines + lines[data_end:]


def update_analysis_spec(
    text: str,
    hashes: dict[str, str],
    pin_wrapper: bool,
    verified_date: str | None = None,
) -> str:
    """Update ANALYSIS-SPEC.md Section 6.5 hard-pin table & TRACED inline hashes."""
    if '\r' in text:
        raise PinError('CRLF detected in ANALYSIS-SPEC.md')
    if verified_date is not None and not _DATE_RE.fullmatch(verified_date):
        raise PinError(f'Invalid --date format {verified_date!r}; expected YYYY-MM-DD')

    had_trailing_nl = text.endswith('\n')
    lines = text.splitlines()

    hdr_indices = [i for i, ln in enumerate(lines) if _HARD_PINS_HDR_RE.match(ln)]
    if len(hdr_indices) != 1:
        raise PinError(
            f'Expected exactly 1 "Hard pins (six/seven files..." line in ANALYSIS-SPEC.md, found {len(hdr_indices)}'
        )
    hdr_idx = hdr_indices[0]
    m_hdr = _HARD_PINS_HDR_RE.match(lines[hdr_idx])
    assert m_hdr is not None
    word = 'seven' if pin_wrapper else 'six'
    date_val = verified_date if verified_date is not None else m_hdr.group(4)
    lines[hdr_idx] = f'{m_hdr.group(1)}{word}{m_hdr.group(3)}{date_val}{m_hdr.group(5)}'

    table_hdr_idx = None
    for idx in range(hdr_idx + 1, min(hdr_idx + 12, len(lines))):
        if lines[idx].strip() == '| file | sha256 |':
            table_hdr_idx = idx
            break
    if table_hdr_idx is None:
        raise PinError('Could not locate "| file | sha256 |" header in ANALYSIS-SPEC 6.5')

    base_order = tuple(ANALYSIS_HARD_PINS_BASE)
    with_wrapper = base_order + (WRAPPER_REL,)
    target = with_wrapper if pin_wrapper else base_order

    lines = _rewrite_table_at(
        lines=lines,
        header_idx=table_hdr_idx,
        header_exact='| file | sha256 |',
        sep_exact='|---|---|',
        expected_cols=2,
        allowed_orders=(base_order, with_wrapper),
        target_order=target,
        hashes=hashes,
        context='ANALYSIS-SPEC 6.5',
        new_row_tail={WRAPPER_REL: []},
    )

    # Bound inline INFO-only TRACED hash edits strictly to the INFO-only paragraph immediately after the table.
    info_start = None
    for idx in range(table_hdr_idx + 2, min(table_hdr_idx + 20, len(lines))):
        if lines[idx].startswith('INFO only ('):
            info_start = idx
            break
    if info_start is None:
        raise PinError('Could not locate "INFO only (" paragraph in ANALYSIS-SPEC 6.5')

    info_end = info_start
    while info_end < len(lines) and not lines[info_end].startswith('Canary ('):
        info_end += 1
    if info_end == len(lines):
        raise PinError('Could not locate closing "Canary (" boundary after ANALYSIS-SPEC 6.5')

    para = '\n'.join(lines[info_start:info_end])
    para, n_traced = _TRACED_PROSE_RE.subn(
        lambda m: f"{m.group(1)}{hashes[TRACED_BIN_REL]}{m.group(3)}", para
    )
    if n_traced != 1:
        raise PinError(f'Expected 1 EVS_dec_traced inline sha256 in ANALYSIS-SPEC 6.5, found {n_traced}')
    para, n_src = _TRACED_SRC_PROSE_RE.subn(
        lambda m: f"{m.group(1)}{hashes[TRACED_SRC_REL]}{m.group(3)}", para
    )
    if n_src != 1:
        raise PinError(f'Expected 1 decoder_traced.c inline sha256 in ANALYSIS-SPEC 6.5, found {n_src}')

    lines = lines[:info_start] + para.split('\n') + lines[info_end:]
    return '\n'.join(lines) + ('\n' if had_trailing_nl else '')


def update_role1_spec(text: str, hashes: dict[str, str], pin_wrapper: bool) -> str:
    """Update ROLE1-TRUTH-SPEC.md Section 3.12 pin table (EVS_dec_traced always last)."""
    if '\r' in text:
        raise PinError('CRLF detected in ROLE1-TRUTH-SPEC.md')
    had_trailing_nl = text.endswith('\n')
    lines = text.splitlines()

    hdr_indices = [i for i, ln in enumerate(lines) if ln.strip() == '| file | sha256 | role here |']
    if len(hdr_indices) != 1:
        raise PinError(
            f'Expected exactly 1 "| file | sha256 | role here |" table in ROLE1-TRUTH-SPEC.md, found {len(hdr_indices)}'
        )
    hdr_idx = hdr_indices[0]

    base_order = ROLE1_BASE_ORDER
    with_wrapper = ROLE1_BASE_ORDER[:-1] + (WRAPPER_REL, ROLE1_BASE_ORDER[-1])
    target = with_wrapper if pin_wrapper else base_order

    lines = _rewrite_table_at(
        lines=lines,
        header_idx=hdr_idx,
        header_exact='| file | sha256 | role here |',
        sep_exact='|---|---|---|',
        expected_cols=3,
        allowed_orders=(base_order, with_wrapper),
        target_order=target,
        hashes=hashes,
        context='ROLE1-TRUTH-SPEC 3.12',
        new_row_tail={WRAPPER_REL: [ROLE1_WRAPPER_ROLE]},
    )
    return '\n'.join(lines) + ('\n' if had_trailing_nl else '')


def update_listen_spec(
    text: str,
    hashes: dict[str, str],
    pin_wrapper: bool,
    tree_sha256: str,
    tree_file_count: int,
) -> str:
    """Update LISTEN-SESSION-SPEC.md Sections 3.1, 3.2, C-tree hash, and 3.5."""
    if '\r' in text:
        raise PinError('CRLF detected in LISTEN-SESSION-SPEC.md')
    if not _HEX64_RE.fullmatch(tree_sha256):
        raise PinError(f'Invalid tree_sha256: {tree_sha256!r}')

    had_trailing_nl = text.endswith('\n')
    lines = text.splitlines()

    sec3_starts = [i for i, ln in enumerate(lines) if ln.strip() == '## 3. Pins']
    if len(sec3_starts) != 1:
        raise PinError(f'Expected exactly 1 "## 3. Pins" heading in LISTEN-SESSION-SPEC.md, found {len(sec3_starts)}')
    sec3_start = sec3_starts[0]

    sec3_end = None
    for idx in range(sec3_start + 1, len(lines)):
        if lines[idx].startswith('## '):
            sec3_end = idx
            break
    if sec3_end is None:
        raise PinError('Could not locate closing "## " heading after "## 3. Pins" in LISTEN-SESSION-SPEC.md')

    sec_lines = lines[sec3_start:sec3_end]

    def _find_unique_hdr(hdr: str, sub_label: str) -> int:
        found = [i for i, ln in enumerate(sec_lines) if ln.strip() == hdr]
        if len(found) != 1:
            raise PinError(f'Expected 1 table header {hdr!r} in LISTEN-SESSION-SPEC {sub_label}, found {len(found)}')
        return found[0]

    idx_31 = _find_unique_hdr('| file | sha256 | note |', '3.1')
    sec_lines = _rewrite_table_at(
        lines=sec_lines,
        header_idx=idx_31,
        header_exact='| file | sha256 | note |',
        sep_exact='|---|---|---|',
        expected_cols=3,
        allowed_orders=(LISTEN_31_FILES,),
        target_order=LISTEN_31_FILES,
        hashes=hashes,
        context='LISTEN-SESSION-SPEC 3.1',
    )

    idx_32 = _find_unique_hdr('| file | sha256 | role |', '3.2')
    sec_lines = _rewrite_table_at(
        lines=sec_lines,
        header_idx=idx_32,
        header_exact='| file | sha256 | role |',
        sep_exact='|---|---|---|',
        expected_cols=3,
        allowed_orders=(LISTEN_32_FILES,),
        target_order=LISTEN_32_FILES,
        hashes=hashes,
        context='LISTEN-SESSION-SPEC 3.2',
    )

    idx_35 = _find_unique_hdr('| file | sha256 | why it is in the closure |', '3.5')
    base_35 = LISTEN_35_FILES_BASE
    with_wrapper_35 = LISTEN_35_FILES_BASE + (WRAPPER_REL,)
    target_35 = with_wrapper_35 if pin_wrapper else base_35
    sec_lines = _rewrite_table_at(
        lines=sec_lines,
        header_idx=idx_35,
        header_exact='| file | sha256 | why it is in the closure |',
        sep_exact='|---|---|---|',
        expected_cols=3,
        allowed_orders=(base_35, with_wrapper_35),
        target_order=target_35,
        hashes=hashes,
        context='LISTEN-SESSION-SPEC 3.5',
        new_row_tail={WRAPPER_REL: [LISTEN_WRAPPER_WHY]},
    )

    # Update the EVS C-tree count and SHA-256 strictly within section 3.
    sec_text = '\n'.join(sec_lines)
    sec_text, n_tree = _EVS_TREE_PROSE_RE.subn(
        lambda m: f"{m.group(1)}{tree_file_count}{m.group(3)}{tree_sha256}{m.group(5)}",
        sec_text,
    )
    if n_tree != 1:
        raise PinError(
            f'Expected 1 EVS C-tree listing hash sentence in LISTEN-SESSION-SPEC 3.2, found {n_tree}'
        )

    out_lines = lines[:sec3_start] + sec_text.split('\n') + lines[sec3_end:]
    return '\n'.join(out_lines) + ('\n' if had_trailing_nl else '')


def render_analysis_pins_json(
    existing_doc: dict[str, Any],
    hashes: dict[str, str],
    pin_wrapper: bool,
    verified_date: str | None = None,
) -> dict[str, Any]:
    """Render updated analysis/pins.json object."""
    for req in ('hard_pins', 'info_only', 'note', 'verified_utc'):
        if req not in existing_doc:
            raise PinError(f'Missing key {req!r} in analysis/pins.json')
    if not isinstance(existing_doc.get('note'), str) or not existing_doc['note']:
        raise PinError('Invalid "note" in analysis/pins.json')
    if not isinstance(existing_doc.get('hard_pins'), dict) or not isinstance(existing_doc.get('info_only'), dict):
        raise PinError('Expected dict values for hard_pins and info_only in analysis/pins.json')

    vdate = verified_date if verified_date is not None else existing_doc['verified_utc']
    if not isinstance(vdate, str) or not _DATE_RE.fullmatch(vdate):
        raise PinError(f'Invalid verified_utc in analysis/pins.json: {vdate!r}')

    hard_keys = list(ANALYSIS_HARD_PINS_BASE) + ([WRAPPER_REL] if pin_wrapper else [])
    return {
        'hard_pins': {k: hashes[k] for k in sorted(hard_keys)},
        'info_only': {k: hashes[k] for k in sorted(ANALYSIS_INFO_ONLY)},
        'note': existing_doc['note'],
        'verified_utc': vdate,
    }


def render_listen_pins_json(
    existing_doc: dict[str, Any],
    hashes: dict[str, str],
    pin_wrapper: bool,
    tree_sha256: str,
    tree_file_count: int,
    head: str | None = None,
) -> dict[str, Any]:
    """Render updated listen/pins.json object preserving key ordering."""
    for req in ('head', 'pins', 'evs_c_tree', 'interpreters', 'environment', 'not_yet_pinned'):
        if req not in existing_doc:
            raise PinError(f'Missing key {req!r} in listen/pins.json')

    cur_head = head if head is not None else existing_doc['head']
    if not isinstance(cur_head, str) or not _HEX40_RE.fullmatch(cur_head):
        raise PinError(f'Invalid 40-hex head in listen/pins.json: {cur_head!r}')

    raw_pins = existing_doc['pins']
    if not isinstance(raw_pins, list):
        raise PinError('Expected list for "pins" in listen/pins.json')

    base_listen = LISTEN_PINS_JSON_BASE_ORDER
    with_wrapper_listen = LISTEN_PINS_JSON_BASE_ORDER + (WRAPPER_REL,)
    allowed_set = set(with_wrapper_listen)
    by_file: dict[str, dict[str, Any]] = {}
    observed_files: list[str] = []
    for entry in raw_pins:
        if not isinstance(entry, dict) or 'file' not in entry:
            raise PinError(f'Malformed entry in listen/pins.json "pins": {entry!r}')
        fname = entry['file']
        if fname in by_file:
            raise PinError(f'Duplicate entry {fname!r} in listen/pins.json "pins"')
        if fname not in allowed_set:
            raise PinError(f'Unexpected file {fname!r} in listen/pins.json "pins"')
        by_file[fname] = entry
        observed_files.append(fname)

    if tuple(observed_files) not in (base_listen, with_wrapper_listen):
        raise PinError('Unexpected ordering or missing entry in listen/pins.json "pins"')

    required_entry_keys = ('group', 'unchanged_vs_fa025fda', 'unchanged_vs_stage1c')
    new_pins: list[dict[str, Any]] = []
    for fname in base_listen:
        if fname not in by_file:
            raise PinError(f'Missing base file {fname!r} in listen/pins.json "pins"')
        orig = by_file[fname]
        for ek in required_entry_keys:
            if ek not in orig:
                raise PinError(f'Missing key {ek!r} on entry {fname!r} in listen/pins.json "pins"')
        new_pins.append({
            'file': fname,
            'sha256': hashes[fname],
            'group': orig['group'],
            'unchanged_vs_fa025fda': orig['unchanged_vs_fa025fda'],
            'unchanged_vs_stage1c': orig['unchanged_vs_stage1c'],
        })

    if pin_wrapper:
        orig_w = by_file.get(WRAPPER_REL)
        if orig_w is not None:
            for ek in required_entry_keys:
                if ek not in orig_w:
                    raise PinError(f'Missing key {ek!r} on entry {WRAPPER_REL!r} in listen/pins.json "pins"')
        new_pins.append({
            'file': WRAPPER_REL,
            'sha256': hashes[WRAPPER_REL],
            'group': orig_w['group'] if orig_w else 'wrapper_freeze',
            'unchanged_vs_fa025fda': orig_w['unchanged_vs_fa025fda'] if orig_w else None,
            'unchanged_vs_stage1c': orig_w['unchanged_vs_stage1c'] if orig_w else None,
        })
        not_yet_pinned: Any = []
    else:
        not_yet_pinned = dict(DEFAULT_NOT_YET_PINNED)

    orig_tree = existing_doc['evs_c_tree']
    if not isinstance(orig_tree, dict):
        raise PinError('Expected dict for "evs_c_tree" in listen/pins.json')
    new_tree = {
        'root': EVS_C_ROOT_REL,
        'file_count': tree_file_count,
        'files': orig_tree.get(
            'files',
            '*.c and *.h, sorted by path (LC_ALL=C), lines of sha256sum with ./ prefix',
        ),
        'tree_sha256': tree_sha256,
        'same_as_first_revision': orig_tree.get('same_as_first_revision', True),
        'same_as_stage1c': orig_tree.get('same_as_stage1c', True),
    }

    out: dict[str, Any] = {}
    for k in existing_doc:
        if k == 'head':
            out['head'] = cur_head
        elif k == 'pins':
            out['pins'] = new_pins
        elif k == 'evs_c_tree':
            out['evs_c_tree'] = new_tree
        elif k == 'not_yet_pinned':
            out['not_yet_pinned'] = not_yet_pinned
        else:
            out[k] = existing_doc[k]
    return out


def _find_top_level_assign(tree: ast.Module, name: str, context: str) -> ast.Assign:
    matches: list[ast.Assign] = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == name:
                    matches.append(node)
    if len(matches) != 1:
        raise PinError(f'Expected 1 top-level assignment to {name} in {context}, found {len(matches)}')
    return matches[0]


def update_role1_audit_py(text: str, hashes: dict[str, str], pin_wrapper: bool) -> str:
    """Update MODEL_SHA256, HARD_PINS, TRACED_SHA256, and RECEIVER_M8_SHA256 in role1_audit.py."""
    if '\r' in text:
        raise PinError('CRLF detected in role1_audit.py')
    had_trailing_nl = text.endswith('\n')
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise PinError(f'Syntax error in role1_audit.py: {exc}') from exc

    assign_model = _find_top_level_assign(tree, 'MODEL_SHA256', ROLE1_AUDIT_REL)
    assign_hard = _find_top_level_assign(tree, 'HARD_PINS', ROLE1_AUDIT_REL)
    assign_traced_path = _find_top_level_assign(tree, 'TRACED_PATH', ROLE1_AUDIT_REL)
    assign_traced = _find_top_level_assign(tree, 'TRACED_SHA256', ROLE1_AUDIT_REL)
    assign_rm8_path = _find_top_level_assign(tree, 'RECEIVER_M8_PATH', ROLE1_AUDIT_REL)
    assign_rm8 = _find_top_level_assign(tree, 'RECEIVER_M8_SHA256', ROLE1_AUDIT_REL)

    if not (isinstance(assign_model.value, ast.Constant) and isinstance(assign_model.value.value, str)):
        raise PinError('Expected string literal for MODEL_SHA256 in role1_audit.py')
    if not (isinstance(assign_traced_path.value, ast.Constant) and assign_traced_path.value.value == TRACED_BIN_REL):
        raise PinError(f'Unexpected TRACED_PATH in role1_audit.py')
    if not (isinstance(assign_rm8_path.value, ast.Constant) and assign_rm8_path.value.value == WRAPPER_REL):
        raise PinError(f'Unexpected RECEIVER_M8_PATH in role1_audit.py')
    if not isinstance(assign_hard.value, ast.Dict):
        raise PinError('Expected dict literal for HARD_PINS in role1_audit.py')
    if not (isinstance(assign_traced.value, ast.Constant) and isinstance(assign_traced.value.value, str)):
        raise PinError('Expected string literal for TRACED_SHA256 in role1_audit.py')
    if not (
        isinstance(assign_rm8.value, ast.Constant)
        and (assign_rm8.value.value is None or isinstance(assign_rm8.value.value, str))
    ):
        raise PinError('Expected str or None literal for RECEIVER_M8_SHA256 in role1_audit.py')

    # Verify HARD_PINS keys strictly match the 6 base hard pins.
    hp_keys: list[str] = []
    hp_uses_model_const = False
    for k_node, v_node in zip(assign_hard.value.keys, assign_hard.value.values):
        if not (isinstance(k_node, ast.Constant) and isinstance(k_node.value, str)):
            raise PinError('Expected string literal key in HARD_PINS in role1_audit.py')
        k = k_node.value
        hp_keys.append(k)
        if k == MODEL_REL and isinstance(v_node, ast.Name) and v_node.id == 'MODEL_SHA256':
            hp_uses_model_const = True
        elif isinstance(v_node, ast.Constant) and isinstance(v_node.value, str):
            continue
        else:
            raise PinError(f'Unexpected value expression for HARD_PINS[{k!r}] in role1_audit.py')

    if set(hp_keys) != set(ANALYSIS_HARD_PINS_BASE) or len(hp_keys) != len(ANALYSIS_HARD_PINS_BASE):
        raise PinError(f'Unexpected HARD_PINS keys in role1_audit.py: {hp_keys}')

    lines = text.splitlines()

    def _replace_assign_span(node: ast.Assign, new_block: list[str]) -> None:
        if node.end_lineno is None:
            raise PinError('Missing end_lineno from AST node')
        start = node.lineno - 1
        end = node.end_lineno
        lines[start:end] = new_block

    # Build normalized blocks in descending line order so earlier spans stay valid.
    replacements: list[tuple[ast.Assign, list[str]]] = []
    replacements.append((assign_model, [f'MODEL_SHA256 = {hashes[MODEL_REL]!r}']))

    hp_lines = ['HARD_PINS = {']
    for k in hp_keys:
        if k == MODEL_REL and hp_uses_model_const:
            hp_lines.append(f'    {k!r}: MODEL_SHA256,')
        else:
            hp_lines.append(f'    {k!r}: {hashes[k]!r},')
    hp_lines.append('}')
    replacements.append((assign_hard, hp_lines))
    replacements.append((assign_traced, [f'TRACED_SHA256 = {hashes[TRACED_BIN_REL]!r}']))
    rm8_val = repr(hashes[WRAPPER_REL]) if pin_wrapper else 'None'
    replacements.append((assign_rm8, [f'RECEIVER_M8_SHA256 = {rm8_val}']))

    for node, new_block in sorted(replacements, key=lambda item: item[0].lineno, reverse=True):
        _replace_assign_span(node, new_block)

    out_text = '\n'.join(lines) + ('\n' if had_trailing_nl else '')
    try:
        ast.parse(out_text)
    except SyntaxError as exc:
        raise PinError(f'Generated invalid syntax for role1_audit.py: {exc}') from exc
    return out_text


def update_canary_py(text: str, pin_wrapper: bool) -> str:
    """Update REQUIRED_HARD_PINS in m1lib/canary.py."""
    if '\r' in text:
        raise PinError('CRLF detected in m1lib/canary.py')
    had_trailing_nl = text.endswith('\n')
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise PinError(f'Syntax error in m1lib/canary.py: {exc}') from exc

    assign = _find_top_level_assign(tree, 'REQUIRED_HARD_PINS', CANARY_PY_REL)
    if not isinstance(assign.value, (ast.Tuple, ast.List)):
        raise PinError('Expected tuple or list literal for REQUIRED_HARD_PINS in m1lib/canary.py')
    elts: list[str] = []
    for node in assign.value.elts:
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            raise PinError('Expected string literal elements in REQUIRED_HARD_PINS')
        elts.append(node.value)

    base = ANALYSIS_HARD_PINS_BASE
    with_wrapper = ANALYSIS_HARD_PINS_BASE + (WRAPPER_REL,)
    if tuple(elts) not in (base, with_wrapper):
        raise PinError(f'Unexpected REQUIRED_HARD_PINS elements in m1lib/canary.py: {elts}')

    target = with_wrapper if pin_wrapper else base
    new_block = ['REQUIRED_HARD_PINS = ('] + [f'    {p!r},' for p in target] + [')']
    if assign.end_lineno is None:
        raise PinError('Missing end_lineno on REQUIRED_HARD_PINS AST node')

    lines = text.splitlines()
    lines[assign.lineno - 1 : assign.end_lineno] = new_block
    out_text = '\n'.join(lines) + ('\n' if had_trailing_nl else '')
    try:
        ast.parse(out_text)
    except SyntaxError as exc:
        raise PinError(f'Generated invalid syntax for m1lib/canary.py: {exc}') from exc
    return out_text


def refresh_manifest_doc(
    suite: str,
    existing_doc: dict[str, Any],
    hashes: dict[str, str],
    pin_wrapper: bool,
    spec_sha256: str,
    pins_json_bytes: bytes | None = None,
    evs_csv_bytes: bytes | None = None,
    head: str | None = None,
    stamp_all_spec_shas: bool = False,
) -> dict[str, Any]:
    """Update pins/evs-c-tree/source_hashes/spec_sha256_at_generation entries in MANIFEST.json."""
    if not isinstance(existing_doc, dict):
        raise PinError(f'Expected dict in {suite}/MANIFEST.json')
    if suite in ('analysis', 'listen') and not isinstance(existing_doc.get('files'), dict):
        raise PinError(f'Expected dict for "files" in {suite}/MANIFEST.json')
    doc = json.loads(json.dumps(existing_doc))

    if suite == 'analysis':
        assert pins_json_bytes is not None
        files = doc['files']
        if 'pins.json' not in files or not isinstance(files['pins.json'], dict):
            raise PinError('Missing "pins.json" entry in analysis/MANIFEST.json')
        files['pins.json']['bytes'] = len(pins_json_bytes)
        files['pins.json']['sha256'] = sha256_bytes(pins_json_bytes)
        if stamp_all_spec_shas or 'spec_sha256_at_generation' in doc:
            doc['spec_sha256_at_generation'] = spec_sha256
    elif suite == 'role1':
        assert pins_json_bytes is not None
        sh = doc.get('source_hashes')
        if not isinstance(sh, dict):
            raise PinError('Missing "source_hashes" dict in role1/MANIFEST.json')
        for p in ANALYSIS_HARD_PINS_BASE:
            if p not in sh:
                raise PinError(f'Missing {p!r} in role1/MANIFEST.json source_hashes')
            sh[p] = hashes[p]
        if ANALYSIS_PINS_REL not in sh:
            raise PinError(f'Missing {ANALYSIS_PINS_REL!r} in role1/MANIFEST.json source_hashes')
        sh[ANALYSIS_PINS_REL] = sha256_bytes(pins_json_bytes)
        traced_label = f'{TRACED_BIN_REL} (info only, not a pin)'
        if traced_label not in sh:
            raise PinError(f'Missing {traced_label!r} in role1/MANIFEST.json source_hashes')
        sh[traced_label] = hashes[TRACED_BIN_REL]
        if pin_wrapper:
            sh[WRAPPER_REL] = hashes[WRAPPER_REL]
        else:
            sh.pop(WRAPPER_REL, None)
        if stamp_all_spec_shas or 'spec_sha256_at_generation' in doc:
            doc['spec_sha256_at_generation'] = spec_sha256
    elif suite == 'listen':
        assert pins_json_bytes is not None and evs_csv_bytes is not None
        files = doc['files']
        for fn, data in (('pins.json', pins_json_bytes), ('evs-c-tree.csv', evs_csv_bytes)):
            if fn not in files or not isinstance(files[fn], dict):
                raise PinError(f'Missing {fn!r} entry in listen/MANIFEST.json')
            files[fn]['bytes'] = len(data)
            files[fn]['sha256'] = sha256_bytes(data)
        if head is not None:
            if not _HEX40_RE.fullmatch(head):
                raise PinError(f'Invalid --head value {head!r}')
            doc['head_at_generation'] = head
        doc['spec_sha256_at_generation'] = spec_sha256
    else:
        raise ValueError(f'Unknown suite: {suite!r}')
    return doc


def _infer_pin_wrapper(repo_root: Path) -> bool:
    """Auto-detect whether ANY target already pins receiver_m8.py (partial pin -> True)."""
    any_pinned = False

    ap_raw, ap_doc = _read_json(repo_root / ANALYSIS_PINS_REL)
    hard_pins = ap_doc.get('hard_pins')
    if not isinstance(hard_pins, dict):
        raise PinError(f'Expected dict for "hard_pins" in {ANALYSIS_PINS_REL}')
    if WRAPPER_REL in hard_pins:
        any_pinned = True

    _, lp_doc = _read_json(repo_root / LISTEN_PINS_REL)
    lp_pins = lp_doc.get('pins')
    if not isinstance(lp_pins, list):
        raise PinError(f'Expected list for "pins" in {LISTEN_PINS_REL}')
    if any(e.get('file') == WRAPPER_REL for e in lp_pins if isinstance(e, dict)):
        any_pinned = True
    if lp_doc.get('not_yet_pinned') == []:
        any_pinned = True

    an_text = _read_text_lf(repo_root / ANALYSIS_SPEC_REL)
    if 'Hard pins (seven files' in an_text or f'| {WRAPPER_REL} |' in an_text:
        any_pinned = True

    r1_text = _read_text_lf(repo_root / ROLE1_SPEC_REL)
    if f'| {WRAPPER_REL} |' in r1_text:
        any_pinned = True

    ls_text = _read_text_lf(repo_root / LISTEN_SPEC_REL)
    if f'| {WRAPPER_REL} |' in ls_text:
        any_pinned = True

    ra_text = _read_text_lf(repo_root / ROLE1_AUDIT_REL)
    try:
        ra_tree = ast.parse(ra_text)
    except SyntaxError as exc:
        raise PinError(f'Syntax error in {ROLE1_AUDIT_REL}: {exc}') from exc
    rm8_assign = _find_top_level_assign(ra_tree, 'RECEIVER_M8_SHA256', ROLE1_AUDIT_REL)
    if isinstance(rm8_assign.value, ast.Constant) and rm8_assign.value.value is not None:
        any_pinned = True

    cn_text = _read_text_lf(repo_root / CANARY_PY_REL)
    try:
        cn_tree = ast.parse(cn_text)
    except SyntaxError as exc:
        raise PinError(f'Syntax error in {CANARY_PY_REL}: {exc}') from exc
    rhp_assign = _find_top_level_assign(cn_tree, 'REQUIRED_HARD_PINS', CANARY_PY_REL)
    if isinstance(rhp_assign.value, (ast.Tuple, ast.List)):
        for elt in rhp_assign.value.elts:
            if isinstance(elt, ast.Constant) and elt.value == WRAPPER_REL:
                any_pinned = True

    return any_pinned


def _serialize_sorted_json(doc: dict[str, Any]) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8')


def _serialize_listen_pins_json(doc: dict[str, Any], existing_raw: bytes) -> bytes:
    with_nl = (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8')
    no_nl = json.dumps(doc, indent=1, sort_keys=False).encode('utf-8')
    # Preserve exact no-trailing-LF pre-freeze file when semantically & byte-format identical.
    if existing_raw == no_nl:
        return no_nl
    return with_nl


def build_target_plan(
    repo_root: Path,
    pin_wrapper: bool | None = None,
    verified_date: str | None = None,
    head: str | None = None,
    stamp_all_spec_shas: bool = False,
) -> tuple[bool, dict[str, str], str, int, list[tuple[str, bytes, bytes]]]:
    """Build deterministic target bytes in memory without modifying disk.

    Returns (resolved_pin_wrapper, hashes, tree_sha256, tree_count,
    [(rel_path, existing_bytes, target_bytes), ...]).
    """
    if not (repo_root / M1_DIR_REL).is_dir():
        raise PinError(f'Invalid --repo-root (missing {M1_DIR_REL}): {repo_root}')
    if head is not None and not _HEX40_RE.fullmatch(head):
        raise PinError(f'Invalid --head value {head!r}; expected 40 lowercase hex chars')
    if verified_date is not None and not _DATE_RE.fullmatch(verified_date):
        raise PinError(f'Invalid --date value {verified_date!r}; expected YYYY-MM-DD')

    resolved_pin = _infer_pin_wrapper(repo_root) if pin_wrapper is None else pin_wrapper

    csv_text, tree_sha256, tree_count = compute_evs_c_tree(repo_root)
    hashes = compute_disk_hashes(repo_root, pin_wrapper=resolved_pin)

    # Read current files.
    an_spec_cur = _read_text_lf(repo_root / ANALYSIS_SPEC_REL)
    r1_spec_cur = _read_text_lf(repo_root / ROLE1_SPEC_REL)
    ls_spec_cur = _read_text_lf(repo_root / LISTEN_SPEC_REL)

    evs_csv_path = repo_root / LISTEN_EVS_TREE_CSV_REL
    evs_csv_cur = _read_text_lf(evs_csv_path)

    ap_raw, ap_doc = _read_json(repo_root / ANALYSIS_PINS_REL)
    lp_raw, lp_doc = _read_json(repo_root / LISTEN_PINS_REL)

    ra_cur = _read_text_lf(repo_root / ROLE1_AUDIT_REL)
    cn_cur = _read_text_lf(repo_root / CANARY_PY_REL)

    am_raw, am_doc = _read_json(repo_root / ANALYSIS_MANIFEST_REL)
    rm_raw, rm_doc = _read_json(repo_root / ROLE1_MANIFEST_REL)
    lm_raw, lm_doc = _read_json(repo_root / LISTEN_MANIFEST_REL)

    # Generate JSON pin record first so ANALYSIS-SPEC 6.5 verified date matches verified_utc.
    ap_new_doc = render_analysis_pins_json(ap_doc, hashes, resolved_pin, verified_date=verified_date)
    ap_new_bytes = _serialize_sorted_json(ap_new_doc)

    an_spec_new = update_analysis_spec(
        an_spec_cur, hashes, resolved_pin, verified_date=ap_new_doc['verified_utc']
    ).encode('utf-8')
    r1_spec_new = update_role1_spec(r1_spec_cur, hashes, resolved_pin).encode('utf-8')
    ls_spec_new = update_listen_spec(ls_spec_cur, hashes, resolved_pin, tree_sha256, tree_count).encode('utf-8')

    evs_csv_new = csv_text.encode('utf-8')
    lp_new_doc = render_listen_pins_json(lp_doc, hashes, resolved_pin, tree_sha256, tree_count, head=head)
    lp_new_bytes = _serialize_listen_pins_json(lp_new_doc, lp_raw)

    ra_new_bytes = update_role1_audit_py(ra_cur, hashes, resolved_pin).encode('utf-8')
    cn_new_bytes = update_canary_py(cn_cur, resolved_pin).encode('utf-8')

    # Manifests use the new pin JSON / CSV / spec bytes cleanly without circularity.
    am_new_bytes = _serialize_sorted_json(
        refresh_manifest_doc(
            'analysis',
            am_doc,
            hashes,
            resolved_pin,
            sha256_bytes(an_spec_new),
            pins_json_bytes=ap_new_bytes,
            stamp_all_spec_shas=stamp_all_spec_shas,
        )
    )
    rm_new_bytes = _serialize_sorted_json(
        refresh_manifest_doc(
            'role1',
            rm_doc,
            hashes,
            resolved_pin,
            sha256_bytes(r1_spec_new),
            pins_json_bytes=ap_new_bytes,
            stamp_all_spec_shas=stamp_all_spec_shas,
        )
    )
    lm_new_bytes = _serialize_sorted_json(
        refresh_manifest_doc(
            'listen',
            lm_doc,
            hashes,
            resolved_pin,
            sha256_bytes(ls_spec_new),
            pins_json_bytes=lp_new_bytes,
            evs_csv_bytes=evs_csv_new,
            head=head,
            stamp_all_spec_shas=stamp_all_spec_shas,
        )
    )

    plan: list[tuple[str, bytes, bytes]] = [
        (ANALYSIS_SPEC_REL, an_spec_cur.encode('utf-8'), an_spec_new),
        (ROLE1_SPEC_REL, r1_spec_cur.encode('utf-8'), r1_spec_new),
        (LISTEN_SPEC_REL, ls_spec_cur.encode('utf-8'), ls_spec_new),
        (LISTEN_EVS_TREE_CSV_REL, evs_csv_cur.encode('utf-8'), evs_csv_new),
        (ANALYSIS_PINS_REL, ap_raw, ap_new_bytes),
        (LISTEN_PINS_REL, lp_raw, lp_new_bytes),
        (ROLE1_AUDIT_REL, ra_cur.encode('utf-8'), ra_new_bytes),
        (CANARY_PY_REL, cn_cur.encode('utf-8'), cn_new_bytes),
        (ANALYSIS_MANIFEST_REL, am_raw, am_new_bytes),
        (ROLE1_MANIFEST_REL, rm_raw, rm_new_bytes),
        (LISTEN_MANIFEST_REL, lm_raw, lm_new_bytes),
    ]
    return resolved_pin, hashes, tree_sha256, tree_count, plan


def _first_diff_line(existing: bytes, expected: bytes) -> str:
    ex_lines = existing.decode('utf-8', errors='replace').splitlines()
    xp_lines = expected.decode('utf-8', errors='replace').splitlines()
    for idx, (a, b) in enumerate(zip(ex_lines, xp_lines), 1):
        if a != b:
            return f'line {idx}: got {a[:120]!r} vs expected {b[:120]!r}'
    return f'length {len(ex_lines)} lines ({len(existing)}B) vs expected {len(xp_lines)} lines ({len(expected)}B)'


def check_all(
    repo_root: Path,
    pin_wrapper: bool | None = None,
    verified_date: str | None = None,
    head: str | None = None,
    stamp_all_spec_shas: bool = False,
) -> dict[str, Any]:
    """Verify all targets against disk; raise PinError on any mismatch."""
    resolved_pin, hashes, tree_sha256, tree_count, plan = build_target_plan(
        repo_root=repo_root,
        pin_wrapper=pin_wrapper,
        verified_date=verified_date,
        head=head,
        stamp_all_spec_shas=stamp_all_spec_shas,
    )
    mismatches: list[str] = []
    for rel, existing, expected in plan:
        if existing != expected:
            mismatches.append(f'{rel}: {_first_diff_line(existing, expected)}')

    if mismatches:
        raise PinError('Pin verification failed:\n  ' + '\n  '.join(mismatches))

    return {
        'pin_wrapper': resolved_pin,
        'pinned_files_checked': len(hashes),
        'evs_c_tree_files': tree_count,
        'evs_c_tree_sha256': tree_sha256,
        'targets_checked': len(plan),
    }


def _atomic_write(path: Path, data: bytes) -> None:
    fd, tmp_name = tempfile.mkstemp(prefix='.update_pins_', dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, 'wb') as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        if path.exists():
            os.chmod(tmp_path, stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp_path, path)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def write_all(
    repo_root: Path,
    pin_wrapper: bool | None = None,
    verified_date: str | None = None,
    head: str | None = None,
    stamp_all_spec_shas: bool = False,
) -> dict[str, Any]:
    """Compute all updates in memory first, write atomically on success, then verify."""
    resolved_pin, hashes, tree_sha256, tree_count, plan = build_target_plan(
        repo_root=repo_root,
        pin_wrapper=pin_wrapper,
        verified_date=verified_date,
        head=head,
        stamp_all_spec_shas=stamp_all_spec_shas,
    )

    changed: list[str] = []
    written_backups: list[tuple[Path, bytes]] = []
    try:
        for rel, existing, expected in plan:
            if existing != expected:
                target_path = repo_root / rel
                written_backups.append((target_path, existing))
                _atomic_write(target_path, expected)
                changed.append(rel)
    except BaseException:
        for target_path, orig in reversed(written_backups):
            try:
                _atomic_write(target_path, orig)
            except BaseException:
                pass
        raise

    check_summary = check_all(
        repo_root=repo_root,
        pin_wrapper=resolved_pin,
        verified_date=verified_date,
        head=head,
        stamp_all_spec_shas=stamp_all_spec_shas,
    )
    return {
        **check_summary,
        'changed': changed,
    }


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='Verify (--check) or regenerate (--write) M1 pin tables, JSON pins, and manifests.'
    )
    parser.add_argument(
        '--repo-root',
        type=Path,
        default=_default_repo_root(),
        help='Repository root containing examples/dec05/m1-capture (default: auto-detected).',
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        '--check',
        action='store_true',
        help='Verify every pin table, JSON file, manifest, and code pin without writing (default).',
    )
    mode.add_argument(
        '--write',
        action='store_true',
        help='Atomically regenerate specs, JSON pins, CSV, code pin constants, and manifests.',
    )
    wrap = parser.add_mutually_exclusive_group()
    wrap.add_argument(
        '--pin-wrapper',
        dest='pin_wrapper',
        action='store_true',
        default=None,
        help='Include examples/dec05/m1-capture/receiver_m8.py as pinned (freeze mode).',
    )
    wrap.add_argument(
        '--no-pin-wrapper',
        dest='pin_wrapper',
        action='store_false',
        help='Keep receiver_m8.py unpinned (pre-freeze mode).',
    )
    parser.add_argument(
        '--date',
        default=None,
        help='Optional YYYY-MM-DD value for analysis/pins.json verified_utc and ANALYSIS-SPEC 6.5.',
    )
    parser.add_argument(
        '--head',
        default=None,
        help='Optional 40-char hex git commit SHA for listen/pins.json head and listen/MANIFEST.json.',
    )
    parser.add_argument(
        '--stamp-all-spec-shas',
        action='store_true',
        help='Also write spec_sha256_at_generation into analysis/MANIFEST.json and role1/MANIFEST.json.',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        repo_root = args.repo_root.resolve()
        if args.write:
            summary = write_all(
                repo_root=repo_root,
                pin_wrapper=args.pin_wrapper,
                verified_date=args.date,
                head=args.head,
                stamp_all_spec_shas=args.stamp_all_spec_shas,
            )
            print(
                f'UPDATE_PINS_WRITE_OK targets={summary["targets_checked"]} '
                f'changed={len(summary["changed"])} pin_wrapper={summary["pin_wrapper"]} '
                f'files={summary["pinned_files_checked"]} evs_c={summary["evs_c_tree_files"]}'
            )
            for rel in summary['changed']:
                print(f'  updated: {rel}')
        else:
            summary = check_all(
                repo_root=repo_root,
                pin_wrapper=args.pin_wrapper,
                verified_date=args.date,
                head=args.head,
                stamp_all_spec_shas=args.stamp_all_spec_shas,
            )
            print(
                f'UPDATE_PINS_CHECK_OK targets={summary["targets_checked"]} '
                f'pin_wrapper={summary["pin_wrapper"]} '
                f'files={summary["pinned_files_checked"]} evs_c={summary["evs_c_tree_files"]}'
            )
        return 0
    except PinError as exc:
        print(f'PIN_ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
