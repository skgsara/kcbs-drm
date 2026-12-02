"""Reproduce the original sparse receiver receipt through its shared regression fixture."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "scripts"))
from test_kcbs_music_repeat_rate import check_gap_cases as test


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    with parser.parse_args().result.open("x") as stream:
        stream.write(json.dumps(test(), indent=2) + "\n")
