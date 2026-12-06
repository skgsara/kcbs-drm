"""Runs the PINNED receiver (examples/dec04/scheduler/scheduler.py schedule) on the dev0448 span for the step-3 tests and writes
its output (frames, keep, decision rows) under OUT. Not a test module.

Why a separate process: the pinned solved-word builder (examples/dec03/syn/syn_listen.py) is written for numpy 1.x and fails on
numpy 2 (OverflowError in put_gain), and LISTEN-SESSION-SPEC 3.3 runs the generator, and with it the scheduler, under
work/venv311/bin/python (numpy 1.26.4). The tests run under python3 and start this script under the venv interpreter;
receiver_m8.py needs numpy only and is applied in the test process (and, for the cross-interpreter check, here).

    work/venv311/bin/python tests/step3_runner.py OUT JOBS.json
    JOBS.json: [{"name": str, "tag": solver-record run, "mode": none|xor|random|zero, "positions": [..],
                 "plant_first_fill_group": int (optional; XOR that value into ks[11..15] of the first group, by counter, that
                 has a role-1 FILL slot in the unperturbed run)}, ...]
Writes OUT/<name>.npz (frames, keep), OUT/<name>.rows.json and OUT/<name>.meta.json (first counter, planted counter). With the
job key "wrap_m8lo_positions": [..] it also writes, with those positions declared M8LO, the result of receiver_m8.wrap_schedule
on the output above (OUT/<name>.wrapped.*) and of receiver_m8.schedule_wrapped (the pinned scheduler followed by the wrapper,
OUT/<name>.sw.*), each as .npz, .rows.json and .report.json, so the interpreter that runs the pinned receiver also runs the
wrapper.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3_support as S  # noqa: E402


def main(out_dir, jobs_path):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(Path(jobs_path).read_text())
    base_rows = None
    for job in jobs:
        ks = S.perturbed_ks(job['mode'], job['positions'])
        meta = dict(name=job['name'], tag=job['tag'], mode=job['mode'], positions=job['positions'])
        K0 = S.build_K(ks)
        if 'plant_first_fill_group' in job:
            if base_rows is None:
                _f, _k, base_rows = S.run_pinned(S.build_K(), 'base')
            fill_groups = sorted({r[2] for r in base_rows if r[13] == 'fill' and r[3] == 1})
            target = fill_groups[0]
            pos = int(np.flatnonzero(K0['counters'] == target)[0])
            ks = ks.copy()
            ks[pos, 11:16] ^= np.uint8(job['plant_first_fill_group'])
            K0 = S.build_K(ks)
            meta['planted_counter'] = int(target)
        frames, keep, rows = S.run_pinned(K0, job['tag'])
        np.savez(out / (job['name'] + '.npz'), frames=frames, keep=keep)
        (out / (job['name'] + '.rows.json')).write_text(json.dumps([list(r) for r in rows]))
        meta['first'] = int(K0['first'])
        (out / (job['name'] + '.meta.json')).write_text(json.dumps(meta))
        if 'wrap_m8lo_positions' in job:
            import receiver_m8 as rm
            from frame_policy import Config
            lo = S.counters_at(K0, job['wrap_m8lo_positions'])
            facts = S.facts_for(K0, lo)
            res = rm.wrap_schedule(frames, keep, rows, facts)
            lsf, pitch, gain = S.solver_records(job['tag'])
            one = rm.schedule_wrapped(K0, Config(gate='v3'), facts, lsf, pitch, gain)      # the pinned scheduler, then the wrapper
            for suffix, r in (('wrapped', res), ('sw', one)):
                np.savez(out / ('%s.%s.npz' % (job['name'], suffix)), frames=r.frames, keep=r.keep)
                (out / ('%s.%s.rows.json' % (job['name'], suffix))).write_text(json.dumps([list(x) for x in r.rows]))
                (out / ('%s.%s.report.json' % (job['name'], suffix))).write_text(json.dumps(r.report, sort_keys=True))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
