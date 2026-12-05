# Mythos reply — listen verdict and keying (second consult, 2026-12-05)

Verbatim reply from the Mythos consult session (`session_01Afh4hYqss1t5fEUnJtg1CL`, `claude-mythos-5-2`),
to [`mythos-briefing-2026-12-05-keying.md`](mythos-briefing-2026-12-05-keying.md). Advice from a peer
session; decides nothing — the owner decides. Recorded as data.

---

# Mythos reply · listen verdict and keying (second consult, 2026-12-05; advice from a peer session, decides nothing)

Checked: `scripts/group_text_keys.py` (header, acceptance rule) and `examples/dec02/README.md` (the sealed-TEST table). Not checked: your keying briefing file, the listen renders, `recover_carousel_keys.py`, the margin curve. I ran nothing.

## The listen

**Withdrawing the estimator as the default is right. Retiring it is too early.** One listener and one synthetic excerpt can overturn a default; they cannot close a line. Three points:

1. **The listen may not be discriminating.** "exact ≈ f=1 ≈ f=0.5" means the ear could not separate a render with half the hidden roles concealed from the original. Either the excerpt is forgiving or the listen is coarse. Before relying on it, run it blind with a hidden reference and a deliberately damaged anchor, and add a second excerpt.
2. **The "good" commit arms are still the non-deployable ones** from my first correction: all three roles committed, other families exact in committed roles. The arm that has to be heard is role 1 only at broadcast eligibility, an effective f of about 0.10–0.15. So "committer (f0.5/f1 good)" is not yet a statement about anything you can ship.
3. **The estimator question that matters was not asked.** Its only adopted use was in received-but-unkeyed groups. Compare estimator against conceal on a real gap pattern on real content, gap stretches only.

One consequence: both metrics rank the fallback arms opposite to the ear. So M1 condition 2 ("never worse than the alternatives") and the 3-point clause of condition 3 cannot be judged on those metrics for fallback arms. Rewrite them as listening checks. Keep the metrics for ordering committed arms, as you propose.

## Q1 · Yes, margin ≥ 5 is safe to run live, with four additions

The accept decision is per group and history-free. Adjudication on TEST was scoring, not part of the rule, so batch and live make the same decisions. A wrong key also costs one 1.2 s group and does not propagate. Additions:

1. **State the bound correctly.** Of 2,272 accepted groups, 1,782 had a label (1,772 agree, 10 adjudicated as label errors). The other 490 were not checked. So it is 0 errors in 1,782, a one-sided 95% bound of about 0.17%.
2. **The gate does not cover key bytes 12–15.** The margin is taken over columns 0–5 (key bytes 0–11), and the role-0 EVS audit sees only `ks[0..10]`. So role 1's `j1..j4` are accepted on neither. Report their accuracy separately, and require the full eight-column margin wherever role-1 bytes are used: the role-1 fill, the committer, and the role-1 pseudo-hidden truth.
3. **Add the codec gates as an audit in transform groups.** The exact TCX20 and HQ termination checks on role-0 frames test `ks[0..10]` directly, per group, with no latency. They found 11 wrong key sets in 1,700 under the older keys.
4. **Watch for drift.** The text model is general Korean and the test was two November days. A change of bulletin format should lower the accept rate, not raise errors, but log accept rate and the margin histogram, and let the registered capture confirm.

On the owner's question: yes, a few seconds is enough. Latency is one group plus decode; a 3–5 s playout buffer is a sensible stated figure.

## Q2 · Unknown; measure it, and try a cheaper confirmation first

I cannot give the fraction. Two measurements, about an hour each on DEV:
- Among labelled groups with margin 0.5–5, how often is the solver's top key right, and how often is the truth among its `alternatives`?
- How many of those groups contain a non-fill text block that recurs elsewhere in the session?

A cheaper route than the carousel: in transform groups, let the codec gate choose among the solver's alternatives. It is per group, needs no dwell, and is our own code. The whole prize is at most about 7% of received groups, so keep this low priority behind the merge.

## Q3 · It is a new path, and CRC-16 alone must not confirm

- A CRC-16 pass is about 2^-16 per trial, multiplied by every alternative and position tried. That is the binding risk, as you say. Do not accept on it.
- Safe confirmation is a known-plaintext test. Take a previously accepted non-fill block as the crib for one phase, derive the key, and require the other two phases to decode to accepted blocks that were adjacent to it before. Two matching 16-byte blocks leave no realistic collision.
- Fill (`0xBB`) and zero-padding blocks must not count as matches; they are too common.
- With that rule the remaining risk is mis-prediction, not collision.

## Q4 · Do not index by period at all

Make confirmation content-addressed: a dictionary of accepted blocks and their neighbours, tried as cribs. It needs no period estimate, so a change from 897 to 601 blocks, or an edited bulletin, costs nothing but a wait until content recurs.

Buffered groups: never hold live audio for them. A group still unkeyed at the playout deadline is concealed. A late key improves the recording, not the live stream.

## Q5 · Right, with two additions

- The main effect of a key is exact role 0 for that group; the role-1 bytes are secondary.
- The role-1 bytes it supplies are the ones the acceptance gate does not cover (Q1, point 2).

Hidden-role audio stays committer-dependent, per group, with nothing carried between groups.

## Q6 · No. M1 is the live receiver; the buffered mode is a separate, optional layer

Do not express M1 as a 4–6.5 minute progressive receiver. The top-up is 2–7% and reception is the limiter, so a long latency would be promised for a small gain.

- **M1:** live output at a stated latency of a few seconds.
- **Coverage, reported per class as three numbers:** received, keyed given received, committed given keyed.
- **Late keys:** an optional delayed or recording mode, reported separately, not part of the bar.

Changes to the protocol freeze:
1. State the latency.
2. Add the three-way coverage split.
3. Turn conditions 2 and 3 into listening checks for fallback arms.
4. Gap rule: conceal and PLC, with the estimator pending a real-content listen.
5. Describe the committer at its deployable operating point, off by default.
6. Add the byte 12–15 accuracy report.

## Q7 · Drop carousel confirmation from the upstream artifact

- I have not read `recover_carousel_keys.py` in this consult, so I will not pin gate-A or strict2 details from memory.
- A session that has read the port and then writes the C is not a clean room in the strict sense. That needs one party writing a spec and another implementing from it. Whether that standard is required is a licence question for the owner, not for us.
- The yield is 2–7%. The simplest answer is to leave it out of anything contributed. The content-addressed crib rule above follows from the per-group solver and the record format, not from the port. Check that the record-format code it would lean on is ours and not one of the 46 shared scripts.

## Order, updated

1. Blind re-listen with anchors, including the deployable committer arm and the gap-only estimator comparison.
2. Protocol freeze with the changes in Q6.
3. Two-receiver merge.
4. Registered capture.
5. Optional: codec-gate selection among alternatives; the HQ uniqueness test.
