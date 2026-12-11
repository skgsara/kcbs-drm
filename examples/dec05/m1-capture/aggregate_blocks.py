#!/usr/bin/env python3
"""Aggregate M1 block reports across a verified session-manifest.json (ANALYSIS-SPEC 4.9, T18, T26)."""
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
    ap = argparse.ArgumentParser(description='Aggregate M1 block outputs across session-manifest.json')
    ap.add_argument('--out-root', required=True, help='Root directory holding <block_id>/report.json trees')
    ap.add_argument('--out', required=True, help='Output directory for aggregate.json and aggregate_summary.txt')
    ap.add_argument('--session-manifest', default=None, help='Path to committed session-manifest.json')
    ap.add_argument('--blocks-dir', default=None, help='Directory holding <block_id>/manifest.json')
    ap.add_argument('--registry', default=None, help='Path to recorded-blocks.txt')
    ap.add_argument('--repo-root', default=None, help='Git repository root')
    ap.add_argument('--spec', default=None, help='Path to ANALYSIS-SPEC.md')
    ap.add_argument('--supplementary-report', action='append', default=[],
                    help='Optional BLOCK_ID=PATH attempt-2 report (A15; printed without entering any sum)')
    ap.add_argument('--allow-uncommitted-session-manifest', action='store_true',
                    help='Allow uncommitted session-manifest.json (tests only)')
    ap.add_argument('--allow-uncommitted', action='store_true', help='Skip git HEAD verification (tests only)')
    return ap


def _parse_supplementary(items):
    out = {}
    for item in items or ():
        if '=' not in item:
            raise Refusal(['R10', 'supplementary_arg_malformed'], {'arg': item}, run_level=True)
        bid, raw_p = item.split('=', 1)
        bid = bid.strip()
        raw_p = raw_p.strip()
        if not bid or not raw_p:
            raise Refusal(['R10', 'supplementary_arg_malformed'], {'arg': item}, run_level=True)
        if bid in out:
            raise Refusal(['R10', 'duplicate_supplementary_block'], {'block_id': bid}, run_level=True)
        out[bid] = Path(raw_p)
    return out


def main(argv=None):
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    repo_root = Path(args.repo_root) if args.repo_root else agg.REPO_DEFAULT
    sm_path = Path(args.session_manifest) if args.session_manifest else (repo_root / agg.SESSION_MANIFEST_REL)
    try:
        supp = _parse_supplementary(args.supplementary_report)
        doc = agg.aggregate_session(
            session_manifest_path=sm_path,
            repo_root=repo_root,
            out_root=args.out_root,
            blocks_dir=args.blocks_dir,
            registry_path=args.registry,
            spec_path=args.spec,
            require_committed=not args.allow_uncommitted_session_manifest,
            require_git=not args.allow_uncommitted,
            supplementary_reports=supp,
        )
    except Refusal as exc:
        print('REFUSED %s' % exc, file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    agg_raw = contract.dumps_json(doc).encode('ascii')
    (out_dir / 'aggregate.json').write_bytes(agg_raw)
    summary = agg.format_text_summary(doc)
    (out_dir / 'aggregate_summary.txt').write_bytes(summary.encode('ascii'))
    print(contract.dumps_json({
        'aggregate_json': str(out_dir / 'aggregate.json'),
        'aggregate_sha256': contract.sha256_bytes(agg_raw),
        'frequencies': sorted(doc['frequencies']),
    }), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
