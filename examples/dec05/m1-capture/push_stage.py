#!/usr/bin/env python3
"""Commit and push a staged block tree (made by pack_block.py) to a data branch, in batches.

    nice -n 19 python3 -I examples/dec05/m1-capture/push_stage.py STAGE_DIR BRANCH [--remote URL]
        [--max-bytes 1000000000] [--keep-flac] [--dry-run]

STAGE_DIR becomes its own small git repository (it must not be inside the code repository's tracked files; work/ is
ignored there). BRANCH is created as an orphan branch. Cells whose parts.json is not yet committed are added in
batches of at most --max-bytes of file data (always at least one cell), oldest start first, one commit and one
`git push` per batch. The push is never forced and never replaces a branch: a rejected push stops the run.
After a batch is pushed, its part-NN.flac files are deleted from the working tree (the commit keeps them; use
--keep-flac to keep the files) so the stage does not hold a third copy. Deleting is safe because the commits are
made only from explicitly added paths, never with `git add -A` or `commit -a`.

Without --remote the code repository's own `origin` URL is used. No `git fetch` is ever run.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
SMALL = ['.gitignore', 'README.md', 'block.json', 'restore.py', 'MANIFEST.sha256']
MIN_FREE = 4 << 30
TRAILER = ('Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n'
           'Claude-Session: https://claude.ai/code/session_01Afh4hWcrUnpaq9MP2dKeLN')


def git(stage, *args, check=True, capture=True):
    return subprocess.run(['git', '-C', str(stage), *args], check=check, capture_output=capture, text=True)


def identity():
    out = {}
    for k in ('user.name', 'user.email'):
        out[k] = subprocess.run(['git', '-C', str(ROOT), 'config', k], capture_output=True, text=True).stdout.strip()
    if not all(out.values()):
        raise SystemExit('the code repository has no user.name / user.email to reuse')
    return out


def folder_bytes(folder):
    return sum(p.stat().st_size for p in folder.iterdir() if p.is_file())


def committed(stage, rel):
    return bool(git(stage, 'ls-files', '--', rel).stdout.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage_dir')
    ap.add_argument('branch')
    ap.add_argument('--remote')
    ap.add_argument('--max-bytes', type=int, default=1_000_000_000)
    ap.add_argument('--keep-flac', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--attempts', type=int, default=4)
    a = ap.parse_args()
    stage = Path(a.stage_dir).resolve()
    if not (stage/'block.json').exists():
        raise SystemExit(f'{stage}: no block.json (run pack_block.py first)')
    block_id = json.loads((stage/'block.json').read_text())['block_id']
    url = a.remote or subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], check=True,
                                     capture_output=True, text=True).stdout.strip()
    ident = identity()
    if not (stage/'.git').exists():
        git(stage, 'init', '-q', '-b', a.branch)
        for k, v in dict(**ident, **{'core.compression': '0', 'pack.compression': '0', 'core.looseCompression': '0',
                                     'gc.auto': '0', 'core.bigFileThreshold': '1m'}).items():
            git(stage, 'config', k, v)
        git(stage, 'remote', 'add', 'origin', url)
    head = git(stage, 'symbolic-ref', '--short', 'HEAD').stdout.strip()
    if head != a.branch:
        raise SystemExit(f'{stage} is on {head}, not {a.branch}')
    pending = sorted((d for d in (stage/block_id).iterdir()
                      if d.is_dir() and (d/'parts.json').exists() and not committed(stage, f'{block_id}/{d.name}/parts.json')),
                     key=lambda d: (d.name.rsplit('-', 1)[1], d.name))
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
    first_commit = not git(stage, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip()
    plan = [dict(cells=[d.name for d in b], bytes=sum(folder_bytes(d) for d in b)) for b in batches]
    print(json.dumps(dict(stage=str(stage), branch=a.branch, remote=('given' if a.remote else 'origin'),
                          pending_cells=len(pending), batches=len(batches), plan=plan)))
    if a.dry_run:
        return
    if not batches and first_commit:
        raise SystemExit('nothing to commit')
    if not batches:
        batches = [[]]          # only the small files may have changed (README, block.json, MANIFEST)
    for i, batch in enumerate(batches, 1):
        if shutil.disk_usage(stage).free < MIN_FREE:
            raise SystemExit('less than 4 GiB free: stop before the next batch')
        rels = [f for f in SMALL if (stage/f).exists()] + [f'{block_id}/{d.name}' for d in batch]
        git(stage, 'add', '--', *rels)
        if not git(stage, 'diff', '--cached', '--quiet', check=False).returncode == 0:
            msg = (f'Block {block_id}: {len(batch)} cell(s) {batch[0].name} .. {batch[-1].name}'
                   if batch else f'Block {block_id}: README, block.json and manifest update')
            git(stage, 'commit', '-q', '-m', f'{msg}\n\n{TRAILER}')
        for attempt in range(1, a.attempts + 1):
            r = git(stage, 'push', '-u', 'origin', a.branch, check=False)
            if r.returncode == 0:
                break
            print(f'push attempt {attempt} failed: {r.stderr.strip()[-400:]}', file=sys.stderr)
            if 'rejected' in r.stderr or 'non-fast-forward' in r.stderr:
                raise SystemExit('push rejected: the branch exists with other history; nothing forced')
            time.sleep(5 * 4 ** (attempt - 1))
        else:
            raise SystemExit(f'push failed after {a.attempts} attempts; batch {i} is committed locally and not deleted')
        if not a.keep_flac:
            for d in batch:
                for p in d.glob('part-*.flac'):
                    p.unlink()
        print(json.dumps(dict(batch=i, of=len(batches), cells=len(batch), pushed=True,
                              commit=git(stage, 'rev-parse', '--short', 'HEAD').stdout.strip())))


if __name__ == '__main__':
    main()
