# Per-frame scheduled receiver (2026-12-04; development, integration only)

One receiver path from one IQ recording, or from a `keyed_listen.py` output, to one G.192 stream and
WAV. Every 20 ms slot gets one treatment, decided from its role, its clear mode byte and the evidence:
**exact**, **solved** (gate-accepted), **fill** or **conceal**. The existing components are reused
unchanged:
- `scripts/keyed_listen.py`;
- the frozen v3 hidden-role listener's solvers and stream assembly;
- `syn_listen.stream`;
- `null_summary.v1_rule`.

**This is integration, not an evaluation.**
- Nothing here is registered, frozen or scored against held-out data, and nothing claims a milestone.
- The only data read are development data: the two DEV captures, the capture sessions 2 and 4 segments
  on `data-dec04-capture`, and November 28 (spent, descriptive use only).

- **Design note and policy table:** [DESIGN.md](DESIGN.md). It covers the treatment of each role ×
  mode class × evidence, with its measured reason, and the roles-2/3 gate and why v3 is the default.
- **Code:**
  - [`frame_policy.py`](frame_policy.py): the pure per-slot policy.
  - [`scheduler.py`](scheduler.py): the assembly.
  - [`scripts/scheduled_listen.py`](../../../scripts/scheduled_listen.py): the entry point.
  - [`test_scheduler.py`](test_scheduler.py): the unit tests.
  - [`regress.py`](regress.py) and [`collect.py`](collect.py): the regression checks.
  - [`devset_transport.py`](devset_transport.py): writes a DEV group set as a receiver transport, so
    `keyed_listen.py --transport` runs on it unchanged.
- **Results:** [results.md](results.md) and [results.json](results.json).

## Usage

```sh
# from a keyed_listen.py output (runs the v3 solvers with the system python3, as the runbook requires)
work/venv311/bin/python scripts/scheduled_listen.py OUT --keyed KEYED_DIR              # default --gate v3
work/venv311/bin/python scripts/scheduled_listen.py OUT --keyed KEYED_DIR --gate v1
work/venv311/bin/python scripts/scheduled_listen.py OUT --keyed KEYED_DIR --gate none  # = keyed_listen.py

# reuse an existing hidden_listen_v2.py output on the same keyed stream (no new search)
work/venv311/bin/python scripts/scheduled_listen.py OUT --keyed KEYED_DIR --hidden V3_DIR --gate v1

# from IQ (runs receive_drm_iq.py and keyed_listen.py first)
work/venv311/bin/python scripts/scheduled_listen.py recording.wav OUT
work/venv311/bin/python scripts/scheduled_listen.py 6140-12k.cf32 OUT --sample-rate 12000
```

Switches:
- `--gate none|v1|v3|all`: the accept rule for solved roles 2–3. The default is `v3`; see
  [DESIGN.md](DESIGN.md#roles-23-gate).
- `--role1-gain auto|on|off`: role 1's solved gain bits. `auto` turns them on unless `--gate none`.
- `--model`: the re-ranker for the solver run. The default is the frozen
  `work/dec03-rerank/model-v3-signed-nostatic.pkl`.
- `--python`: the solver interpreter. The default is `python3`.

Outputs in `OUT/`:
- `scheduled.192` and `scheduled.wav` (32 kHz);
- `decisions.csv`, one row per slot, with columns `slot, t_s, counter, role, mode, mode_class,
  received, keyed, live, lsf_solved, v1_pass, v3_conf, gain_solved, treatment, reason`;
- `report.json`, with the treatment counts overall, by reason and by role × mode class, the stream and
  PCM hashes, and the gate;
- `keyed/` and `hidden/` when it ran those steps.

**Note on `--sample-rate`.** When `--sample-rate` or `--offset-hz` is given, the scheduler runs
`receive_drm_iq.py` itself, then `keyed_listen.py --transport`. `keyed_listen.py` passes
`--sample-rate` on as a float (`12000.0`), and `receive_drm_iq.py`'s integer parser rejects it. That
file is left unchanged.

## Regression checks and treatment counts

Container setup:
- the December 3 evening runbook: `work/venv311`, the system `python3` solver packages, and
  `restore_handoff.sh`;
- Dream from `build/build.sh`;
- the EVS reference source at `work/ref/evs/src/c-code` (`26443-g30.zip`, SHA-256 `ca1db258…`), which
  `gain_solve.py` reads.

The commands, all run under `nice -n 19`:

```sh
# DEV captures: a receiver transport from each group set, then the real keyed_listen.py and v3 listener
for s in dev1246 dev0448; do
  work/venv311/bin/python examples/dec04/scheduler/devset_transport.py work/devsets/$s.npz $PWD/work/sched/$s/transport
  work/venv311/bin/python scripts/keyed_listen.py --transport $PWD/work/sched/$s/transport $PWD/work/sched/$s/keyed
  work/venv311/bin/python examples/dec03/live-v2/hidden_listen_v2.py $PWD/work/sched/$s/keyed $PWD/work/sched/$s/v3 \
      --model work/dec03-rerank/model-v3-signed-nostatic.pkl
  work/venv311/bin/python examples/dec04/scheduler/regress.py $s work/sched/$s/keyed work/sched/$s/v3 work/sched/regress
done

# capture sessions 2 and 4 (data-dec04-capture, cloned by name into work/data-dec04-capture)
work/venv311/bin/python -I work/data-dec04-capture/restore.py work/data-dec04-capture/session-2/edo-6140-20261203T220040Z \
    work/sched/iq/edo-6140-20261203T220040Z.wav            # likewise for the other four 6140 kHz segments
work/venv311/bin/python scripts/keyed_listen.py $PWD/work/sched/iq/<rec>.wav $PWD/work/sched/cap/<rec>/keyed
work/venv311/bin/python examples/dec03/live-v2/hidden_listen_v2.py $PWD/work/sched/cap/<rec>/keyed $PWD/work/sched/cap/<rec>/v3 \
    --model work/dec03-rerank/model-v3-signed-nostatic.pkl
work/venv311/bin/python examples/dec04/scheduler/regress.py cap-s2-edo-220040Z work/sched/cap/<rec>/keyed work/sched/cap/<rec>/v3 work/sched/regress

# November 28 (release samples-2026-11-28: 6140-12k.cf32 and 6100-12k.cf32; spent, descriptive only)
work/venv311/bin/python examples/nov28/four-frequency/member-100239/receive_am.py 6100-12k.cf32 work/sched/nov28/6100.wav
work/venv311/bin/python scripts/receive_drm_iq.py $PWD/6140-12k.cf32 $PWD/work/sched/nov28/keyed-tmp/rx --sample-rate 12000
work/venv311/bin/python scripts/keyed_listen.py --transport $PWD/work/sched/nov28/keyed-tmp/rx/transport $PWD/work/sched/nov28/keyed-t
work/venv311/bin/python examples/dec03/live-v2/hidden_listen_v2.py $PWD/work/sched/nov28/keyed-t $PWD/work/sched/nov28/v3 \
    --model work/dec03-rerank/model-v3-signed-nostatic.pkl
work/venv311/bin/python examples/dec04/scheduler/regress.py nov28 work/sched/nov28/keyed-t work/sched/nov28/v3 work/sched/regress \
    --estoi-am work/sched/nov28/6100.wav

python3 examples/dec04/scheduler/collect.py work/sched/regress examples/dec04/scheduler/results.json
work/venv311/bin/python -m unittest examples/dec04/scheduler/test_scheduler.py -v
```

RESULTS_PLACEHOLDER
