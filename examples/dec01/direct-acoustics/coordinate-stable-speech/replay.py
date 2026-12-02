"""Replay all blinded estimates, seal them and score in a new output directory."""
import argparse
from pathlib import Path
from threadpoolctl import threadpool_limits
import freeze
import measure

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    freeze.WORK=measure.WORK=args.output.resolve()
    with threadpool_limits(limits=1):
        for name in freeze.NAMES:
            freeze.forecast(name)
        freeze.seal()
        freeze.save(freeze.WORK/"results.json",measure.score())
