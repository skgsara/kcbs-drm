#!/usr/bin/env python3
"""MODEL, NOT A MEASUREMENT: how much of the second receiver's coverage gain would reach a live listener in time.

    work/venv311/bin/python examples/dec05/live-map/latency_model.py [RX_A_TRANSPORT RX_B_TRANSPORT] [--out FILE.json]

Defaults: the Dec-4 pair jl1edu-6140-20261204T220059Z (A, "first receiver") and edo-6140-20261204T220757Z
(B, "second receiver") baseline transports under work/reflabel/keyed/.

The question (live-map README, S4): a live merger holds a group until its three phases are in; units from
the second receiver arrive later than the first receiver's. How many of the groups that are complete ONLY
because of the second receiver would still be complete before a playout deadline D?

The model, every number an assumption:
  arrival of unit (c, phase) at the merger from receiver A  = T(c) + 2.8 + 0.4*phase + 0.4 s
  from receiver B                                            = the same + L s
  This is an OPTIMISTIC FLOOR, 0.2-1.0 s earlier than the live-map README (S4, architecture B), not that
  README's estimate. The README gives: the phase-0 frame on air at T(c)+2.6..3.0 s; Dream emits a record about
  0.8 s after a frame's first sample (0.4 s of frame plus about 0.4 s), so phase 2 (frame start 0.8 s after
  phase 0's) is emitted at T(c)+4.2..4.6 s; transport adds 0..0.4 s, so phase 2 arrives at T(c)+4.2..5.0 s and
  phase p at T(c)+3.4..4.2+0.4*p. The formula above takes the middle of the frame start (2.8) and then only
  adds the frame length (0.4): it is the instant the phase's frame ends on air. It leaves out Dream's 0.4 s
  emission delay after the frame end and the 0..0.4 s of transport, and it ignores the +-0.2 s spread of
  the frame start. Its minimum completion, phase 2 at T(c)+4.0 s (t_min), is therefore 0.2-1.0 s below the
  README's 4.2-5.0 s. (T(c) is the counter clock, T(c) = 1795934381.232 + (c - 44000000)*1.2 s,
  examples/dec04/streams/analyse_probe.py.) The README constants are kept below as README_* and used only to
  state how far the floor is from them.
  completion of group c = max over phases of the EARLIEST arrival over the receivers that hold the phase.
  A group is in time for deadline D when completion - T(c) <= D. (This D is measured from T(c). The M1 plan,
  docs/M1-capture-plan-2026-12-05.md, measures its D = 4 s from the arrival of the group's last data unit at
  the first-arriving receiver instead, because phase 2 cannot arrive before T(c)+4.2 s: this model is not
  that replay.)
  union-only gain = groups complete in the union (group_store.GroupStore, the merge rule) but not complete
  in receiver A alone. The reverse direction (lag on A, gain over B) is reported too.
  L (extra lag of the second receiver) in {0, 1, 2, 5} s; D in {3, 4, 5} s.
  Two scopes: the whole recordings, and the overlap window (counters both receivers could have heard). The
  two Dec-4 recordings only overlap for part of their length, so the whole-recording gain includes groups the
  first receiver was not recording at all; with two receivers listening at the same time only the overlap
  window is the realistic gain.

WHAT THE RESULT IS. It reduces to L <= D - t_min. A gain group is in time iff L <= D - t, where t is the
model's arrival of the latest phase that only the lagged receiver holds (t = 3.2 + 0.4*phase s). For almost
every gain group that phase is 2, so t = t_min = 4.0 s and the in-time share is a step: all of the gain groups for
L <= D - 4.0, none above (a handful of groups whose latest lagged-only phase is 0 or 1 stay in time for 0.4-0.8 s more lag).
The tables restate the model's constants times the gain-group count; the recordings enter only through that
count and through how many groups have which phase held only by the lagged receiver (printed and in the
JSON). With the README's phase-2 arrival (4.2-5.0 s) instead of 4.0 s the thresholds are L <= D - 4.2 ..
D - 5.0: D = 3 s and D = 4 s (from T(c)) are then never met, even at L = 0, and D = 5 s needs L <= 0.8 .. 0 s.

THE INTER-RECEIVER LAG L IS UNMEASURED. Nothing here was measured live: both recordings were made
separately, their units are merged offline, and the web-SDR network and server lags are not in the data.
The arrival formula is an optimistic desk floor, not a measurement and not the README's range. D = 3 s lies
below the model's own minimum completion time of 4.0 s (phase 2 at 2.8 + 0.8 + 0.4), so no group is ever in
time at D = 3; D = 4 s is met only because of the 0.2-1.0 s by which the floor undercuts the README.
The results say how sensitive the gain is to L and D, not what a live system would achieve.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_store import GroupStore, read_transport_units  # noqa: E402

BASE = ROOT/'work/reflabel/keyed'
DEFAULT_A = BASE/'jl1edu-6140-20261204T220059Z/rx/transport'
DEFAULT_B = BASE/'edo-6140-20261204T220757Z/rx/transport'
C_REF, T_REF, GROUP_S = 44_000_000, 1795934381.232, 1.2
# The model: middle of the README's frame-start range, then one frame (0.4 s) per phase and one frame length to its end.
FIRST_PHASE_MS, PHASE_MS, FRAME_END_MS = 2800, 400, 400
# The live-map README (S4, architecture B) for the same quantities. The model's arrival is its frame END; the README's
# is the Dream emission (0.8 s after the frame's first sample) plus transport.
README_FIRST_PHASE_MS = (2600, 3000)     # phase-0 frame first sample on air, after T(c)
README_EMISSION_MS = 800                 # Dream emits a record this long after its frame's first sample
README_TRANSPORT_MS = (0, 400)
LAGS_S = (0, 1, 2, 5)
DEADLINES_S = (3, 4, 5)


def arrival_ms(phase, lag_ms=0):
    """Arrival of a phase at the merger, in integer milliseconds after T(c): the model's optimistic floor."""
    return FIRST_PHASE_MS + PHASE_MS*phase + FRAME_END_MS + lag_ms


def readme_arrival_ms(phase):
    """The README's (earliest, latest) arrival of a phase, in ms after T(c) (phase 2: 4200, 5000)."""
    return tuple(first + PHASE_MS*phase + README_EMISSION_MS + tr
                 for first, tr in zip(README_FIRST_PHASE_MS, README_TRANSPORT_MS))


T_MIN_MS = arrival_ms(2)                 # the model's minimum completion: phase 2 on the unlagged receiver (4000)


def completion_ms_ms(c, held_a, held_b, lag_a_ms, lag_b_ms):
    """Completion offset of group c in ms after T(c): max over phases of the earliest arrival (lags in ms)."""
    worst = 0
    for p in range(3):
        times = [arrival_ms(p, lag) for held, lag in ((held_a, lag_a_ms), (held_b, lag_b_ms)) if (c, p) in held]
        worst = max(worst, min(times))
    return worst


def completion_ms(c, held_a, held_b, lag_a_s, lag_b_s):
    """The same with lags in seconds."""
    return completion_ms_ms(c, held_a, held_b, 1000*lag_a_s, 1000*lag_b_s)


def complete_set(held):
    counters = {c for c, _ in held}
    return {c for c in counters if all((c, p) in held for p in range(3))}


def table(union, alone, held_a, held_b, lagged, window=None):
    """Share of the union-only gain in time, for each lag and deadline. lagged: 'B' or 'A'.
    window: optional (first, last) counters; only groups inside it are considered."""
    if window is not None:
        union = {c for c in union if window[0] <= c <= window[1]}
    gain = sorted(union - alone)
    lagged_held, other_held = (held_b, held_a) if lagged == 'B' else (held_a, held_b)
    latest_only = dict.fromkeys(('phase0', 'phase1', 'phase2'), 0)      # latest phase only the lagged receiver holds
    for c in gain:
        only = [p for p in range(3) if (c, p) in lagged_held and (c, p) not in other_held]
        latest_only[f'phase{max(only)}'] += 1       # a gain group always has one: the unlagged receiver lacks a phase
    rows = []
    for lag in LAGS_S:
        lag_a, lag_b = (0, lag) if lagged == 'B' else (lag, 0)
        offsets = {c: completion_ms(c, held_a, held_b, lag_a, lag_b) for c in gain}
        row = dict(lag_s=lag, completion_offset_s=dict(
            min=min(offsets.values())/1000 if offsets else None, max=max(offsets.values())/1000 if offsets else None))
        for d in DEADLINES_S:
            n = sum(1 for v in offsets.values() if v <= 1000*d)
            row[f'in_time_D{d}'] = dict(groups=n, share=round(n/len(gain), 4) if gain else None)
        # the first receiver's own groups, for scale (not part of the gain)
        base_lag_a, base_lag_b = (0, lag) if lagged == 'B' else (lag, 0)
        row['union_groups_in_time'] = {f'D{d}': sum(1 for c in union if completion_ms(c, held_a, held_b, base_lag_a, base_lag_b) <= 1000*d)
                                       for d in DEADLINES_S}
        rows.append(row)
    # a finer sweep of L (0 to 6 s in 0.5 s steps): the share is a step in L, because a group completes at its
    # latest phase and almost every gain group is complete in the lagged receiver alone
    sweep = {}
    for d in DEADLINES_S:
        sweep[f'D{d}'] = []
        for lag_ms in range(0, 6500, 500):
            lag_a, lag_b = (0, lag_ms) if lagged == 'B' else (lag_ms, 0)
            n = sum(1 for c in gain if completion_ms_ms(c, held_a, held_b, lag_a, lag_b) <= 1000*d)
            sweep[f'D{d}'].append(dict(lag_s=lag_ms/1000, groups=n, share=round(n/len(gain), 4) if gain else None))
    return dict(gain_groups=len(gain), latest_phase_held_only_by_the_lagged_receiver=latest_only, rows=rows,
                sweep_L_0_to_6s=sweep)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('transports', nargs='*', help='RX_A_TRANSPORT RX_B_TRANSPORT (default: the Dec-4 jl1edu/edo pair)')
    ap.add_argument('--out', default=str(Path(__file__).resolve().parent/'results/latency-model.json'))
    a = ap.parse_args()
    if len(a.transports) not in (0, 2):
        ap.error('give two transport directories, or none for the default pair')
    dir_a, dir_b = (Path(t) for t in a.transports) if a.transports else (DEFAULT_A, DEFAULT_B)
    held, shas = [], []
    for d in (dir_a, dir_b):
        c, p, _, sha = read_transport_units(d)
        held.append({(int(x), int(y)) for x, y in zip(c, p)})
        shas.append(sha)
    held_a, held_b = held
    store = GroupStore.from_transports([dir_a, dir_b])
    union = set(store.complete_groups())
    comp_a, comp_b = complete_set(held_a), complete_set(held_b)
    both = union & comp_a & comp_b
    lo = max(min(c for c, _ in held_a), min(c for c, _ in held_b))
    hi = min(max(c for c, _ in held_a), max(c for c, _ in held_b))
    window = (lo, hi)
    in_win = lambda groups: sum(1 for c in groups if lo <= c <= hi)     # noqa: E731
    result = dict(
        kind='MODEL, NOT A MEASUREMENT',
        warning='The inter-receiver lag L is unmeasured; the arrival formula is an OPTIMISTIC desk floor 0.2-1.0 s '
                'earlier than the live-map README (phase 2 arrives at T(c)+4.2..5.0 s there, 4.0 s here); '
                'D=3 s is below the model minimum completion (4.0 s), so no group is in time at D=3. '
                'The result reduces to L <= D - t_min.',
        model=dict(arrival_s='T(c) + 2.8 + 0.4*phase + 0.4 (+ L for the lagged receiver): the instant the frame ends on '
                             'air at the middle of the README frame-start range; an OPTIMISTIC FLOOR',
                   completion='max over phases of the earliest arrival over the receivers holding the phase',
                   in_time='completion - T(c) <= D', union_only_gain='complete in the union, not complete in the unlagged receiver alone',
                   counter_clock=dict(C_REF=C_REF, T_REF=T_REF, group_s=GROUP_S),
                   lags_s=list(LAGS_S), deadlines_s=list(DEADLINES_S)),
        readme_range=dict(
            source='examples/dec05/live-map/README.md, architecture B: phase-0 frame on air T(c)+2.6..3.0 s, Dream emits '
                   'about 0.8 s after a frame first sample, transport 0..0.4 s',
            phase_arrival_s={f'phase{p}': [x/1000 for x in readme_arrival_ms(p)] for p in range(3)},
            model_phase_arrival_s={f'phase{p}': arrival_ms(p)/1000 for p in range(3)},
            model_floor_below_readme_s={f'phase{p}': [(x - arrival_ms(p))/1000 for x in readme_arrival_ms(p)]
                                        for p in range(3)}),
        reduces_to=dict(
            statement='L <= D - t_min. A gain group is in time iff L <= D - t, t = the model arrival of the latest phase '
                      'that only the lagged receiver holds (3.2 + 0.4*phase s). For almost every gain group that is '
                      'phase 2, t = t_min = 4.0 s: the in-time share is a step in L at D - t_min, so the tables '
                      'restate the model constants times the gain-group count. See '
                      'latest_phase_held_only_by_the_lagged_receiver in each table for the exceptions.',
            t_min_s=T_MIN_MS/1000,
            max_lag_s_for_a_group_whose_phase2_only_the_lagged_receiver_holds={
                f'D{d}': dict(model_floor=(1000*d - T_MIN_MS)/1000,
                              readme_best_case=(1000*d - readme_arrival_ms(2)[0])/1000,
                              readme_worst_case=(1000*d - readme_arrival_ms(2)[1])/1000) for d in DEADLINES_S},
            negative_means='even L = 0 is too late'),
        inputs=[dict(transport=str(d), sha256=s, units=len(h), complete_groups=len(complete_set(h)))
                for d, s, h in ((dir_a, shas[0], held_a), (dir_b, shas[1], held_b))],
        union=dict(units=store.unit_count(), complete_groups=len(union), conflicts=len(store.conflicts()),
                   complete_in_both=len(both),
                   t_first_complete_unix=round(T_REF + (min(union) - C_REF)*GROUP_S, 3) if union else None,
                   t_last_complete_unix=round(T_REF + (max(union) - C_REF)*GROUP_S, 3) if union else None),
        overlap_window=dict(first_counter=lo, last_counter=hi, seconds=round((hi - lo + 1)*GROUP_S, 1),
                            complete_groups=dict(A=in_win(comp_a), B=in_win(comp_b), union=in_win(union))),
        lag_on_B_gain_over_A=table(union, comp_a, held_a, held_b, 'B'),
        lag_on_A_gain_over_B=table(union, comp_b, held_a, held_b, 'A'),
        in_overlap_window_lag_on_B_gain_over_A=table(union, comp_a, held_a, held_b, 'B', window),
        in_overlap_window_lag_on_A_gain_over_B=table(union, comp_b, held_a, held_b, 'A', window),
    )
    gain = sorted(union - comp_a)
    result['lag_on_B_gain_over_A']['composition'] = dict(
        complete_in_B_alone=sum(1 for c in gain if c in comp_b),
        needing_units_from_both=sum(1 for c in gain if c not in comp_b))
    gain = sorted(union - comp_b)
    result['lag_on_A_gain_over_B']['composition'] = dict(
        complete_in_A_alone=sum(1 for c in gain if c in comp_a),
        needing_units_from_both=sum(1 for c in gain if c not in comp_a))
    for key, alone, lone in (('in_overlap_window_lag_on_B_gain_over_A', comp_a, comp_b),
                             ('in_overlap_window_lag_on_A_gain_over_B', comp_b, comp_a)):
        gain = [c for c in sorted(union - alone) if lo <= c <= hi]
        result[key]['composition'] = dict(complete_in_the_lagged_receiver_alone=sum(1 for c in gain if c in lone),
                                          needing_units_from_both=sum(1 for c in gain if c not in lone))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + '\n')
    print('MODEL, NOT A MEASUREMENT. Inter-receiver lag L is unmeasured; arrivals are an OPTIMISTIC desk floor.')
    r2 = readme_arrival_ms(2)
    print(f'Phase 2 arrives at T(c)+{T_MIN_MS/1000} s in the model (t_min) but T(c)+{r2[0]/1000}..{r2[1]/1000} s in the live-map '
          f'README: the floor is {(r2[0] - T_MIN_MS)/1000}-{(r2[1] - T_MIN_MS)/1000} s optimistic.')
    def thresholds(t_ms):
        return '; '.join(f'D={d}: ' + (f'L <= {(1000*d - t_ms)/1000:g} s' if 1000*d >= t_ms else 'never') for d in DEADLINES_S)
    print(f'The result reduces to L <= D - t_min (t_min = {T_MIN_MS/1000} s). A gain group whose phase 2 only the lagged receiver '
          f'holds is in time iff L <= D - t_min: {thresholds(T_MIN_MS)}. With the README phase-2 arrival instead: '
          f'best case ({r2[0]/1000} s) {thresholds(r2[0])}; worst case ({r2[1]/1000} s) {thresholds(r2[1])}.')
    print(f"A={dir_a.parent.parent.name}: {result['inputs'][0]['complete_groups']} complete groups; "
          f"B={dir_b.parent.parent.name}: {result['inputs'][1]['complete_groups']}; union {len(union)}")
    ow = result['overlap_window']
    print(f"overlap window: counters {ow['first_counter']}..{ow['last_counter']} ({ow['seconds']} s), complete groups {ow['complete_groups']}")
    for key, label in (('lag_on_B_gain_over_A', 'lag on B, gain over A (whole recordings)'),
                       ('lag_on_A_gain_over_B', 'lag on A, gain over B (whole recordings)'),
                       ('in_overlap_window_lag_on_B_gain_over_A', 'lag on B, gain over A, overlap window only'),
                       ('in_overlap_window_lag_on_A_gain_over_B', 'lag on A, gain over B, overlap window only')):
        t = result[key]
        print(f"{label}: {t['gain_groups']} gain groups {t['composition']}; latest phase held only by the lagged "
              f"receiver {t['latest_phase_held_only_by_the_lagged_receiver']}")
        print('   L(s)  ' + '  '.join(f'D={d}s in time' for d in DEADLINES_S))
        for r in t['rows']:
            print(f"   {r['lag_s']:>4}  " + '  '.join(
                f"{r[f'in_time_D{d}']['groups']:>4} ({100*(r[f'in_time_D{d}']['share'] or 0):5.1f}%)".rjust(13) for d in DEADLINES_S))
    print('wrote', out)


if __name__ == '__main__':
    main()
