#!/usr/bin/env python3
"""C5 (PLAN.md section 6): eSTOI of v3 at K=32 and C256 at K=256 on groups 0-249 of vb05 and am02 (development;
descriptive; it feeds section 7's per-block standard deviation and the gain set beside the +0.003 prize).

    python3 listen_run.py --d9 work/v4-k256-prep/dev-k256/dev/report.json

Four runs of the frozen syn_listen.py (work/venv311), one at a time, on the joint files C3 wrote (listen/<set>-<tag>.npz):
  k32-v3     --conf-thr 0.7 (v3's frozen threshold)
  k256-c256  --conf-thr <C256's band-rule threshold under audio-identical scoring, from D9>
with --groups 250, pitch and gain keys from work/v4-k64/<set>/{pitch,gain}.npy, and the policies
base,base_g,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact. Then analyse.py segstoi on each output directory
(per-segment eSTOI, mapped to groups; analysed in 10-group blocks by calib_analyse.py). A finished run (scores.json and
segments.npz present) is not run again. Writes listen/listen.json (threshold used, commands, exit codes).
"""
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PC = ROOT/'work/v4-k256-prep/role3-calib'
PY = 'work/venv311/bin/python'
POL = 'base,base_g,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact'


def main():
    d9p = ROOT/sys.argv[sys.argv.index('--d9') + 1]
    if d9p.exists():
        tp = json.loads(d9p.read_text())['decisions']['threshold_policy_C256']['audio']
        thr, tag_c, pol = float(tp['threshold']), 'k256-c256', tp['policy']
    else:
        # D9 does not exist (line D stopped at D8): a descriptive run of C256 at v3's threshold 0.7 instead, under its
        # own tag so that it cannot be taken for PLAN.md's k256-c256 run (NOTES.md 19:05). Its use: the per-block SD.
        thr, tag_c, pol = 0.7, 'k256-c256-t0p7', None
    L = PC/'listen'
    info = dict(d9=str(d9p.relative_to(ROOT)), d9_exists=d9p.exists(), thr_c256=thr, tag_c256=tag_c, policy_c256_audio=pol,
                runs=[])
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    for s in ('vb05', 'am02'):
        for tag, t in (('k32-v3', 0.7), (tag_c, thr)):
            d = L/f'{s}-{tag}'
            jt = 'k256-c256' if tag.startswith('k256-c256') else tag      # the joint file (C3) is the same for both
            cmds = [[PY, 'examples/dec03/syn/syn_listen.py', f'work/syn/{s}/syn.npz', str(d.relative_to(ROOT)), '--groups', '250',
                     '--joint', str((L/f'{s}-{jt}.npz').relative_to(ROOT)), '--pitch', f'work/v4-k64/{s}/pitch.npy',
                     '--gain', f'work/v4-k64/{s}/gain.npy', '--conf-thr', repr(t), '--policies', POL],
                    [PY, 'examples/dec03/v4-k64/analyse.py', 'segstoi', str(d.relative_to(ROOT)), f'work/syn/{s}/syn.npz',
                     str((L/f'{s}-{jt}.npz').relative_to(ROOT))]]
            rec = dict(set=s, tag=tag, thr=t, cmds=[' '.join(c) for c in cmds], rc=[])
            if (d/'scores.json').exists() and (d/'segments.npz').exists():
                rec['skipped_existing'] = True
            else:
                for c, log in zip(cmds, (L/f'{s}-{tag}.log', L/f'{s}-{tag}-seg.log')):
                    with open(log, 'w') as fh:
                        r = subprocess.run(c, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT)
                    rec['rc'].append(r.returncode)
                    print(s, tag, ' '.join(c[:3]), 'rc', r.returncode, flush=True)
                    if r.returncode:
                        info['runs'].append(rec)
                        (L/'listen.json').write_text(json.dumps(info, indent=1))
                        sys.exit(r.returncode)
            info['runs'].append(rec)
    (L/'listen.json').write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
