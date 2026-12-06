#!/usr/bin/env python3
"""Commit and push a staged block tree (made by pack_block.py) to a data branch, in batches.

    nice -n 19 python3 -I examples/dec05/m1-capture/push_stage.py STAGE_DIR BRANCH [--remote URL]
        [--max-bytes 500000000] [--keep-flac] [--dry-run] [--attempts 4] [--session-url URL]

STAGE_DIR becomes its own small git repository (it must not be a directory the code repository tracks; work/ is
ignored there). BRANCH is created as an orphan branch. Cells whose parts.json is not yet in the branch's HEAD are
added in batches of at most --max-bytes of file data (always at least one cell; --max-bytes is limited to 1.5e9),
oldest start first, one commit and one `git push` per batch. The push is never forced and never replaces a branch: a
rejected push stops the run, and so does a server-side refusal (no retry).

Every run (1) sets origin to the URL it was given (`--remote`, else the code repository's own `origin`), so the URL
printed in the plan is the one used; (2) resets the index to HEAD, so a run that was killed between `git add` and
`git commit` leaves nothing staged behind; (3) pushes commits that an earlier run made but could not push BEFORE it
commits another batch, so one push never carries more than one batch; (4) commits only paths added explicitly (never
`git add -A` or `commit -a`).
Before a push, every file that a batch's parts.json names must be in the commit; if one is missing the run stops
before pushing or deleting anything. After a successful push, the part-NN.flac files of every cell whose files are in
HEAD (and so in the pushed branch) are deleted from the working tree, so the stage does not hold a second copy (the
commits keep them; --keep-flac keeps the files). The stage's `.git` then holds the data: delete the whole stage only
after the branch has been checked.
The small files (README.md, block.json, MANIFEST.sha256) go into every commit and describe the stage at that moment;
only the last commit carries the final state.

--dry-run prints the plan and writes nothing (no repository is created). No `git fetch` is ever run.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
SMALL = ['.gitignore', 'README.md', 'block.json', 'restore.py', 'MANIFEST.sha256']
MIN_FREE = 4 << 30
MAX_BYTES_LIMIT = 1_500_000_000
SESSION_URL = 'https://claude.ai/code/session_01Afh4hWcrUnpaq9MP2dKeLN'
ENV = dict(os.environ, LC_ALL='C', LANG='C')


def git(stage, *args, check=True):
    r = subprocess.run(['git', '-C', str(stage), *args], capture_output=True, text=True, env=ENV)
    if check and r.returncode:
        raise SystemExit(f'git {" ".join(args)} failed (rc {r.returncode}): {r.stderr.strip()[-1500:]}')
    return r


def redact(url):
    return re.sub(r'//[^/@]*@', '//***@', url)


def identity():
    out = {}
    for k in ('user.name', 'user.email'):
        out[k] = subprocess.run(['git', '-C', str(ROOT), 'config', k], capture_output=True, text=True).stdout.strip()
    if not all(out.values()):
        raise SystemExit('the code repository has no user.name / user.email to reuse')
    return out


def folder_bytes(folder):
    return sum(p.stat().st_size for p in folder.iterdir() if p.is_file())


def head_paths(stage, block_id):
    """Paths under <block_id>/ in HEAD's tree (empty when HEAD is unborn)."""
    r = git(stage, 'ls-tree', '-r', '--name-only', 'HEAD', '--', block_id, check=False)
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()


def has_head(stage):
    return git(stage, 'rev-parse', '--verify', '-q', 'HEAD', check=False).returncode == 0


def push_head(stage, branch, attempts):
    for attempt in range(1, attempts + 1):
        r = git(stage, 'push', '-u', 'origin', branch, check=False)
        if r.returncode == 0:
            return
        err = r.stderr
        if '[rejected]' in err and re.search(r'non-fast-forward|fetch first|stale info', err):
            raise SystemExit(f'push rejected: the remote branch holds other history; nothing was forced.\n{err[-1500:]}')
        if '[remote rejected]' in err or 'declined' in err or 'denied' in err.lower():
            raise SystemExit(f'the remote declined the push (not retried):\n{err[-2500:]}')
        print(f'push attempt {attempt} of {attempts} failed: {err.strip()[-600:]}', file=sys.stderr)
        if attempt < attempts:
            time.sleep(5 * 4 ** (attempt - 1))
    raise SystemExit(f'push failed after {attempts} attempts; the commit is kept locally and nothing was deleted')


def ahead(stage):
    """Commits in HEAD that the remote-tracking ref does not hold (all of them when it was never pushed)."""
    if not has_head(stage):
        return 0
    if git(stage, 'rev-parse', '--verify', '-q', '@{u}', check=False).returncode != 0:
        return int(git(stage, 'rev-list', '--count', 'HEAD').stdout.strip())
    return int(git(stage, 'rev-list', '--count', '@{u}..HEAD').stdout.strip())


def delete_pushed_flac(stage, block_id, cells):
    inside = head_paths(stage, block_id)
    n = 0
    for d in cells:
        for p in d.glob('part-*.flac'):
            if f'{block_id}/{d.name}/{p.name}' in inside:
                p.unlink()
                n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage_dir')
    ap.add_argument('branch')
    ap.add_argument('--remote')
    ap.add_argument('--max-bytes', type=int, default=500_000_000)
    ap.add_argument('--keep-flac', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--attempts', type=int, default=4)
    ap.add_argument('--session-url', default=SESSION_URL)
    a = ap.parse_args()
    if not 0 < a.max_bytes <= MAX_BYTES_LIMIT:
        raise SystemExit(f'--max-bytes must be between 1 and {MAX_BYTES_LIMIT}')
    if a.attempts < 1:
        raise SystemExit('--attempts must be 1 or more')
    stage = Path(a.stage_dir).resolve()
    if not (stage/'block.json').exists():
        raise SystemExit(f'{stage}: no block.json (run pack_block.py first)')
    block_id = json.loads((stage/'block.json').read_text())['block_id']
    bdir = stage/block_id
    if not bdir.is_dir():
        raise SystemExit(f'{bdir}: no such directory')
    url = a.remote or subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], check=True,
                                     capture_output=True, text=True).stdout.strip()
    cells = sorted((d for d in bdir.iterdir() if d.is_dir() and not d.name.startswith('.')
                    and (d/'parts.json').exists() and (d/'MANIFEST.sha256').exists()),
                   key=lambda d: (d.name.rsplit('-', 1)[1], d.name))
    have_repo = (stage/'.git').exists()
    done = head_paths(stage, block_id) if have_repo else set()
    pending = [d for d in cells if f'{block_id}/{d.name}/parts.json' not in done]
    batches, cur, size = [], [], 0
    for d in pending:
        b = folder_bytes(d)
        if cur and size + b > a.max_bytes:
            batches.append(cur)
            cur, size = [], 0
        cur.append(d)
        size += b
    if cur:
        batches.append(cur)
    plan = [dict(cells=[d.name for d in b], bytes=sum(folder_bytes(d) for d in b)) for b in batches]
    print(json.dumps(dict(stage=str(stage), branch=a.branch, remote_url=redact(url), repo_exists=have_repo,
                          unpushed_commits=ahead(stage) if have_repo else 0, pending_cells=len(pending),
                          batches=len(batches), plan=plan)))
    if a.dry_run:
        return
    if not have_repo:
        git(stage, 'init', '-q', '-b', a.branch)
        git(stage, 'remote', 'add', 'origin', url)
    for k, v in dict(**identity(), **{'core.compression': '0', 'pack.compression': '0', 'core.looseCompression': '0',
                                      'gc.auto': '0', 'core.bigFileThreshold': '1m'}).items():
        git(stage, 'config', k, v)
    git(stage, 'remote', 'set-url', 'origin', url)
    if git(stage, 'remote', 'get-url', 'origin').stdout.strip() != url:
        raise SystemExit('could not set the remote URL')
    head = git(stage, 'symbolic-ref', '--short', 'HEAD').stdout.strip()
    if head != a.branch:
        raise SystemExit(f'{stage} is on {head}, not {a.branch}')
    if has_head(stage):
        git(stage, 'reset', '-q')
    else:
        git(stage, 'read-tree', '--empty')
    if ahead(stage):                      # commits from an earlier run that never reached the remote go first
        push_head(stage, a.branch, a.attempts)
        if not a.keep_flac:
            delete_pushed_flac(stage, block_id, cells)
    if not batches:
        batches = [[]]                    # only the small files may have changed (README, block.json, MANIFEST)
    for i, batch in enumerate(batches, 1):
        if shutil.disk_usage(stage).free < MIN_FREE:
            raise SystemExit('less than 4 GiB free: stop before the next batch')
        git(stage, 'add', '-f', '--', *[f for f in SMALL if (stage/f).exists()], *[f'{block_id}/{d.name}' for d in batch])
        if git(stage, 'diff', '--cached', '--quiet', check=False).returncode != 0:
            msg = (f'Block {block_id}: {len(batch)} cell(s) {batch[0].name} .. {batch[-1].name}'
                   if batch else f'Block {block_id}: README, block.json and manifest update')
            git(stage, 'commit', '-q', '-m', f'{msg}\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n'
                f'Claude-Session: {a.session_url}')
            inside = head_paths(stage, block_id)
            for d in batch:                # everything the cell's parts.json names must be in the commit
                names = [p['file'] for p in json.loads((d/'parts.json').read_text())['parts']]
                names += ['parts.json', 'receipt.json', 'MANIFEST.sha256']
                names += ['timing.csv.gz'] if (d/'timing.csv.gz').exists() else []
                missing = [n for n in names if f'{block_id}/{d.name}/{n}' not in inside]
                if missing:
                    raise SystemExit(f'{d.name}: {missing} are not in the commit; nothing pushed or deleted')
        push_head(stage, a.branch, a.attempts)
        gone = 0 if a.keep_flac else delete_pushed_flac(stage, block_id, cells)
        print(json.dumps(dict(batch=i, of=len(batches), cells=len(batch), pushed=True, flac_files_deleted=gone,
                              commit=git(stage, 'rev-parse', '--short', 'HEAD').stdout.strip())))


if __name__ == '__main__':
    main()
