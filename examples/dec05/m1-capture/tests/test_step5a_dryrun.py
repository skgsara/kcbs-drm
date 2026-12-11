"""Step 5a tests: dryrun.py checkout-path portability unit tests and end-to-end --dry-run-dec4 CLI T12 verification."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step4c_support as T4C  # noqa: E402
import step5a_support as S  # noqa: E402

from m1lib import arrival as ar  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import dryrun  # noqa: E402
from m1lib import groups as grpmod  # noqa: E402
from m1lib import interface  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

VENV311_PY = S.REPO / 'work' / 'venv311' / 'bin' / 'python'
FIXTURES = S.M1 / 'results' / 'spec-evidence' / 'analysis'


# ----------------------------------------------------------------------------------------------------------------
# Unit tests for m1lib/dryrun.py checkout-path portability (_provenance_matches_canonical)
# ----------------------------------------------------------------------------------------------------------------
def _make_portability_repo(repo_root, stem, *, dump_prefix=None, extra_suffix=b'', wrong_index=False, corrupt_json=False):
    dump_prefix = str(repo_root.resolve()) if dump_prefix is None else dump_prefix
    canon_msc = '%s/work/reflabel/keyed/%s/rx/rf/msc.bin' % (dryrun.CANONICAL_REPO_ROOT, stem)
    canon_prov = json.dumps({'44406093,0,0': [[canon_msc, 10]], '44406093,0,1': [[canon_msc, 10]]}, sort_keys=True).encode('utf-8')
    want_sha = contract.sha256_bytes(canon_prov)

    local_msc = '%s/work/reflabel/keyed/%s/rx/rf/msc.bin' % (dump_prefix, stem)
    idx = 99 if wrong_index else 10
    if corrupt_json:
        local_prov = b'{not json'
    else:
        local_prov = (json.dumps({'44406093,0,0': [[local_msc, idx]], '44406093,0,1': [[local_msc, 10]]}, sort_keys=True).encode('utf-8')
                      + extra_suffix)

    rx = repo_root / 'work' / 'reflabel' / 'keyed' / stem / 'rx'
    (rx / 'transport').mkdir(parents=True, exist_ok=True)
    (rx / 'rf').mkdir(parents=True, exist_ok=True)
    wav_p = repo_root / 'w.wav'
    rec_p = repo_root / 'r.json'
    wav_p.write_bytes(b'wavdata')
    rec_p.write_bytes(b'{}')
    du_p = rx / 'transport' / 'data_units.npz'
    msc_p = rx / 'rf' / 'msc.bin'
    prov_p = rx / 'transport' / 'provenance.json'
    du_p.write_bytes(b'du')
    msc_p.write_bytes(b'msc')
    prov_p.write_bytes(local_prov)

    dev_entry = {
        stem: {
            'wav': 'w.wav',
            'receipt': 'r.json',
            'wav_bytes': wav_p.stat().st_size,
            'wav_sha256': contract.sha256_file(wav_p),
            'receipt_sha256': contract.sha256_file(rec_p),
            'data_units_npz_sha256': contract.sha256_file(du_p),
            'provenance_json_sha256': want_sha,
            'msc_bin_sha256': contract.sha256_file(msc_p),
        }
    }
    return dev_entry


def test_dryrun_provenance_portability_accepts_canonical_checkout_root_only(tmp_path):
    stem = dryrun.PAIR[0]
    ok_repo = tmp_path / 'alt_checkout'
    dev = _make_portability_repo(ok_repo, stem)
    chk = dryrun.check_inputs((stem,), repo=ok_repo, dev_inputs=dev)
    assert chk.ok and chk.checked == 5
    assert dryrun.require_inputs((stem,), repo=ok_repo, dev_inputs=dev).ok


@pytest.mark.parametrize('case', [
    {'wrong_index': True},
    {'dump_prefix': '/some/other/dir'},
    {'extra_suffix': b' '},
    {'corrupt_json': True},
])
def test_dryrun_provenance_portability_rejects_tampering_or_foreign_dump(tmp_path, case):
    stem = dryrun.PAIR[0]
    bad_repo = tmp_path / 'bad_checkout'
    dev = _make_portability_repo(bad_repo, stem, **case)
    chk = dryrun.check_inputs((stem,), repo=bad_repo, dev_inputs=dev)
    assert not chk.ok and any(m[1] == 'provenance_json' for m in chk.mismatched)
    with pytest.raises(Refusal) as ex:
        dryrun.require_inputs((stem,), repo=bad_repo, dev_inputs=dev)
    assert 'dev_input_mismatch' in ex.value.reasons


# ----------------------------------------------------------------------------------------------------------------
# End-to-end --dry-run-dec4 via real analyze_block.py on pinned venv311 (T12)
# ----------------------------------------------------------------------------------------------------------------
def _driver_code_digest():
    h = hashlib.sha256()
    for rel in (
        'examples/dec05/m1-capture/analyze_block.py',
        'examples/dec05/m1-capture/m1lib/driver.py',
        'examples/dec05/m1-capture/m1lib/canary.py',
        'examples/dec05/m1-capture/m1lib/manifest.py',
        'examples/dec05/m1-capture/m1lib/dryrun.py',
        'examples/dec05/m1-capture/m1lib/replay.py',
        'examples/dec05/m1-capture/m1lib/checks.py',
    ):
        h.update(rel.encode('ascii') + b'=' + contract.sha256_file(S.REPO / rel).encode('ascii') + b';')
    return h.hexdigest()[:16]


@pytest.mark.devdata
def test_T12_cli_dry_run_dec4_reproduces_fixtures(tmp_path):
    T4C.apply_gate(dryrun.check_inputs(dryrun.PAIR), dryrun.PAIR)
    if shutil.which('strace') is None:
        pytest.skip('strace missing')
    if not (S.REPO / 'build' / 'dream-src' / 'dream').is_file():
        pytest.skip('Dream binary missing')
    if not VENV311_PY.is_file():
        pytest.skip('work/venv311/bin/python missing')

    cache_env = os.environ.get('M1_STEP5A_CACHE')
    if cache_env:
        out = Path(cache_env) / ('dryrun_' + _driver_code_digest())
    else:
        out = tmp_path / 'dry_out'

    if not (out / 'report.json').is_file():
        if out.exists():
            shutil.rmtree(out)
        cmd = [
            'nice', '-n', '19', 'ionice', '-c3', str(VENV311_PY), '-B',
            str(S.M1 / 'analyze_block.py'), '--dry-run-dec4', '--out', str(out),
        ]
        env = dict(os.environ, PYTHONHASHSEED='0', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        proc = subprocess.run(cmd, cwd=str(S.REPO), env=env, capture_output=True, text=True, check=False)
        assert proc.returncode == 0, 'stderr:\n%s\nstdout:\n%s' % (proc.stderr, proc.stdout)

    rep = interface.load_report(out / 'report.json')
    assert rep['dry_run'] is True
    assert rep['numpy_version'] == '1.26.4' and rep['scipy_version'] == '1.13.1'
    assert rep['attempt'] == 1 and rep['rerun_of'] is None
    assert rep['absent_frequencies'] == {'3205': 'not recorded'}
    assert rep['canary']['audit_canary'] == {'groups': 17, 'matched': 17}
    assert (out / 'dry_run_manifest.json').is_file()
    assert not (out / 'c9_batch_keys.npz').exists()

    e6140 = rep['frequencies']['6140']
    assert e6140['valid'] is True and e6140['partial'] is False and e6140['stage'] == 'done'
    c9 = e6140['checks']['C9']
    assert c9['status'] == 'INFO'
    assert c9['batch_groups'] == 818 and c9['batch_complete'] == 552
    assert c9['batch_accepted'] == 506 and c9['replay_accepted'] == 506 and c9['both_accepted'] == 506
    assert c9['accept_set_differences'] == 0
    assert c9['ks0_10_differences'] <= 1
    assert [44406372, [14]] in c9['key_differences'] and [44407189, [14, 15]] in c9['key_differences']
    assert c9['float64_vs_float32_accept_differences'] == 0
    assert c9['within'] == {'accept_set': True, 'ks0_10': True, 'float64': True}
    assert e6140['checks']['C13']['a3_flips'] == 0

    # Compare written files directly against fixtures
    cov = json.loads((out / 'coverage_6140.json').read_text(encoding='ascii'))
    drf = json.loads((out / 'drift_6140.json').read_text(encoding='ascii'))
    want_words = json.loads((FIXTURES / 'dryrun_words.json').read_text())
    want_drift = json.loads((FIXTURES / 'dryrun_drift_reference.json').read_text())['block']
    assert cov['total']['S'] == {'S1': 506, 'S2': 46, 'S3': 0, 'S4': 0, 'S5': 266, 'S6': 530, 'S7': 152}
    assert cov['total']['S1_m8'] == 495 and cov['total']['mixed_receiver'] == 1
    assert cov['total']['words']['Wrx'] == want_words['total']['Wrx']
    assert cov['total']['words']['Wkeyed'] == want_words['total']['Wkeyed']
    assert drf['block']['accepted'] == want_drift['accepted'] == 506
    assert drf['block']['hist5'] == want_drift['hist5']
    assert drf['block']['hist8'] == want_drift['hist8']

    # Key by key check against dryrun_keys.csv via interface reader
    fb = interface.read_frequency_block(out, 6140, rep)
    with open(FIXTURES / 'dryrun_keys.csv', newline='') as fh:
        want_rows = list(csv.DictReader(fh))
    assert fb.keys.counters.tolist() == [int(r['counter']) for r in want_rows]
    for i, r in enumerate(want_rows):
        assert fb.keys.ks[i].tobytes().hex() == r['ks_hex']
        assert bool(fb.keys.accepted[i]) is (r['accepted'] == '1')
        assert int(fb.keys.choice[i]) == int(r['choice'])
        assert contract.margin_text(fb.keys.margin5_f32[i]) == r['margin5']
        assert contract.margin_text(fb.keys.margin8_f32[i]) == r['margin8']

    # Dry-run table 4.8 per-window check
    with open(FIXTURES / 'dryrun_table_4_8.csv', newline='') as fh:
        trows = list(csv.DictReader(fh))
    for wrow, trow in zip(cov['windows'], trows[:-1]):
        assert wrow['S']['S1'] == int(trow['S1']) and wrow['S']['S2'] == int(trow['S2'])
        assert wrow['S']['S7'] == int(trow['S7'])
