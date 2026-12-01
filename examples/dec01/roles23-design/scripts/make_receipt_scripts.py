"""Roles 2-3 design note: write results/receipt_scripts.json (an after-the-fact receipt, not a registration receipt).

Written in round 3 in the session scratchpad; copied into this track's scripts/ in round 4, where it also records its
own path and sha256 inside the receipt (the `generator` entry).

Lists, by explicit path, the sha256 of every exploratory script, the LVQ harness source, r23lib.py, the TCX20 probe
API (tcxprobe.py) and the probe binary as they are now, and for each committed exploratory receipt the hash of each
generating file at the commit that last wrote the receipt.  Reads only the named files and the git objects of the
named paths (git ls-files, log, diff and show on explicit paths; no git status, no directory walk).  Writes one file,
atomically.  No data file is opened.

Run (round 4):  PYTHONDONTWRITEBYTECODE=1 TMPDIR=<scratch> nice -n 19 python3 -I scripts/make_receipt_scripts.py
"""
import datetime
import hashlib
import json
import os
import subprocess
import sys

ROOT = '/home/user/kcbs-drm'
T = 'examples/dec01/roles23-design'
OUT = os.path.join(ROOT, T, 'results', 'receipt_scripts.json')
GENERATOR = T + '/scripts/make_receipt_scripts.py'

SCRIPTS = {
    'explore_structure': T + '/scripts/explore_structure.py',
    'explore_role_visibility': T + '/scripts/explore_role_visibility.py',
    'explore_lsf_lvq_range': T + '/scripts/explore_lsf_lvq_range.py',
    'lvq_range_harness': T + '/scripts/lvq_range_harness.c',
    'explore_role3_ref': T + '/scripts/explore_role3_ref.py',
    'explore_prefix_gate': T + '/scripts/explore_prefix_gate.py',
    'explore_ltp_prior': T + '/scripts/explore_ltp_prior.py',
    'r23lib': T + '/scripts/r23lib.py',
}
PROBE_API = 'work/a3h/tcx20/probe/tcxprobe.py'
PROBE_BIN = 'work/a3h/tcx20/probe/tcx_probe'
PROBE_BUILD = 'work/a3h/tcx20/probe/build.json'

RECEIPTS = {
    T + '/results/exploratory_structure.json': ['explore_structure'],
    T + '/results/exploratory_role_visibility.json': ['explore_role_visibility'],
    T + '/results/exploratory_lsf_lvq_range.json': ['explore_lsf_lvq_range', 'lvq_range_harness'],
    T + '/results/exploratory_role3_reference.json': ['explore_role3_ref'],
    T + '/results/exploratory_prefix_gate.json': ['explore_prefix_gate'],
    T + '/results/exploratory_ltp_prior.json': ['explore_ltp_prior'],
}


def sha(path):
    h = hashlib.sha256()
    with open(os.path.join(ROOT, path), 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def git(*args, binary=False):
    r = subprocess.run(['git', '-C', ROOT] + list(args), capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode()


def mtime(path):
    return datetime.datetime.fromtimestamp(os.stat(os.path.join(ROOT, path)).st_mtime,
                                           datetime.timezone.utc).isoformat(timespec='seconds')


def tracked(path):
    return bool(git('ls-files', '--', path).strip())


def equals_head(path):
    return subprocess.run(['git', '-C', ROOT, 'diff', '--quiet', 'HEAD', '--', path]).returncode == 0


def generator_entry():
    here = os.path.relpath(os.path.realpath(os.path.abspath(__file__)), ROOT)
    if here != GENERATOR:
        raise SystemExit('refusing to run: this generator must run from %s, not %s' % (GENERATOR, here))
    is_tracked = tracked(GENERATOR)
    return dict(path=GENERATOR, sha256=sha(GENERATOR), tracked=is_tracked,
                equals_HEAD=(equals_head(GENERATOR) if is_tracked else None), mtime_utc=mtime(GENERATOR),
                note=('This file was written by the generator named here; its sha256 is of the generator as run. '
                      'Round 3 ran an identical-logic copy from the session scratchpad; round 4 moved it into the '
                      'track and added this entry, the HEAD-equality wording and the round-4 label and notes.'))


def main():
    gen = generator_entry()
    files = {}
    for k, p in SCRIPTS.items():
        files[k] = dict(path=p, sha256=sha(p), tracked=tracked(p), equals_HEAD=equals_head(p),
                        last_commit=git('log', '-1', '--format=%h', '--', p).strip(), mtime_utc=mtime(p))
    build = json.load(open(os.path.join(ROOT, PROBE_BUILD)))
    files['tcxprobe'] = dict(path=PROBE_API, sha256=sha(PROBE_API), tracked=tracked(PROBE_API), mtime_utc=mtime(PROBE_API),
                             note='untracked rebuilt toolchain (work/, gitignored); no git history to compare against')
    files['tcx_probe_binary'] = dict(path=PROBE_BIN, sha256=sha(PROBE_BIN), tracked=tracked(PROBE_BIN), mtime_utc=mtime(PROBE_BIN),
                                     build_json_sha256=build.get('sha256'),
                                     equals_build_json=(build.get('sha256') == sha(PROBE_BIN)))
    files['tcx_probe_build_record'] = dict(path=PROBE_BUILD, sha256=sha(PROBE_BUILD), tracked=tracked(PROBE_BUILD),
                                           mtime_utc=mtime(PROBE_BUILD))
    receipts = []
    for rp, gens in RECEIPTS.items():
        commit = git('log', '-1', '--format=%h', '--', rp).strip()
        rmt = mtime(rp)
        rec = dict(receipt=rp, receipt_sha256=sha(rp), receipt_commit=commit, receipt_mtime_utc=rmt,
                   receipt_records_script_hashes=False, generating_files=[])
        for g in gens + ['r23lib']:
            p = SCRIPTS[g]
            then = hashlib.sha256(git('show', '%s:%s' % (commit, p), binary=True)).hexdigest()
            rec['generating_files'].append(dict(path=p, sha256_at_receipt_commit=then, sha256_now=files[g]['sha256'],
                                                same_now=(then == files[g]['sha256']),
                                                file_mtime_before_receipt=(files[g]['mtime_utc'] <= rmt)))
        rec['probe_api'] = dict(path=PROBE_API, sha256_now=files['tcxprobe']['sha256'],
                                file_mtime_before_receipt=(files['tcxprobe']['mtime_utc'] <= rmt))
        if rp.endswith('exploratory_lsf_lvq_range.json'):
            h = json.load(open(os.path.join(ROOT, rp)))['harness']
            rec['harness_sha256_in_receipt'] = h.get('harness_sha256')
            rec['harness_sha256_matches_source_now'] = (h.get('harness_sha256') == files['lvq_range_harness']['sha256'])
            rec['receipt_records_harness_source_hash'] = True
        receipts.append(rec)
    pg = SCRIPTS['explore_prefix_gate']
    diff = git('diff', 'e1fb858', '141b14e', '--', pg)
    added = [l for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++')]
    removed = [l for l in diff.splitlines() if l.startswith('-') and not l.startswith('---')]
    hunks = [l for l in diff.splitlines() if l.startswith('@@')]
    out = dict(
        label=('Roles 2-3 design note, round 4: generating-file hashes for the exploratory receipts '
               '(not a registration receipt)'),
        written_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
        generator=gen,
        files=files,
        receipts=receipts,
        explore_prefix_gate_docstring_only=dict(
            command='git diff e1fb858 141b14e -- ' + pg,
            hunks=hunks, lines_added=len(added), lines_removed=len(removed),
            working_tree_equals_HEAD=files['explore_prefix_gate']['equals_HEAD'],
            last_commit=files['explore_prefix_gate']['last_commit'],
            note=('The only change since the version committed with results/exploratory_prefix_gate.json (e1fb858) is '
                  'a six-line note in the module docstring (round 2, commit 141b14e); no code line changed. '
                  'working_tree_equals_HEAD and last_commit say whether the file has changed since.')),
        notes=[
            'The six exploratory receipts record their input-data hashes; only exploratory_lsf_lvq_range.json also '
            'records a code hash (the LVQ harness source, plus the lib_com objects and the harness binary). None records '
            'the sha256 of its generating Python script, r23lib.py or tcxprobe.py. This file supplies those hashes as '
            'they are now and as committed with each receipt.',
            'same_now and file_mtime_before_receipt are evidence that the receipt was written by the listed version; '
            'they are not proof (a file can be edited and restored between a run and a commit). The round-2 checker reran '
            'explore_structure.py, explore_ltp_prior.py, explore_role_visibility.py and explore_lsf_lvq_range.py and '
            'reproduced the committed receipts exactly apart from seconds; the round-3 checker reproduced five '
            'exploratory receipts exactly.',
            'tcxprobe.py, the probe binary and build.json are under work/, which .gitignore line 1 ignores, so they are in '
            'no commit; only their current hashes and mtimes can be given. The binary hash is compared with the probe '
            'build record (build.json).',
            'The generator entry names the script that wrote this file and its sha256 as run (round 4).',
            'A registration built on this design note must record, inside each receipt, the sha256 of its generating '
            'script and of every pinned file (r23lib.py, tcxprobe.py, the probe binary, the LVQ harness source and its '
            'objects), list protocol.md in MANIFEST.sha256, and either commit copies of tcxprobe.py and the probe build '
            'record into its track or rebuild the probe from the hashed reference tree inside the run and check the '
            'binary hash against its manifest (design.md section 14).',
        ])
    tmp = OUT + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(out, f, indent=1)
        f.write('\n')
    os.replace(tmp, OUT)
    print('wrote', OUT)
    print('generator', gen['path'], gen['sha256'], 'tracked', gen['tracked'])
    for r in receipts:
        print(r['receipt'].split('/')[-1], r['receipt_commit'],
              [(g['path'].split('/')[-1], g['same_now'], g['file_mtime_before_receipt']) for g in r['generating_files']],
              'probe_mtime_ok', r['probe_api']['file_mtime_before_receipt'], r.get('harness_sha256_matches_source_now', ''))
    print('prefix_gate diff:', hunks, len(added), len(removed))
    print('binary equals build.json:', files['tcx_probe_binary']['equals_build_json'])


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
