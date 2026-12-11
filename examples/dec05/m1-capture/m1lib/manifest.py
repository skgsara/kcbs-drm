"""Block manifest loader and validator (ANALYSIS-SPEC 1.6 and 6.10 refusals R1, R2, R3).

Everything fixed before step 1 of 0.5 lives in examples/dec05/m1-capture/blocks/<block_id>/manifest.json:
the block span [B0, B1), the cell list with sizes and sha256 hashes, and the recorded frequencies.
Importing this module has no side effects; git is invoked read-only only by GitRepo methods.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

from m1lib import cells as cl
from m1lib import clock as clk
from m1lib import contract
from m1lib.contract import Refusal

ALLOWED_FREQUENCIES = (3205, 6140)
ALLOWED_SITES = ('jl1edu', 'edo')
MANIFEST_KEYS = (
    'manifest_version', 'block_id', 'start_utc', 'end_utc', 'frequencies_khz', 'start_end_sha256', 'cells',
)
CELL_KEYS = ('stem', 'site', 'khz', 'wav_bytes', 'wav_sha256', 'receipt_sha256', 'timing_csv_sha256')
_HEX64_RE = re.compile(r'^[0-9a-f]{64}$')
_UTC_RE = re.compile(r'^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$')


def _is_hex64(value):
    return isinstance(value, str) and bool(_HEX64_RE.match(value))


def _utc_to_block_id(text):
    if not isinstance(text, str):
        return None
    m = _UTC_RE.match(text)
    if not m:
        return None
    try:
        dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                      int(m.group(4)), int(m.group(5)), int(m.group(6)), tzinfo=timezone.utc)
    except ValueError:
        return None
    return dt.strftime('%Y%m%dT%H%M%SZ')


class GitRepo:
    """Read-only git queries for a repository checkout."""

    def __init__(self, root):
        self.root = Path(root)

    def _run(self, *args):
        try:
            return subprocess.run(
                ['git', '-C', str(self.root), '-c', 'core.quotepath=off'] + list(args),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
        except OSError as exc:
            return subprocess.CompletedProcess(args, 1, b'', str(exc).encode('ascii', 'replace'))

    def head(self):
        r = self._run('rev-parse', 'HEAD')
        if r.returncode != 0:
            return None
        return r.stdout.decode('ascii', 'replace').strip()

    def in_head(self, rel):
        return self._run('cat-file', '-e', 'HEAD:%s' % rel).returncode == 0

    def same_as_head(self, rel):
        return self._run('diff', '--quiet', 'HEAD', '--', rel).returncode == 0

    def commit_of(self, rel):
        r = self._run('log', '-n', '1', '--format=%H', '--', rel)
        if r.returncode != 0:
            return None
        out = r.stdout.decode('ascii', 'replace').strip()
        return out or None


def _rel_posix(repo_root, path):
    try:
        return Path(path).resolve().relative_to(Path(repo_root).resolve()).as_posix()
    except ValueError:
        return None


def validate_manifest_dict(doc):
    """Validate an already-parsed block manifest against ANALYSIS-SPEC 1.6. Raises Refusal(['R1', 'manifest_malformed'], ...)."""
    if not isinstance(doc, dict):
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'manifest is not a JSON object'}, run_level=True)
    missing = [k for k in MANIFEST_KEYS if k not in doc]
    extra = [k for k in sorted(doc) if k not in MANIFEST_KEYS]
    if missing or extra:
        raise Refusal(['R1', 'manifest_malformed'], {'missing_keys': missing, 'extra_keys': extra}, run_level=True)
    if type(doc['manifest_version']) is not int or doc['manifest_version'] != 1:
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'manifest_version must be 1'}, run_level=True)
    want_id = _utc_to_block_id(doc['start_utc'])
    if want_id is None or _utc_to_block_id(doc['end_utc']) is None:
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'invalid start_utc or end_utc'}, run_level=True)
    if doc['block_id'] != want_id:
        raise Refusal(['R1', 'manifest_malformed'],
                      {'what': 'block_id must match start_utc', 'block_id': doc['block_id'], 'expected': want_id},
                      run_level=True)
    b0_ms = clk.utc_to_ms(doc['start_utc'])
    b1_ms = clk.utc_to_ms(doc['end_utc'])
    if b0_ms >= b1_ms:
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'start_utc must precede end_utc'}, run_level=True)
    se_sha = doc['start_end_sha256']
    if se_sha is not None and not _is_hex64(se_sha):
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'invalid start_end_sha256'}, run_level=True)
    freqs = doc['frequencies_khz']
    if (not isinstance(freqs, list) or not freqs
            or any(type(f) is not int or f not in ALLOWED_FREQUENCIES for f in freqs)
            or freqs != sorted(set(freqs))):
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'frequencies_khz invalid', 'frequencies_khz': freqs},
                      run_level=True)
    cells = doc['cells']
    if not isinstance(cells, list):
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'cells must be a list'}, run_level=True)
    seen_stems = []
    for c in cells:
        if not isinstance(c, dict):
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'cell entry is not an object'}, run_level=True)
        cmiss = [k for k in CELL_KEYS if k not in c]
        cextra = [k for k in sorted(c) if k not in CELL_KEYS]
        if cmiss or cextra:
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'cell keys wrong', 'missing': cmiss, 'extra': cextra},
                          run_level=True)
        try:
            cid = cl.parse_stem(c['stem'])
        except cl.CellNameError as exc:
            raise Refusal(['R1', 'manifest_malformed'], {'what': str(exc), 'stem': c['stem']}, run_level=True)
        if c['site'] not in ALLOWED_SITES or c['site'] != cid.site:
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'cell site mismatch', 'stem': c['stem']}, run_level=True)
        if type(c['khz']) is not int or c['khz'] != cid.khz or c['khz'] not in freqs:
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'cell khz mismatch', 'stem': c['stem']}, run_level=True)
        if type(c['wav_bytes']) is not int or c['wav_bytes'] <= 0:
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'invalid wav_bytes', 'stem': c['stem']}, run_level=True)
        if not _is_hex64(c['wav_sha256']):
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'invalid wav_sha256', 'stem': c['stem']}, run_level=True)
        for opt in ('receipt_sha256', 'timing_csv_sha256'):
            if c[opt] is not None and not _is_hex64(c[opt]):
                raise Refusal(['R1', 'manifest_malformed'], {'what': 'invalid ' + opt, 'stem': c['stem']},
                              run_level=True)
        t_ms = clk.stamp_to_ns(cid.stamp) // 1000000
        if not (b0_ms <= t_ms < b1_ms):
            raise Refusal(['R1', 'manifest_malformed'], {'what': 'cell stamp outside [B0, B1)', 'stem': c['stem']},
                          run_level=True)
        seen_stems.append(c['stem'])
    if seen_stems != sorted(set(seen_stems)):
        raise Refusal(['R1', 'manifest_malformed'], {'what': 'cells must be strictly sorted by unique stem'},
                      run_level=True)
    cell_freqs = sorted({c['khz'] for c in cells})
    if cell_freqs != freqs:
        raise Refusal(['R1', 'manifest_malformed'],
                      {'what': 'frequencies_khz must equal sorted frequencies of cells',
                       'frequencies_khz': freqs, 'cell_frequencies': cell_freqs},
                      run_level=True)
    return doc


def check_start_end_file(manifest, block_dir):
    """Verify BLOCKDIR/start_end.txt against manifest['start_end_sha256'], start_utc and end_utc (1.6, R1)."""
    block_dir = Path(block_dir)
    se_path = block_dir / 'start_end.txt'
    want_sha = manifest['start_end_sha256']
    if want_sha is None:
        if se_path.is_file():
            raise Refusal(['R1', 'start_end_unhashed'],
                          {'what': 'start_end.txt exists but start_end_sha256 is null', 'path': str(se_path)},
                          run_level=True)
        return
    if not se_path.is_file():
        raise Refusal(['R1', 'start_end_missing'], {'path': str(se_path)}, run_level=True)
    got_sha = contract.sha256_file(se_path)
    if got_sha != want_sha:
        raise Refusal(['R1', 'start_end_sha256_mismatch'],
                      {'path': str(se_path), 'expected': want_sha, 'got': got_sha}, run_level=True)
    fields = {}
    for line in se_path.read_text(encoding='ascii', errors='replace').splitlines():
        if '=' in line:
            k, v = line.split('=', 1)
            fields[k.strip()] = v.strip()
    if (fields.get('start_utc') != manifest['start_utc']
            or fields.get('end_utc') != manifest['end_utc']
            or fields.get('end_hhmm') != manifest['end_utc'][11:16]):
        raise Refusal(['R1', 'start_end_mismatch'], {'fields': fields, 'manifest_start': manifest['start_utc'],
                                                    'manifest_end': manifest['end_utc']}, run_level=True)


def check_blockdir(manifest, block_dir):
    """Verify BLOCKDIR contents match manifest (refusals R2 and R3)."""
    block_dir = Path(block_dir)
    if not block_dir.is_dir():
        raise Refusal(['R2', 'block_dir_missing'], {'path': str(block_dir)}, run_level=True)
    listed_freqs = set(int(f) for f in manifest['frequencies_khz'])
    cells_by_stem = {c['stem']: c for c in manifest['cells']}
    extra_freqs = []
    extra_wavs = []
    missing_wavs = []
    mismatches = []

    for wav in sorted(block_dir.glob('*.wav')):
        stem = wav.stem
        if stem not in cells_by_stem:
            try:
                cid = cl.parse_stem(stem)
                if cid.khz not in listed_freqs:
                    extra_freqs.append({'stem': stem, 'khz': cid.khz})
                else:
                    extra_wavs.append(stem)
            except cl.CellNameError:
                extra_wavs.append(stem)

    for stem, entry in sorted(cells_by_stem.items()):
        wav = block_dir / (stem + '.wav')
        if not wav.is_file():
            missing_wavs.append(stem)
            continue
        size = wav.stat().st_size
        if size != entry['wav_bytes']:
            mismatches.append({'stem': stem, 'kind': 'wav_bytes', 'expected': entry['wav_bytes'], 'got': size})
        else:
            wsha = contract.sha256_file(wav)
            if wsha != entry['wav_sha256']:
                mismatches.append({'stem': stem, 'kind': 'wav_sha256', 'expected': entry['wav_sha256'], 'got': wsha})

        rec_path = block_dir / (stem + '.wav.json')
        want_rec = entry['receipt_sha256']
        if want_rec is None:
            if rec_path.is_file():
                mismatches.append({'stem': stem, 'kind': 'unexpected_receipt'})
        elif not rec_path.is_file():
            mismatches.append({'stem': stem, 'kind': 'receipt_missing'})
        else:
            rsha = contract.sha256_file(rec_path)
            if rsha != want_rec:
                mismatches.append({'stem': stem, 'kind': 'receipt_sha256', 'expected': want_rec, 'got': rsha})

        csv_path = block_dir / (stem + '.wav.timing.csv')
        want_csv = entry['timing_csv_sha256']
        if want_csv is None:
            if csv_path.is_file():
                mismatches.append({'stem': stem, 'kind': 'unexpected_timing_csv'})
        elif not csv_path.is_file():
            mismatches.append({'stem': stem, 'kind': 'timing_csv_missing'})
        else:
            csha = contract.sha256_file(csv_path)
            if csha != want_csv:
                mismatches.append({'stem': stem, 'kind': 'timing_csv_sha256', 'expected': want_csv, 'got': csha})

    reasons = []
    if extra_freqs:
        reasons.append('R3')
    if extra_wavs or missing_wavs or mismatches:
        reasons.append('R2')
    if extra_freqs and not (extra_wavs or missing_wavs or mismatches):
        reasons.append('extra_frequency')
    elif extra_wavs and not (missing_wavs or mismatches or extra_freqs):
        reasons.append('extra_wav')
    elif missing_wavs and not (extra_wavs or mismatches or extra_freqs):
        reasons.append('cell_wav_missing')
    elif mismatches and not (extra_wavs or missing_wavs or extra_freqs):
        reasons.append('cell_hash_mismatch')
    if reasons:
        raise Refusal(reasons, {
            'extra_frequencies': extra_freqs, 'extra_wavs': extra_wavs,
            'missing_wavs': missing_wavs, 'mismatches': mismatches,
        }, run_level=True)


def load_committed_manifest(repo_root, manifest_path, block_dir, *, git=None, require_git=True):
    """Load, validate and git-verify a committed block manifest (R1, R2, R3). Returns dict with manifest,
    manifest_commit, head_commit, manifest_sha256."""
    repo_root = Path(repo_root)
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise Refusal(['R1', 'manifest_missing'], {'path': str(manifest_path)}, run_level=True)
    raw = manifest_path.read_bytes()
    manifest_sha = contract.sha256_bytes(raw)
    git = git or GitRepo(repo_root)
    head_commit = git.head()
    manifest_commit = None
    if require_git:
        rel = _rel_posix(repo_root, manifest_path)
        if rel is None or not git.in_head(rel):
            raise Refusal(['R1', 'manifest_uncommitted'], {'path': str(manifest_path), 'rel': rel}, run_level=True)
        if not git.same_as_head(rel):
            raise Refusal(['R1', 'manifest_modified'], {'path': str(manifest_path), 'rel': rel}, run_level=True)
        manifest_commit = git.commit_of(rel)
    try:
        doc = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['R1', 'manifest_malformed'], {'what': str(exc)}, run_level=True)
    validate_manifest_dict(doc)
    check_start_end_file(doc, block_dir)
    check_blockdir(doc, block_dir)
    return {
        'manifest': doc,
        'manifest_commit': manifest_commit,
        'head_commit': head_commit,
        'manifest_sha256': manifest_sha,
    }
