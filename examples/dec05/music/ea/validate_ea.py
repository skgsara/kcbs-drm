#!/usr/bin/env python3
"""Validate tcx_ea (development). Writes examples/dec05/music/ea/validate.json.

    python examples/dec05/music/ea/validate_ea.py [--streams work/phase1/streams] [--draws 2]

Checks, on every syn-dev music source (whole streams, decoded from reset at 32 kHz):
  T1  EA off: PCM equals stock `EVS_dec -q -no_delay_cmp 32` (bit for bit);
  T2  EA on with nothing unknown (k = 11) on every TCX20 frame: PCM equals T1;
  T3  invariance (fallback frames concealed): for k = 4..10, role 3 or not, policies 0 (zero) and 1 (random sign), replacing the
      unknown masked bytes of every TCX20 frame by random values leaves the PCM unchanged, bit for bit
      (the EA output may depend only on known bytes). Non-TCX20 frames are left exact.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT/'scripts'))
from ea import EADecoder, ea_byte, EA_DIR  # noqa: E402
from evs_candidates import write_g192  # noqa: E402

MUSIC = ('nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin')
KEY = 1 + 3*np.arange(11)


def sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT/'work/phase1/streams'))
    ap.add_argument('--draws', type=int, default=2)
    a = ap.parse_args()
    out = dict(binary=str(EA_DIR/'tcx_ea'), binary_sha256=sha(EA_DIR/'tcx_ea'), sources={})
    ok_all = True
    with EADecoder(32000) as d:
        for name in MUSIC:
            z = np.load(Path(a.streams)/'eval'/f'{name}.npz')
            fr = z['frames']
            good = np.ones(len(fr), bool)
            tcx = fr[:, 0] >= 0xFC
            res = dict(frames=int(len(fr)), tcx20=int(tcx.sum()))
            p0 = d.decode(fr, good)
            with tempfile.TemporaryDirectory() as t:
                write_g192(Path(t)/'x.192', fr, good)
                subprocess.run([str(ROOT/'work/evs_gcc_independent/EVS_dec'), '-q', '-no_delay_cmp', '32',
                                str(Path(t)/'x.192'), str(Path(t)/'x.raw')], check=True, capture_output=True)
                ref = np.fromfile(Path(t)/'x.raw', '<i2')
            res['T1'] = bool(np.array_equal(p0, ref))
            res['T2'] = bool(np.array_equal(p0, d.decode(fr, good, np.where(tcx, ea_byte(11), 0))))
            rng = np.random.default_rng([20261205, sum(map(ord, name))])
            t3 = {}
            for k in range(4, 11):
                for role3 in (False, True):
                    for pol in (0, 1):
                        ea = np.where(tcx, ea_byte(k, role3, pol), 0)
                        base = d.decode(fr, good, ea)
                        same = True
                        for _ in range(a.draws):
                            f = fr.copy()
                            cols = KEY[k:10] if role3 else KEY[k:]
                            if len(cols):
                                f[np.ix_(tcx, cols)] = rng.integers(0, 256, (int(tcx.sum()), len(cols))).astype(np.uint8)
                            same &= bool(np.array_equal(base, d.decode(f, good, ea)))
                        t3[f'k{k}_r3{int(role3)}_p{pol}'] = same
            res['T3'] = t3
            res['ok'] = res['T1'] and res['T2'] and all(t3.values())
            ok_all &= res['ok']
            out['sources'][name] = res
            print(name, res['T1'], res['T2'], sum(t3.values()), '/', len(t3), flush=True)
    out['all_ok'] = ok_all
    (HERE/'validate.json').write_text(json.dumps(out, indent=1) + '\n')
    print('all_ok', ok_all)


if __name__ == '__main__':
    main()
