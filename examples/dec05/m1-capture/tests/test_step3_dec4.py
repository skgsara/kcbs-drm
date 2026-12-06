"""Step 3, receiver_m8.py on the Dec-4 merged pair (ANALYSIS-SPEC T21 and LISTEN-SESSION-SPEC B13 with real margin8).

The 552 complete groups of the Dec-4 merged pair (jl1edu 22:00:59 + edo 22:07:57, work/reflabel/keyed, the transports of ANALYSIS-SPEC 6.9) with the
keys, margins and accepted flags of the fixture results/spec-evidence/role1/keys_dec4merged.csv (the replay's rule-LA output,
506 accepted: 495 M8HI, 11 M8LO, no idle group; ANALYSIS-SPEC 3.10, LISTEN-SESSION-SPEC 2.4). The pinned scheduler runs here
without solver output (EXACT and FILL slots only), which numpy 1 and numpy 2 both run; the expected number of removed fill slots is
counted from the clear mode bytes, not from the wrapper. Skips with a reason when the Dec-4 transports are not restored.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3_support as S  # noqa: E402

import receiver_m8 as rm  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------
def test_B13_dec4_merged_pair_real_margins_11_of_506_groups_lose_their_role1_fill():
    import step2_support as S2
    why = S2.dev_data_missing()
    if why:
        pytest.skip(why)
    import csv
    from frame_policy import Config
    from keyed_listen import keyed_timeline, words
    store = S2.merged_store()
    counters = np.array(sorted(store.complete_groups()), np.int64)
    with open(S.FIX_ROLE1 / 'keys_dec4merged.csv', newline='') as f:
        fx = {int(r['counter']): r for r in csv.DictReader(f)}
    assert counters.tolist() == sorted(fx) and len(counters) == 552
    du = np.stack([S2.du3_of(store, int(c)) for c in counters])
    ks = np.array([list(bytes.fromhex(fx[int(c)]['ks_hex'])) for c in counters], np.uint8)
    acc = np.array([fx[int(c)]['accepted'] == '1' for c in counters])
    present = np.ones((len(counters), 3), bool)
    first, frames0, keep0, kind = keyed_timeline(counters, du, present, ks, acc, 'fill')
    K = dict(rep={}, counters=counters, du=du, present=present, ks16=ks, accepted=acc, first=first, frames0=frames0, keep0=keep0, kind=kind)
    frames, keep, rows = S.sched().schedule(K, Config(gate='v3'))                   # no solver output: EXACT and FILL only
    m8 = np.array([np.float32(float(fx[int(c)]['margin8'])) for c in counters], np.float32)
    facts = rm.GroupFacts(counters, acc, m8, choice=[int(fx[int(c)]['choice']) for c in counters],
                          margin5=np.array([np.float32(float(fx[int(c)]['margin5'])) for c in counters], np.float32))
    out = rm.wrap_schedule(frames, keep, rows, facts)
    sw = rm.schedule_wrapped(K, Config(gate='v3'), facts)                               # the one-call form, no solver output
    assert sw.keep.tobytes() == out.keep.tobytes() and sw.frames.tobytes() == out.frames.tobytes() and sw.report == out.report
    rep = out.report
    assert (rep['S1_m8hi'], rep['S1_idle'], rep['S1_m8lo']) == (495, 0, 11)             # the counts of the specs
    assert rep['m8lo_removed_solved'] == {2: 0, 3: 0}
    # independent count: role-1 slots of the 11 M8LO groups whose clear mode byte is 0x50..0x9F (frame_policy ACELP and INACTIVE)
    lo = set(rep['m8lo_counters'])
    exp_fill = 0
    for i, c in enumerate(counters.tolist()):
        if c in lo:
            modes, _ = words(du[i])
            exp_fill += int(sum(1 for s in range(60) if s % 4 == 1 and 0x50 <= int(modes[s]) < 0xa0))
    assert exp_fill > 0 and rep['m8lo_removed_fill'] == exp_fill == rep['fill_m8lo']
    # fill_m8lo is what the ungated receiver filled, so a second pass (nothing left to remove) reports the same count
    again = rm.wrap_schedule(out.frames, out.keep, out.rows, facts)
    assert again.report['m8lo_removed_fill'] == 0 and again.report['fill_m8lo'] == exp_fill
    assert int(keep.sum() - out.keep.sum()) == exp_fill
    # the 11 groups keep their 15 exact role-0 words each
    for c in lo:
        base = (c - first) * 60                         # the timeline runs from the first to the last counter, gaps included
        assert int(out.keep[base:base + 60].sum()) == 15
        notrole0 = np.arange(base, base + 60)[(np.arange(60) % 4) != 0]
        assert not out.keep[notrole0].any() and not out.frames[notrole0].any()      # no byte of ks[11..15] stays in the group
    other = np.array([(first + n // 60) not in lo for n in range(len(keep))])
    assert out.keep[other].tobytes() == keep[other].tobytes() and out.frames[other].tobytes() == frames[other].tobytes()


