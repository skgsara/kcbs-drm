"""Run the two experimental frequency interpolators in addition to the standard three profiles."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts'))
from receive_drm_iq import ROOT, receive

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--sample-rate', type=int)
    args = parser.parse_args()
    receive(args.iq, args.output, os.getenv('KCBS_DREAM'), ROOT / 'work/evs_gcc_independent/EVS_dec',
            diversity=True, additional_profiles=('linear-frequency', 'dft-frequency-linear-time'),
            sample_rate=args.sample_rate)
