#!/usr/bin/env python3
"""M1 analysis driver CLI (ANALYSIS-SPEC 6.1 to 6.10).

Usage:
  work/venv311/bin/python examples/dec05/m1-capture/analyze_block.py \
      --manifest examples/dec05/m1-capture/blocks/<block_id>/manifest.json \
      --block BLOCKDIR --out OUT [--jobs 2] [--keep-strace] [--allow-recording-load] \
      [--attempt 2 --first-report OUT1/report.json] [--run-c9]
  work/venv311/bin/python examples/dec05/m1-capture/analyze_block.py \
      --dry-run-dec4 --out OUT [--jobs 2] [--keep-strace] [--allow-recording-load]
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from m1lib.driver import main  # noqa: E402


if __name__ == '__main__':
    sys.exit(main())
