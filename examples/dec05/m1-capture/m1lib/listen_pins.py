"""Pins, interpreter verification, spec table parity, runtime import closure and path hygiene for the LISTEN generator
(LISTEN-SESSION-SPEC.md sections 3, 4.2, 7.3 B11/B14, 7.4, 13.2 UT15/UT19/UT22).

Recomputes all hashes from pins.json and the EVS C tree on disk, verifies both Python environments (driver/decoder
3.11 and solver chain 3.13) without ever allowing a PROXY fallback (UT15), provides a sitecustomize runtime import
closure hook shared across the generator and solver subprocesses (B14, UT22), checks spec constant/pin table parity
with LISTEN-SESSION-SPEC.md and ROLE1-TRUTH-SPEC.md (UT19), and guards against tracked audio/zip artifacts (B11).

Importing this module has no side effects and reads no files until a function is called.
"""
import atexit
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from . import contract
from . import listen_constants as K
from . import listen_select as LS
from .contract import Refusal

PINS_JSON_REL = K.M1_REL + '/results/spec-evidence/listen/pins.json'
ROLE1_SPEC_REL = K.M1_REL + '/ROLE1-TRUTH-SPEC.md'
ANALYSIS_SPEC_REL = K.M1_REL + '/ANALYSIS-SPEC.md'
WRAPPER_REL = K.M1_REL + '/receiver_m8.py'
PILOT_ANSWERS_REL = K.M1_REL + '/results/listen-pilot/answers-pilot.csv'
DEFAULT_LISTEN_MANIFEST_REL = K.M1_REL + '/results/listen/listen-manifest.json'
EVS_DEC_REL = 'work/evs_gcc_independent/EVS_dec'
V3_MODEL_REL = 'work/dec03-rerank/model-v3-signed-nostatic.pkl'

DRIVER_PY_REL = 'work/venv311/bin/python'
SOLVER_PY_REL = 'work/venv313/bin/python'

MIN_FREE_WORK_GB = 15

# Section 9.3 and 11.2 compiled tables (printed at every start alongside K.SECTIONS, checked by UT19)
SECTION_9_3 = (
    ('SEED', K.SEED),
    ('SALT_PREFIX', 'M1-LISTEN-V1'),
    ('DITHER_TAG', 31),
    ('FLOOR_S_TAG', K.FLOOR_S_TAG),
    ('FLOOR_R_TAG', 42),
    ('PILOT_FLOOR_R_TAG', 43),
    ('PILOT_FLOOR_SDEV_TAG', 44),
    ('ATTEMPT2_FLOOR_R_TAG', 45),
    ('Q_S', K.Q_S),
    ('Q_R', 0.90),
)

SECTION_11_2 = (
    ('G1_MAX_MISS', 1),
    ('G1_MIN_PER_KIND', 3),
    ('G2_REF_MIN', 4),
    ('G2_SDEV_MAX', 1),
    ('G3_MAX', 1),
    ('VOID_MAX', 3),
    ('TOL', 1),
)

ALL_SECTIONS = {
    '2.2 item 3 (report.json constants)': K.SECTIONS['2.2 item 3 (report.json constants)'],
    '6': K.SECTIONS['6'],
    '9.3': SECTION_9_3,
    '11.2': SECTION_11_2,
}

# Repo files owned by the stage-2 LISTEN generator itself (allowed in addition to pins.json under B14)
GENERATOR_OWN_FILES = frozenset({
    K.M1_REL + '/listen_session.py',
    K.M1_REL + '/m1lib/__init__.py',
    K.M1_REL + '/m1lib/constants.py',
    K.M1_REL + '/m1lib/contract.py',
    K.M1_REL + '/m1lib/clock.py',
    K.M1_REL + '/m1lib/detnpz.py',
    K.M1_REL + '/m1lib/groups.py',
    K.M1_REL + '/m1lib/interface.py',
    K.M1_REL + '/m1lib/keys.py',
    K.M1_REL + '/m1lib/units.py',
    K.M1_REL + '/m1lib/listen_constants.py',
    K.M1_REL + '/m1lib/listen_groups.py',
    K.M1_REL + '/m1lib/listen_span.py',
    K.M1_REL + '/m1lib/listen_inputs.py',
    K.M1_REL + '/m1lib/listen_select.py',
    K.M1_REL + '/m1lib/listen_dev.py',
    K.M1_REL + '/m1lib/listen_pins.py',
    K.M1_REL + '/m1lib/listen_audio.py',
    K.M1_REL + '/m1lib/listen_panel.py',
    K.M1_REL + '/m1lib/listen_render.py',
    K.M1_REL + '/m1lib/listen_kit.py',
    K.M1_REL + '/m1lib/listen_score.py',
})

# Explicit directories checked for tracked/clean state (never the repo root or contrib/ or work/m1-blocks/)
TRACKED_AUDIO_DIRS = ('examples/dec05', 'scripts', 'docs', 'core', 'models')
TRACKED_WRITE_GUARD_DIRS = ('examples', 'scripts', 'docs', 'core', 'models')
AUDIO_SUFFIXES = ('.wav', '.flac', '.zip')

_PIN_ROW_RE = re.compile(r'^\|\s*([^|\n]+?)\s*\|\s*([0-9a-f]{64})\s*\|', re.M)


@dataclass
class PinReport:
    pins: dict                  # {relpath: sha256}
    evs_c_tree_sha256: str
    evs_c_tree_count: int
    interpreters: dict          # {'driver_and_decoder_side': ..., 'solver_chain': ...}
    wrapper_sha256: str
    wrapper_pinned: bool
    pins_digest: str
    pins_doc: dict


def all_constants_lines():
    """Printed constants table for sections 2.2 item 3, 6, 9.3 and 11.2."""
    return K.constants_lines(ALL_SECTIONS)


def extra_constants_lines():
    """Additional constants lines beyond Step 8a (sections 9.3 and 11.2)."""
    return K.constants_lines({'9.3': SECTION_9_3, '11.2': SECTION_11_2})


def parse_spec_pin_table(text):
    """Parse markdown pin rows '| file | 64-hex | ... |' into {relpath: sha256}."""
    out = {}
    for m in _PIN_ROW_RE.finditer(text):
        path = m.group(1).split(' (')[0].strip()
        if path.startswith(('scripts/', 'examples/', 'work/', 'models/')):
            out[path] = m.group(2)
    return out


def _num(s):
    s = s.strip()
    return float(s) if '.' in s else int(s)


def parse_listen_spec_constants(spec_path):
    """Parse compiled-in constants from LISTEN-SESSION-SPEC.md sections 6, 9.3 and 11.2/11.3 (UT19)."""
    text = Path(spec_path).read_text(encoding='utf-8')
    out = {}
    # Section 6 table: '| constant | value | constant | value |'
    m6 = re.search(r'^## 6\. Excerpt selection.*?\n(.*?)\n\ndBFS in this spec', text, re.S | re.M)
    if not m6:
        raise ValueError('section 6 table not found in %s' % spec_path)
    sec6 = {}
    for line in m6.group(1).splitlines():
        if not line.startswith('|') or line.startswith(('| constant', '|---')):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        for idx in (0, 2):
            if idx + 1 >= len(cells) or not cells[idx]:
                continue
            name_cell = cells[idx]
            val_cell = cells[idx + 1]
            if name_cell == 'MIN_PER, MAX_PER':
                parts = [p.strip() for p in val_cell.split(',')]
                sec6['MIN_PER'], sec6['MAX_PER'] = int(parts[0].split()[0]), int(parts[1].split()[0])
            else:
                first_tok = val_cell.split()[0]
                sec6[name_cell] = _num(first_tok)
    out['6'] = sec6

    # Section 9.3 + 4.2 + 5.3 for Q_S / Q_R and seed tags
    sec93 = {}
    m_seed = re.search(r'^- SEED = (\d+)\b', text, re.M)
    if m_seed:
        sec93['SEED'] = int(m_seed.group(1))
    m_salt = re.search(r'"(M1-LISTEN-V1)\|" \+ spec_sha256', text)
    if m_salt:
        sec93['SALT_PREFIX'] = m_salt.group(1)
    m_d = re.search(r'\[SEED,\s*(\d+),\s*k,\s*r\]', text)
    if m_d:
        sec93['DITHER_TAG'] = int(m_d.group(1))
    m_fs = re.search(r'\[SEED,\s*(\d+),\s*flo_index\]', text)
    if m_fs:
        sec93['FLOOR_S_TAG'] = int(m_fs.group(1))
    m_fr = re.search(r'\[SEED,\s*(\d+),\s*panel_index\]', text)
    if m_fr:
        sec93['FLOOR_R_TAG'] = int(m_fr.group(1))
    m_pt = re.search(r'pilot floors: tags (\d+) and (\d+)', text)
    if m_pt:
        sec93['PILOT_FLOOR_R_TAG'] = int(m_pt.group(1))
        sec93['PILOT_FLOOR_SDEV_TAG'] = int(m_pt.group(2))
    m_a2 = re.search(r'attempt 2[^\n]*?default_rng\(\[20261205,\s*(\d+),\s*panel_index\]\)', text, re.I)
    if m_a2:
        sec93['ATTEMPT2_FLOOR_R_TAG'] = int(m_a2.group(1))
    m_qs = re.search(r'with Q_S = ([0-9.]+)', text)
    if m_qs:
        sec93['Q_S'] = float(m_qs.group(1))
    m_qr = re.search(r'with Q_R = ([0-9.]+)', text)
    if m_qr:
        sec93['Q_R'] = float(m_qr.group(1))
    out['9.3'] = sec93

    # Section 11.2 gate table & 11.3 TOL
    sec112 = {}
    m_g1 = re.search(r'c1 >= n1 - (\d+) AND .*?min\((\d+),', text)
    if m_g1:
        sec112['G1_MAX_MISS'] = int(m_g1.group(1))
        sec112['G1_MIN_PER_KIND'] = int(m_g1.group(2))
    m_g2 = re.search(r'count of `a` \(REF\) >= (\d+) AND count of `b` \(S_dev\) <= (\d+)', text)
    if m_g2:
        sec112['G2_REF_MIN'] = int(m_g2.group(1))
        sec112['G2_SDEV_MAX'] = int(m_g2.group(2))
    m_g3 = re.search(r'pref <= G3_MAX = (\d+)', text)
    if m_g3:
        sec112['G3_MAX'] = int(m_g3.group(1))
    m_v = re.search(r'at most (\d+) voids', text)
    if m_v:
        sec112['VOID_MAX'] = int(m_v.group(1))
    m_tol = re.search(r'n_alt - n_ship >= TOL, TOL = (\d+)', text)
    if m_tol:
        sec112['TOL'] = int(m_tol.group(1))
    out['11.2'] = sec112
    return out


# ----------------------------------------------------------------------------------------------------------------
# pin verification and interpreters (3.1-3.5, 4.2, UT15)
# ----------------------------------------------------------------------------------------------------------------
def _refuse_shipped(reason, detail):
    reasons = [reason] if reason == 'shipped_policy_not_buildable' else [reason, 'shipped_policy_not_buildable']
    raise Refusal(reasons, detail, run_level=True)


def load_pins_doc(repo_root, pins_path=None):
    """Load and structurally validate results/spec-evidence/listen/pins.json."""
    repo_root = Path(repo_root)
    pfile = Path(pins_path) if pins_path is not None else repo_root / PINS_JSON_REL
    if not pfile.is_file():
        _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: pins.json missing', 'path': str(pfile)})
    try:
        doc = json.loads(pfile.read_text(encoding='ascii'))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: pins.json unreadable: %s' % exc,
                                         'path': str(pfile)})
    if not isinstance(doc, dict) or not isinstance(doc.get('pins'), list):
        _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: pins.json malformed', 'path': str(pfile)})
    for key in ('evs_c_tree', 'interpreters'):
        if not isinstance(doc.get(key), dict):
            _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: pins.json lacks %s' % key})
    seen = set()
    for row in doc['pins']:
        if not isinstance(row, dict) or not isinstance(row.get('file'), str) or not isinstance(row.get('sha256'), str):
            _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: malformed pin row'})
        if row['file'] in seen:
            _refuse_shipped('pin_mismatch', {'what': 'shipped policy not buildable: duplicate pin row', 'file': row['file']})
        seen.add(row['file'])
    return doc


def verify_file_pins(repo_root, pins_doc, *, require_wrapper_pin=True):
    """Verify every pinned file's sha256 on disk and handle receiver_m8.py (UT15, 3.5, 4.2)."""
    repo_root = Path(repo_root)
    verified = {}
    mismatched = []
    missing = []
    for row in pins_doc['pins']:
        rel = row['file']
        want = row['sha256']
        fp = repo_root / rel
        if not fp.is_file():
            missing.append(rel)
            continue
        got = contract.sha256_file(fp)
        if got != want:
            mismatched.append({'file': rel, 'expected': want, 'got': got})
        else:
            verified[rel] = got
    if missing or mismatched:
        _refuse_shipped('pin_mismatch', {
            'what': 'shipped policy not buildable: pinned file missing or modified',
            'missing': missing, 'mismatched': mismatched,
        })
    wrapper_path = repo_root / WRAPPER_REL
    if not wrapper_path.is_file():
        _refuse_shipped('pin_mismatch', {
            'what': 'shipped policy not buildable: receiver_m8.py missing',
            'file': WRAPPER_REL,
        })
    wrapper_sha = contract.sha256_file(wrapper_path)
    wrapper_pinned = WRAPPER_REL in verified
    if not wrapper_pinned and require_wrapper_pin:
        _refuse_shipped('pin_mismatch', {
            'what': 'shipped policy not buildable: receiver_m8.py is not yet pinned in pins.json',
            'file': WRAPPER_REL,
        })
    return verified, wrapper_sha, wrapper_pinned


def verify_evs_c_tree(repo_root, pins_doc):
    """Verify work/ref/evs/src/c-code (*.c, *.h) count and listing sha256 (3.2)."""
    repo_root = Path(repo_root)
    tree_spec = pins_doc['evs_c_tree']
    root_rel = tree_spec.get('root', 'work/ref/evs/src/c-code')
    base = repo_root / root_rel
    if not base.is_dir():
        _refuse_shipped('pin_mismatch', {
            'what': 'shipped policy not buildable: EVS C source tree missing',
            'root': str(base),
        })
    lst = sorted(
        (str(p.relative_to(base).as_posix()) for p in base.rglob('*') if p.is_file() and p.suffix in ('.c', '.h')),
        key=lambda s: s.encode('utf-8'),
    )
    lines = ''.join('%s  ./%s\n' % (contract.sha256_file(base / f), f) for f in lst)
    got_sha = hashlib.sha256(lines.encode('utf-8')).hexdigest()
    want_count = int(tree_spec.get('file_count', -1))
    want_sha = str(tree_spec.get('tree_sha256', ''))
    if len(lst) != want_count or got_sha != want_sha:
        _refuse_shipped('pin_mismatch', {
            'what': 'shipped policy not buildable: EVS C source tree mismatch',
            'expected_count': want_count, 'got_count': len(lst),
            'expected_sha256': want_sha, 'got_sha256': got_sha,
        })
    return got_sha, len(lst)


def resolve_driver_python(repo_root, override=None):
    """Resolve the 3.11 driver/decoder interpreter."""
    if override is not None:
        return Path(override)
    cand = Path(repo_root) / DRIVER_PY_REL
    if cand.is_file():
        return cand
    return Path(sys.executable)


def resolve_solver_python(repo_root, override=None):
    """Resolve the 3.13 solver chain interpreter."""
    if override is not None:
        return Path(override)
    repo_root = Path(repo_root)
    cand = repo_root / SOLVER_PY_REL
    if cand.is_file():
        return cand
    usr_local = Path('/usr/local/bin/python3')
    if usr_local.is_file():
        return usr_local
    found = shutil.which('python3')
    return Path(found) if found else Path('python3')


_PROBE_CODE = (
    'import importlib.metadata as md, json, platform, sys;'
    'pkgs = json.loads(sys.argv[1]);'
    'out = {"python": platform.python_version()};'
    '\nfor k, dist in pkgs.items():\n'
    '    try: out[k] = md.version(dist)\n'
    '    except Exception: out[k] = None\n'
    'print(json.dumps(out))'
)

_DIST_NAMES = {
    'numpy': 'numpy',
    'scipy': 'scipy',
    'scikit_learn': 'scikit-learn',
    'pystoi': 'pystoi',
    'threadpoolctl': 'threadpoolctl',
}


def probe_interpreter(exe, packages):
    """Inspect python + package versions of `exe` in a clean minimal subprocess."""
    exe = Path(exe)
    if not exe.is_file() and shutil.which(str(exe)) is None:
        raise FileNotFoundError(str(exe))
    dists = {k: _DIST_NAMES[k] for k in packages}
    proc = subprocess.run(
        [str(exe), '-c', _PROBE_CODE, json.dumps(dists)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
        env=deterministic_env(),
    )
    if proc.returncode != 0:
        raise RuntimeError('interpreter probe failed (%s): %s' % (exe, proc.stderr.strip()))
    return json.loads(proc.stdout.strip())


def verify_interpreters(repo_root, pins_doc, *, driver_python=None, solver_python=None, probe_fn=None):
    """Verify driver (3.11) and solver chain (3.13) interpreter and package versions (3.3, UT15)."""
    interps = pins_doc['interpreters']
    probe = probe_fn or probe_interpreter
    checks = (
        ('driver_and_decoder_side', resolve_driver_python(repo_root, driver_python)),
        ('solver_chain', resolve_solver_python(repo_root, solver_python)),
    )
    observed = {}
    for role, exe in checks:
        want = interps.get(role)
        if not isinstance(want, dict):
            _refuse_shipped('interpreter_mismatch', {'what': 'shipped policy not buildable: missing role %s in pins.json' % role})
        pkg_keys = [k for k in want if k in _DIST_NAMES]
        try:
            got = probe(exe, pkg_keys)
        except Exception as exc:
            _refuse_shipped('interpreter_mismatch', {
                'what': 'shipped policy not buildable: interpreter unavailable for %s' % role,
                'executable': str(exe), 'error': str(exc),
            })
        diffs = {}
        for k in ['python'] + pkg_keys:
            if str(got.get(k)) != str(want.get(k)):
                diffs[k] = {'expected': want.get(k), 'got': got.get(k)}
        if diffs:
            _refuse_shipped('interpreter_mismatch', {
                'what': 'shipped policy not buildable: %s version mismatch' % role,
                'executable': str(exe), 'diffs': diffs,
            })
        observed[role] = dict(got, executable=str(exe))
    return observed


def compute_pins_digest(verified_pins, evs_c_tree_sha256, interpreters):
    """Deterministic digest over verified pins, EVS C tree hash, and interpreter versions."""
    payload = {
        'pins': dict(sorted(verified_pins.items())),
        'evs_c_tree_sha256': evs_c_tree_sha256,
        'interpreters': {
            role: {k: v for k, v in sorted(info.items()) if k != 'executable'}
            for role, info in sorted(interpreters.items())
        },
    }
    return contract.sha256_bytes(contract.dumps_json(payload).encode('ascii'))


def verify_all_pins(repo_root, *, pins_path=None, require_wrapper_pin=True,
                    driver_python=None, solver_python=None, probe_fn=None):
    """Run all section 3 / 4.2 / UT15 pin, C-tree, wrapper and interpreter checks."""
    repo_root = Path(repo_root)
    doc = load_pins_doc(repo_root, pins_path=pins_path)
    verified, wrapper_sha, wrapper_pinned = verify_file_pins(repo_root, doc, require_wrapper_pin=require_wrapper_pin)
    tree_sha, tree_count = verify_evs_c_tree(repo_root, doc)
    interps = verify_interpreters(repo_root, doc, driver_python=driver_python, solver_python=solver_python,
                                  probe_fn=probe_fn)
    digest_pins = dict(verified)
    digest_pins.setdefault(WRAPPER_REL, wrapper_sha)
    digest = compute_pins_digest(digest_pins, tree_sha, interps)
    return PinReport(
        pins=verified,
        evs_c_tree_sha256=tree_sha,
        evs_c_tree_count=tree_count,
        interpreters=interps,
        wrapper_sha256=wrapper_sha,
        wrapper_pinned=wrapper_pinned,
        pins_digest=digest,
        pins_doc=doc,
    )


def pins_lines(report):
    """Format verified pins for console printing (UT19)."""
    lines = ['pins_digest: %s' % report.pins_digest]
    for rel, sha in sorted(report.pins.items()):
        lines.append('pin %s %s' % (rel, sha))
    if not report.wrapper_pinned:
        lines.append('wrapper %s %s (unpinned dry/dev mode)' % (WRAPPER_REL, report.wrapper_sha256))
    lines.append('evs_c_tree %d files sha256 %s' % (report.evs_c_tree_count, report.evs_c_tree_sha256))
    return lines


# ----------------------------------------------------------------------------------------------------------------
# runtime import closure hook and check (3.5, B14, UT22)
# ----------------------------------------------------------------------------------------------------------------
def _normalize_repo_rel(path_str, repo_real):
    if not path_str:
        return None
    try:
        ap = os.path.realpath(path_str)
    except OSError:
        return None
    if not ap.startswith(repo_real + os.sep):
        return None
    rel = os.path.relpath(ap, repo_real).replace(os.sep, '/')
    if rel.startswith('work/venv') or '/__pycache__/' in ('/' + rel):
        return None
    return rel


def loaded_repo_modules(repo_root, modules=None, argv0=None):
    """Sorted repo-relative module paths currently loaded in `sys.modules` (excluding venv paths)."""
    repo_real = os.path.realpath(str(repo_root))
    mods = sys.modules if modules is None else modules
    out = set()
    for mod in list(mods.values()):
        f = getattr(mod, '__file__', None)
        rel = _normalize_repo_rel(f, repo_real)
        if rel is not None:
            out.add(rel)
    if argv0 and os.path.isfile(argv0):
        rel0 = _normalize_repo_rel(argv0, repo_real)
        if rel0 is not None:
            out.add(rel0)
    return sorted(out)


_SITECUSTOMIZE_CODE = """import atexit, json, os, sys

def _dump():
    try:
        out = os.environ.get('CLOSURE_OUT')
        root = os.environ.get('CLOSURE_REPO_ROOT')
        if not out or not root:
            return
        os.makedirs(out, exist_ok=True)
        root_real = os.path.realpath(root)
        self_real = os.path.realpath(__file__)
        mods = []
        for _n, m in list(sys.modules.items()):
            if _n == 'sitecustomize':
                continue
            f = getattr(m, '__file__', None)
            if not f:
                continue
            ap = os.path.realpath(f)
            if ap == self_real:
                continue
            if ap.startswith(root_real + os.sep):
                rel = os.path.relpath(ap, root_real).replace(os.sep, '/')
                if not rel.startswith('work/venv') and '/__pycache__/' not in ('/' + rel):
                    mods.append(rel)
        if sys.argv and sys.argv[0] and os.path.isfile(sys.argv[0]):
            ap0 = os.path.realpath(sys.argv[0])
            if ap0.startswith(root_real + os.sep):
                rel0 = os.path.relpath(ap0, root_real).replace(os.sep, '/')
                if not rel0.startswith('work/venv') and '/__pycache__/' not in ('/' + rel0):
                    mods.append(rel0)
        tag = os.path.basename(sys.argv[0] or 'python').replace(os.sep, '_')
        path = os.path.join(out, '%s_%d.json' % (tag, os.getpid()))
        with open(path, 'w', encoding='ascii') as fh:
            json.dump({'python': sys.version.split()[0], 'executable': sys.executable, 'argv': sys.argv, 'modules': sorted(set(mods))}, fh)
    except Exception as _exc:
        sys.stderr.write('CLOSURE_HOOK_ERROR: %r\\n' % (_exc,))

atexit.register(_dump)
"""


def write_closure_hook(hook_dir):
    """Write a sitecustomize.py runtime import closure dumper (3.5, B14, UT22)."""
    hook_dir = Path(hook_dir)
    hook_dir.mkdir(parents=True, exist_ok=True)
    p = hook_dir / 'sitecustomize.py'
    p.write_text(_SITECUSTOMIZE_CODE, encoding='ascii')
    return p


def deterministic_env(base=None, *, hook_dir=None, closure_out=None, repo_root=None):
    """Environment for subprocesses: single BLAS thread, PYTHONHASHSEED=0, optional closure hook."""
    env = dict(os.environ if base is None else base)
    env['PYTHONHASHSEED'] = '0'
    env['OMP_NUM_THREADS'] = '1'
    env['OPENBLAS_NUM_THREADS'] = '1'
    env['MKL_NUM_THREADS'] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if hook_dir is not None:
        hd = str(Path(hook_dir).resolve())
        prev = env.get('PYTHONPATH', '')
        env['PYTHONPATH'] = hd + (os.pathsep + prev if prev else '')
    if closure_out is not None:
        env['CLOSURE_OUT'] = str(Path(closure_out).resolve())
    if repo_root is not None:
        env['CLOSURE_REPO_ROOT'] = str(Path(repo_root).resolve())
    return env


def read_closure_reports(closure_out):
    """Read all JSON reports emitted by the sitecustomize hook in `closure_out`."""
    closure_out = Path(closure_out)
    if not closure_out.is_dir():
        return []
    reports = []
    for p in sorted(closure_out.glob('*.json')):
        reports.append(json.loads(p.read_text(encoding='ascii')))
    return reports


def allowed_closure_set(pins_doc, *, allow_unpinned_wrapper=False, extra_allowed=()):
    """Allowed repo module paths under B14: pinned .py files + GENERATOR_OWN_FILES (+ wrapper if allowed)."""
    allowed = {row['file'] for row in pins_doc['pins'] if row['file'].endswith('.py')}
    allowed |= GENERATOR_OWN_FILES
    if allow_unpinned_wrapper:
        allowed.add(WRAPPER_REL)
    allowed.update(extra_allowed)
    return allowed


def check_import_closure(observed_modules, pins_doc, repo_root, *, where='process',
                         allow_unpinned_wrapper=False, verify_hashes=True, extra_allowed=()):
    """Verify every loaded repo module lies in the pin list (or generator own files) and hashes match (B14, UT22)."""
    repo_root = Path(repo_root)
    allowed = allowed_closure_set(pins_doc, allow_unpinned_wrapper=allow_unpinned_wrapper, extra_allowed=extra_allowed)
    observed = sorted(set(observed_modules))
    extra = [m for m in observed if m not in allowed]
    if extra:
        raise Refusal(['pin_set_not_closed'], {
            'what': 'pin set not closed: unpinned repo module loaded',
            'where': where,
            'extra': extra,
        }, run_level=True)
    if verify_hashes:
        pinned_map = {row['file']: row['sha256'] for row in pins_doc['pins']}
        bad = []
        for m in observed:
            if m in pinned_map:
                fp = repo_root / m
                got = contract.sha256_file(fp) if fp.is_file() else None
                if got != pinned_map[m]:
                    bad.append({'file': m, 'expected': pinned_map[m], 'got': got})
        if bad:
            raise Refusal(['pin_mismatch'], {
                'what': 'loaded pinned module changed on disk',
                'where': where,
                'mismatched': bad,
            }, run_level=True)
    return observed


def verify_closure_dir(closure_out, pins_doc, repo_root, *, allow_unpinned_wrapper=False, extra_allowed=(),
                       min_reports=1):
    """Validate all subprocess closure dumps in `closure_out` under B14/UT22."""
    reports = read_closure_reports(closure_out)
    if len(reports) < int(min_reports):
        raise Refusal(['pin_set_not_closed'], {
            'what': 'missing runtime closure report(s)',
            'expected_min': int(min_reports),
            'got': len(reports),
            'dir': str(closure_out),
        }, run_level=True)
    for rep in reports:
        where = os.path.basename((rep.get('argv') or ['subprocess'])[0])
        check_import_closure(
            rep.get('modules', []), pins_doc, repo_root, where=where,
            allow_unpinned_wrapper=allow_unpinned_wrapper, extra_allowed=extra_allowed,
        )
    return reports


# ----------------------------------------------------------------------------------------------------------------
# hygiene and disk checks (3.6, 7.4, B11)
# ----------------------------------------------------------------------------------------------------------------
def check_no_tracked_audio(repo_root, dirs=TRACKED_AUDIO_DIRS):
    """B11 / 3.6: ensure no .wav, .flac or .zip file exists under tracked active directories."""
    repo_root = Path(repo_root)
    found = []
    for rel in dirs:
        base = repo_root / rel
        if not base.exists():
            continue
        for p in sorted(base.rglob('*')):
            if p.is_file() and p.suffix.lower() in AUDIO_SUFFIXES:
                found.append(p.relative_to(repo_root).as_posix())
    if found:
        raise LS.BuildCheckFailed('B11', {'what': 'audio/zip file found under tracked directory', 'files': found[:20]})
    return True


def refuse_if_tracked_path(path, repo_root, dirs=TRACKED_WRITE_GUARD_DIRS):
    """B11 / 3.6: refuse writing wav/flac/zip inside tracked directories of the repository."""
    target = Path(path).resolve()
    root = Path(repo_root).resolve()
    try:
        rel = target.relative_to(root).as_posix()
    except ValueError:
        return
    if target.suffix.lower() in AUDIO_SUFFIXES:
        top = rel.split('/', 1)[0]
        if top in dirs or rel in dirs:
            raise LS.BuildCheckFailed('B11', {'what': 'refusing to write audio/zip under tracked directory', 'path': rel})


def _nearest_existing_ancestor(path):
    cur = Path(path).resolve()
    while not cur.exists():
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    return cur


def check_free_space(work_dir, min_gb=MIN_FREE_WORK_GB, free_bytes_fn=None):
    """7.4 / X7: refuse to start with less than MIN_FREE_WORK_GB (15 GB) free on the work volume."""
    anc = _nearest_existing_ancestor(work_dir)
    free_fn = free_bytes_fn or (lambda p: shutil.disk_usage(p).free)
    free_bytes = int(free_fn(anc))
    need_bytes = int(min_gb) * (1024 ** 3)
    if free_bytes < need_bytes:
        raise Refusal(['insufficient_disk_space'], {
            'path': str(anc),
            'free_bytes': free_bytes,
            'min_bytes': need_bytes,
            'free_gb': free_bytes / float(1024 ** 3),
            'min_gb': int(min_gb),
        }, run_level=True)
    return free_bytes


# ----------------------------------------------------------------------------------------------------------------
# B16 amendment and ancestry order (6.9 step 1, 7.3 B16 parts a, b, d, 13.3, 17)
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class B16Status:
    has_amendment: bool
    amendment_commit: object
    committer_epoch: object
    listen_manifest_commit: object
    pilot_answers_commit: object
    message: str


def _git_ro(repo_root, *args):
    try:
        return subprocess.run(
            ['git', '-C', str(repo_root), '-c', 'core.quotepath=off'] + list(args),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
    except OSError as e:
        raise LS.BuildCheckFailed('B16', {'what': 'git unavailable during B16 check', 'error': str(e)})


def check_b16_start(repo_root, git=None, *, listen_manifest_path=None):
    """B16 parts (a) and (d) at start of phase select/render: inspect section 17 of LISTEN-SESSION-SPEC.md at HEAD."""
    repo_root = Path(repo_root)
    if git is not None:
        raw = git.blob(K.SPEC_REL)
    else:
        r = _git_ro(repo_root, 'show', 'HEAD:%s' % K.SPEC_REL)
        if r.returncode != 0:
            raise LS.BuildCheckFailed('B16', {'what': 'cannot read spec at HEAD', 'path': K.SPEC_REL})
        raw = r.stdout
    text = raw.decode('utf-8', 'replace')
    sec_m = re.search(r'^## 17\. Amendments\b(.*?)(?=^## |\Z)', text, re.S | re.M)
    if not sec_m:
        raise LS.BuildCheckFailed('B16', {'what': 'section 17 missing from LISTEN-SESSION-SPEC.md at HEAD'})
    matches = re.findall(r'^Amendment\s+(\d+)\s+of section 17,\s+dated\b', sec_m.group(1), re.M)
    if not matches:
        return B16Status(False, None, None, None, None, 'no amendment: the values of 13.3 stand')
    if len(matches) > 1 or matches[0] != '1':
        raise LS.BuildCheckFailed('B16', {
            'what': 'section 17 must hold at most one Amendment 1 paragraph',
            'amendments': matches,
        })

    r_amend = _git_ro(
        repo_root, 'log', '--first-parent', '--reverse', '--format=%H',
        '-G^Amendment 1 of section 17, dated', '--', K.SPEC_REL,
    )
    amend_lines = [ln.strip() for ln in r_amend.stdout.decode('ascii', 'replace').splitlines() if ln.strip()]
    if r_amend.returncode != 0 or not amend_lines:
        raise LS.BuildCheckFailed('B16', {'what': 'Amendment 1 commit not found in first-parent history'})
    amend_sha = amend_lines[0]

    r_anc = _git_ro(repo_root, 'merge-base', '--is-ancestor', amend_sha, 'HEAD')
    if r_anc.returncode != 0:
        raise LS.BuildCheckFailed('B16', {'what': 'Amendment 1 commit is not an ancestor of HEAD', 'amendment_commit': amend_sha})

    r_ct = _git_ro(repo_root, 'show', '-s', '--format=%ct', amend_sha)
    if r_ct.returncode != 0 or not r_ct.stdout.strip():
        raise LS.BuildCheckFailed('B16', {'what': 'cannot read Amendment 1 committer time', 'amendment_commit': amend_sha})
    committer_epoch = int(r_ct.stdout.decode('ascii').strip())

    # Part (d): pilot answers added and ancestor of amendment commit
    r_pilot = _git_ro(
        repo_root, 'log', '--first-parent', '--diff-filter=A', '--format=%H', '--', PILOT_ANSWERS_REL,
    )
    pilot_lines = [ln.strip() for ln in r_pilot.stdout.decode('ascii', 'replace').splitlines() if ln.strip()]
    if r_pilot.returncode != 0 or not pilot_lines:
        raise LS.BuildCheckFailed('B16', {'what': 'pilot answers commit missing in first-parent history', 'path': PILOT_ANSWERS_REL})
    pilot_sha = pilot_lines[-1]
    r_pa = _git_ro(repo_root, 'merge-base', '--is-ancestor', pilot_sha, amend_sha)
    r_pcat = _git_ro(repo_root, 'cat-file', '-e', '%s:%s' % (amend_sha, PILOT_ANSWERS_REL))
    if r_pa.returncode != 0 or r_pcat.returncode != 0:
        raise LS.BuildCheckFailed('B16', {
            'what': 'pilot answers commit is not an ancestor of Amendment 1 commit',
            'pilot_commit': pilot_sha, 'amendment_commit': amend_sha,
        })

    # Part (d): listen-manifest.json added AFTER the amendment commit
    lm_rel = DEFAULT_LISTEN_MANIFEST_REL
    if listen_manifest_path is not None:
        try:
            lm_rel = Path(listen_manifest_path).resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            lm_rel = DEFAULT_LISTEN_MANIFEST_REL
    r_lm = _git_ro(repo_root, 'log', '--first-parent', '--diff-filter=A', '--format=%H', '--', lm_rel)
    lm_lines = [ln.strip() for ln in r_lm.stdout.decode('ascii', 'replace').splitlines() if ln.strip()]
    if r_lm.returncode != 0 or not lm_lines:
        raise LS.BuildCheckFailed('B16', {'what': 'listen-manifest.json addition commit not found', 'path': lm_rel})
    lm_sha = lm_lines[-1]
    r_al = _git_ro(repo_root, 'merge-base', '--is-ancestor', amend_sha, lm_sha)
    if lm_sha == amend_sha or r_al.returncode != 0:
        raise LS.BuildCheckFailed('B16', {
            'what': 'listen-manifest.json addition commit does not follow Amendment 1 commit',
            'amendment_commit': amend_sha, 'listen_manifest_commit': lm_sha,
        })
    return B16Status(True, amend_sha, committer_epoch, lm_sha, pilot_sha, 'Amendment 1 verified: commit %s' % amend_sha)


def check_b16_render_log(b16_status, render_log):
    """B16 part (b): earliest timestamp in render_log must be strictly later than Amendment 1 committer time."""
    if not b16_status.has_amendment:
        return True
    if not render_log:
        raise LS.BuildCheckFailed('B16', {'what': 'empty render_log under active Amendment 1'})
    epochs = []
    for ts in render_log:
        epochs.append(datetime.fromisoformat(str(ts).replace('Z', '+00:00')).timestamp())
    earliest = min(epochs)
    if earliest <= float(b16_status.committer_epoch):
        raise LS.BuildCheckFailed('B16', {
            'what': 'earliest render_log timestamp is not later than Amendment 1 committer time',
            'earliest_render_epoch': earliest,
            'amendment_committer_epoch': b16_status.committer_epoch,
        })
    return True
