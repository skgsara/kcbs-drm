# Per-frame scheduled receiver (2026-12-04; development, integration only)

One receiver path from one IQ recording, or from a `keyed_listen.py` output, to one G.192 stream and
WAV. Every 20 ms slot gets one treatment, decided from its role, its clear mode byte and the evidence:
**exact**, **solved** (gate-accepted), **fill** or **conceal**. These existing components are reused
unchanged:
- `scripts/keyed_listen.py`;
- the frozen v3 hidden-role listener (`hidden_listen_v2.py` with the v3 model), run as a subprocess
  for its solver outputs;
- `hidden_listen.live_groups`, `syn_listen.stream` (which builds every solved and gain word) and
  `null_summary.v1_rule`.

The listener's group splice is re-implemented per slot in `scheduler.py`. The unit tests and the
hash checks below show it equal to the original.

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
- `--model`: the re-ranker. The default is the frozen
  `work/dec03-rerank/model-v3-signed-nostatic.pkl`. The scheduler runs the solvers with it. With
  `--hidden`, the hidden run's report must name this model, or the scheduler refuses. For gates v3 and
  all, it also refuses a report that names no model, or a `joint.npz` with no confidences. Its
  `report.json` records the model hash.
  - A missing model file is refused, and so is a file at the default path that does not hash to the
    frozen v3 model (`33327126…`). Any other model only draws a warning.
  - **What the model check proves.** The frozen `hidden_listen_v2.py` reuses an existing
    `joint.npz`, `pitch.npy` and `gain.npy` in its output directory. It writes `model_sha256` from the
    `--model` of its latest run. So the check proves which model that run named, not which model made
    a reused `joint.npz`. That is a limit of the frozen listener, which is left unchanged.
  - Every hidden run here started in an empty directory, with one exception: November 28's run was
    restarted after its gain solver failed for want of the EVS source. It reused the `joint.npz` and
    `pitch.npy` that the same command, with the same model, had just written.
- `--role1-gain off` keeps role 1's gain key out of everything: the role-1 fill words, and the role-2
  solved words, which start from the role-1 word. The `gain_solved` column still records whether the
  solver found a key.
- `--hidden` with `--gate none` and role-1 gain off is ignored, with a warning: no solver output is
  used.
- `--python`: the solver interpreter. The default is `python3`.

`OUT` must not exist, or must be an empty directory; it is created only after the input checks pass.
`regress.py` exits non-zero when any bit-exact check fails.

Outputs in `OUT/`:
- `scheduled.192` and `scheduled.wav` (32 kHz);
- `decisions.csv`, one row per slot, with columns `slot, t_s, counter, role, mode, mode_class,
  received, keyed, live, lsf_solved, v1_pass, v3_conf, gain_solved, treatment, reason`.
  - Under the default `--gate none` with role-1 gain off, no solver output is loaded. `live`,
    `lsf_solved`, `v1_pass` and `gain_solved` are then 0, and `v3_conf` is empty, in every row.
  - Unreceived slots have an empty `mode` and `mode_class`;
- `report.json`, with:
  - the treatment counts overall and by reason;
  - the counts by role × mode class, which cover received slots only;
  - the stream and PCM hashes;
  - the gate;
  - the solver directory and the model hash;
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

# November 28 (release samples-2026-11-28: 6140-12k.cf32 and 6100-12k.cf32, downloaded into their own
# directory work/sched/nov28-dl; spent, descriptive only)
work/venv311/bin/python examples/nov28/four-frequency/member-100239/receive_am.py work/sched/nov28-dl/6100-12k.cf32 work/sched/nov28/6100.wav
work/venv311/bin/python scripts/receive_drm_iq.py $PWD/work/sched/nov28-dl/6140-12k.cf32 $PWD/work/sched/nov28/keyed-tmp/rx --sample-rate 12000
work/venv311/bin/python scripts/keyed_listen.py --transport $PWD/work/sched/nov28/keyed-tmp/rx/transport $PWD/work/sched/nov28/keyed-t
work/venv311/bin/python examples/dec03/live-v2/hidden_listen_v2.py $PWD/work/sched/nov28/keyed-t $PWD/work/sched/nov28/v3 \
    --model work/dec03-rerank/model-v3-signed-nostatic.pkl
work/venv311/bin/python examples/dec04/scheduler/regress.py nov28 work/sched/nov28/keyed-t work/sched/nov28/v3 work/sched/regress \
    --estoi-am work/sched/nov28/6100.wav

python3 examples/dec04/scheduler/collect.py work/sched/regress examples/dec04/scheduler/results.json
work/venv311/bin/python -m unittest examples/dec04/scheduler/test_scheduler.py -v
```

### Bit-exact checks

Every check passed on all eight development recordings. The `v3` and `all` rows use the listener's own
solver outputs through `--hidden`, so they test the scheduler's assembly and gate on identical solver
files. Every hidden run names the frozen v3 re-ranker model, SHA-256 `33327126…`, and `regress.py` fails
on any other. The table was regenerated with the reviewed code: `regress.py --force` re-ran every gate
from the same solver outputs, and every hash is unchanged.

| check | what is compared | DEV 12:46 | DEV 04:48 | s2 Edo 22:00 | s2 Edo 22:20 | s2 JL1EDU 22:02 | s4 Edo 10:25 | s4 JL1EDU 10:25 | Nov 28 |
|---|---|---|---|---|---|---|---|---|---|
| `--gate none` = `keyed_listen.py` | `keyed.192` and PCM SHA-256 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `--gate v3` = v3 listener | `solver_p_g.192` and PCM SHA-256, kept slots | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `--gate all` = v3 listener | `solver_all_p_g.192` and PCM SHA-256 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

Further consistency checks:
- **The inputs reproduce the recorded runs.** The five capture keyed streams, rebuilt from the restored
  IQ, equal the registered runs' `stream_sha256` on `data-dec04-capture` (`eval/`). The November 28
  keyed stream equals `1653820b…`. The November 28 v3 run reproduces every policy hash in
  `examples/dec03/live-v3/report-nov28-descriptive.json`.
- **End to end from IQ.** `scheduled_listen.py 6140-12k.cf32 OUT --sample-rate 12000`, with the default
  gate, ran the receiver, `keyed_listen.py` and the solvers itself. It gave the same stream and PCM as
  the v3 check above.
- **Unit tests.** `test_scheduler.py` runs 17 tests, all passing:
  - the policy rules;
  - the ACELP classes against `keyed_listen.is_acelp` over all 256 mode bytes;
  - for random synthetic data units, that per-slot selection equals `hidden_listen_v2.py`'s group
    splice under the v3 and v1 flags, and under `--role1-gain off`;
  - the solver-input refusals of `load_solvers`.

### Frame-treatment counts

These are the counts per recording. [results.md](results.md) has the same table plus the hidden-role
outcomes; [results.json](results.json) adds the counts by role × mode class.

| recording | slots received | exact | fill (with gain bits under v1/v3) | solved: v1 / v3 / all | conceal under v3 |
|---|---:|---:|---:|---|---:|
| DEV 12:46 (dev1246) | 40,740 of 40,860 | 9,735 | 4,701 (4,446) | 5,621 / 8,722 / 9,398 | 17,702 |
| DEV 04:48 (dev0448) | 79,140 of 82,200 | 18,840 | 3,188 (2,502) | 3,170 / 4,935 / 6,364 | 55,237 |
| s2 Edogawa 22:00:40 | 28,060 of 56,340 | 5,115 | 4,626 (4,580) | 7,182 / 9,086 / 9,257 | 37,513 |
| s2 Edogawa 22:20:46 | 42,880 of 59,820 | 8,505 | 6,568 (6,344) | 9,165 / 12,541 / 13,140 | 32,206 |
| s2 JL1EDU 22:02:32 | 22,220 of 59,580 | 4,050 | 3,626 (3,581) | 5,829 / 7,119 / 7,255 | 44,785 |
| s4 Edogawa 10:25:01 | 29,860 of 58,200 | 5,955 | 4,172 (4,141) | 6,283 / 8,232 / 8,342 | 39,841 |
| s4 JL1EDU 10:25:01 | 48,920 of 55,140 | 11,070 | 7,602 (7,518) | 11,054 / 14,934 / 15,206 | 21,534 |
| Nov 28 (spent) | 14,840 of 14,880 | 3,435 | 2,854 (2,722) | 4,011 / 5,391 / 5,714 | 3,200 |

How to read the table:
- **Slots.** "Slots" are 20 ms slots between the first and last received group. A slot not received is
  concealed.
- **Hidden roles.** Every keyed group was complete (keyed_listen.py accepts only three-phase groups),
  so every keyed role-2/3 ACELP slot had a solved LSF key. The gate alone decides between solved and
  concealed.
- **Gate acceptance on role-2/3 ACELP slots.**
  - v3 admits 78–99%: 93% on DEV 12:46, 78% on DEV 04:48, 95–99% on the captures, 94% on Nov 28.
  - v1 admits 50–80%.
  - Both are acceptance, not accuracy. On live broadcast there is no truth for hidden roles (see
    DESIGN.md on the null).
- **Words every gate conceals by class.** These are TCX20, HQ and 'other' words in roles 1–3. The
  'other' words are WB ACELP modes 0x28–0x4f on DEV 12:46, the only recording whose bytes were
  inspected. The counts cover all received slots, keyed or not, and
  are given as a share of all received slots. Role 0 of a keyed group is exact whatever its class.
  The full table is in [results.md](results.md).
  - **TCX20 and HQ:** 62.5% on DEV 04:48 (mostly music), 38.6% on DEV 12:46, 17.5% on s2 Edogawa
    22:20, 23.0% on each session-4 capture and 12.5% on Nov 28. They are under 0.3% on s2 Edogawa
    22:00 and s2 JL1EDU.
  - **'other':** 5.9% and 7.3% of received slots on those last two captures, which is where they
    matter. Elsewhere they are at most 1.4%.
- **Two v1-rule counts.** `hidden_report.lsf_roles_v1_rule` in results.json is `hidden_listen_v2.py`'s
  count: the v1 rule applied to the final v3 pick. Gate v1 applies the rule to the v1 pick, so the
  two counts differ slightly.

### Descriptive eSTOI (November 28 only; spent; decides nothing)

November 28 is the only development recording with a reference that carries the DRM programme: the
6100 kHz AM simulcast, `score_am.py` panels and lag rule. It is spent, and these numbers are not
claims.

| gate | 57–76 s | 95–114 s | 5 s shift control |
|---|---|---|---|
| none (= keyed_listen.py) | 0.411 | 0.411 | 0.028 / −0.029 |
| v1 | 0.573 | 0.564 | 0.009 / −0.014 |
| v3 (default) | 0.617 | 0.567 | 0.012 / −0.014 |
| all | 0.617 | 0.567 | 0.012 / −0.014 |

The `none` and `v3` rows equal the published November 28 figures, as the bit-exact checks require. The
v1 row equals the frozen v1 listener's published figures to three decimals, although this gate is not
a bit-exact v1 listener (see DESIGN.md).

**No eSTOI elsewhere.**
- The DEV captures have no reference audio.
- The session 2 and 4 captures have no usable reference.
  - Registered reference checks ran on three of the five segments: s2 Edogawa 22:20 (coarse peak
    0.093) and both session-4 segments (0.058 and 0.098), against 0.45. All three failed.
  - s2 Edogawa 22:00 and s2 JL1EDU had no check.
  - The reviewed diagnosis (`docs/handoff-2026-12-04.md` and `examples/dec04/refdiag/` on the main
    working branch) found the failures at chance. Only s2 Edogawa 22:20 matched its AM, and only
    outside the registered search: the DRM matched AM audio from 260 s earlier, at 0.409, for about 9–10
    minutes.
  - No fixed alignment exists for these segments, so no eSTOI was computed on them.

## What this does not do

- **Every hidden role-1 byte past j4 is still a copy, and roles 2–3 are gate-accepted, not verified.**
  Only role-0 words are known to be exact.
- **Music gets nothing new.** TCX20/HQ hidden words are concealed. Switching to the estimator for music
  passages is not part of this step.
- **No new gate.** The v3 gate's weakness against an absent truth (v4-k64) is documented, not fixed.
  Choosing `--gate v1`, or re-scheduling from saved solver outputs with `--hidden`, is the only
  mitigation offered here.

## Data hygiene

- **Read:** the DEV group sets (`work/devsets`), the five 6140 kHz segments on `data-dec04-capture`
  (rebuilt with its `restore.py` under `python -I`), and November 28's `6140-12k.cf32` and
  `6100-12k.cf32` from the `samples-2026-11-28` release (descriptive only). The 6100 kHz partners on
  `data-dec04-capture` were not opened.
- **Not touched:** the sealed TEST references and keys, session E, and November 27.
- **Files:** no tracked file was modified; all work is in new files.
- **Jobs:** all heavy jobs ran under `nice -n 19`.
