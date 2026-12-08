#!/usr/bin/env python3
"""Build results/session/session-manifest.json from committed block manifests, recorded-blocks.txt and OUT_ROOT."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from m1lib import aggregate as agg  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


def build_arg_parser():
    ap = argparse.ArgumentParser(description='Generate ANALYSIS-SPEC 4.9 session-manifest.json')
    ap.add_argument('--out-root', required=True, help='Root directory holding <block_id>/report.json trees')
    ap.add_argument('--output', default=None, help='Output path (default results/session/session-manifest.json)')
    ap.add_argument('--blocks-dir', default=None, help='Directory holding <block_id>/manifest.json')
    ap.add_argument('--registry', default=None, help='Path to recorded-blocks.txt')
    ap.add_argument('--repo-root', default=None, help='Git repository root')
    ap.add_argument('--spec', default=None, help='Path to ANALYSIS-SPEC.md')
    ap.add_argument('--allow-uncommitted', action='store_true', help='Skip git HEAD verification (tests only)')
    return ap


def main(argv=None):
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    repo_root = Path(args.repo_root) if args.repo_root else agg.REPO_DEFAULT
    out_path = Path(args.output) if args.output else (repo_root / agg.SESSION_MANIFEST_REL)
    try:
        doc = agg.build_session_manifest(
            repo_root=repo_root,
            out_root=args.out_root,
            blocks_dir=args.blocks_dir,
            registry_path=args.registry,
            spec_path=args.spec,
            require_git=not args.allow_uncommitted,
        )
    except Refusal as exc:
        print('REFUSED %s' % exc, file=sys.stderr)
        return 2
    sha = agg.write_session_manifest(out_path, doc)
    print(contract.dumps_json({
        'output': str(out_path),
        'sha256': sha,
        'blocks': [b['block_id'] for b in doc['blocks']],
    }), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
