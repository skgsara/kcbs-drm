"""Run the registered pilot trial with its original long-recording-only window schedule."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import receive_drm_iq as receiver


def registered_windows(frames, rate):
    if frames <= 64 * rate:
        return
    for start in range(0, (frames + rate - 1) // rate, 56):
        yield start
        if (start + 64) * rate >= frames:
            break


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("iq", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--dream", required=True, type=Path)
    args = p.parse_args()
    with patch.object(receiver, "acquisition_windows", registered_windows):
        report = receiver.receive(args.iq, args.out, args.dream, None, diversity=True, reacquire=True,
                                  sample_rate=912000, offset_hz=-13.)
    print(json.dumps(report, indent=2))
