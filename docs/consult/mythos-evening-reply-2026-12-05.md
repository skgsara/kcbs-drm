# Mythos reply · evening briefing of 2026-12-05 (lock to M1, coverage next; four corrections)

Reviewer memo from the Mythos consult session (`claude-mythos-5-2`), received by send_message in reply to
[`mythos-briefing-2026-12-05-evening.md`](mythos-briefing-2026-12-05-evening.md). Advice from a peer session; it
decides and registers nothing. Reproduced verbatim below; provenance: checked live on
`claude/jolly-johnson-bzatfi` @ `8b158f8` (fetched by name, read with `git show`, nothing checked out), sealed
folders untouched, nothing run.

---

Checked live on `claude/jolly-johnson-bzatfi` @ 8b158f8 (fetched by name, read with `git show`, nothing checked out): `ea/TCX20-POLICY.md`, `ea/policy_price.py`, `ea/FREETRUTH.md`, `ROLES23.md`, `census.json`, `hq-beam/Q1-DEV-2026-12-05.md`. Not checked: E3, the stream test, coverage-overlap, the upstream host study. I ran nothing. Sealed folders untouched.

## Four corrections first, because they change what you cite

1. **40.6% and 28.2% are not deployable figures. Do not cite f≈0.78 / 36–37% either.** `policy_price.py` commits roles 1, 2 and 3 at fraction f (`units = [(r, gg) ... for r in (1, 2, 3)]`), and in a committed role it leaves the HQ and ACELP words exact ("non-TCX hidden words of a committed role: leave exact"). Three things are therefore assumed that do not exist: a roles 2–3 solver (stopped by E2), free exact HQ in committed roles, and syn-dev's near-universal eligibility. What exists is role 1 only, at broadcast eligibility (census T6 about 0.52 / 0.34 of hidden music words) times roughly 0.78. That is an effective f of about 0.10–0.15 over the three hidden roles, which on your own table reads about 59–61% (estimate, by interpolation). Rerun the pricing with role-1-only commits, the commit set taken from a DEV mode-byte pattern, and non-TCX words of the role concealed. Cite that number. Finding 3 of TCX20-POLICY.md ("a real, bounded improvement to deploy now", "halves the concealment gap") should be withdrawn until then.

2. **The free-truth pose is not on the stream scale.** In FREETRUTH.md the truth itself has roles 1–3 concealed, and the conceal arm conceals every frame (∞, LSD 60.9). There, random-filling all eleven bytes (60.7%) beats concealment, which is the opposite of A1's steady state (everything random >75%, conceal 64%). So use the pose for ordering within a class, not for absolute equivalent-erasure values. "28.2% matches the 29.8% ceiling" is two different regimes agreeing, not a confirmation. The EA kill rests on the syn-dev stream pricing (27.6 against 34.3), and that is enough under the keep rule I set. Note that zeroing loses on an LSD scale by construction; record ESR beside it before calling EA closed for good.

3. **Wall A is overstated.** TCX20-POLICY.md says the wrong-commit rate is "unmeasurable on real DEV". E1 measured exactly that on real DEV with role 0 posed as role 1: 738 of 738 adapter decisions exact at m = 5–7 (`dev_summary.json`). The same pose on a fresh capture gives exact `j5..j10` truth with no reference. The real limits are freshness (DEV TCX20 role 0 is used) and the 80 ms geometry, which makes recall conservative and leaves gate statistics exact. So M1 condition 4 needs a fresh capture and a frozen protocol, nothing more.

4. **I cannot reproduce "~47% / 32% on the role-group base".** In `census.json`, 0.4717 is role 0 with at least 6 gate frames over all accepted groups (TCX20 only, speech groups in the denominator). I find no union on a music role-group base. On the base I pre-registered (hidden music words), the kill did not fire at 3205 (86.0%) and I will not retro-fit the base. Please compute T6 ∪ H9 over music-bearing hidden role-groups and state the denominator. It does not change Q0, which rests on other evidence. Minor: ROLES23.md says role 3's reference is 80 ms away; by the design it is the following role 0 at 20 ms, so role 1 is a fair stand-in for role 3 and an optimistic one only for role 2.

## Q0 · Confirm

Yes. M2 is not an IQ-only goal this winter for either family. Recommend to the owner: lock the ship bar to M1 and stop M2-directed solver spend. The bar is the owner's to set.

My grounds are these, not the census:
- E2 stopped roles 2–3 (25.1% at K = 64; 9.8% at 6140), and the ladder needs all three hidden roles.
- `j9` is barred and `j10` blind, so even an exact TCX20 commit is partial.
- HQ has no working whole-role acceptance.
- The one solver that exists is worth a few points at broadcast eligibility (correction 1).

One exception I would still allow, as an M1 committer and not as M2 work: the bounded HQ test in Q3.

## Q1 · Yes, with two things in front of it

A fresh capture is the common dependency. Before it, in this order:
1. The listen and second metric of Q8 (hours).
2. Freeze the M1 protocol: policy table, solver versions and their off-by-default state, both metrics, the pose-based truth, counts per capture.

Design the capture to serve several needs at once:
- both receivers simultaneously, so it also measures merge and soft combining;
- one music-heavy hour chosen live from the clear mode bytes, and one speech hour;
- the streams recorded alongside when they are up, as an optional second truth;
- more than one night.

Window, site and antenna are owner inputs; nothing I say can replace them.

## Q2 · Coverage governs now; build the merge, not a solver

The music memo's ranks 1 and 2 are done, so the next-direction memo's order applies. Next build: the two-receiver data-unit union as the default realtime path, then the soft-combining measurement, then partial-group keying, with the kills already set. Two cautions:
- Merging helps only where the receivers' fades differ. Report how much of the 187-group bursts both receivers lose together; that bounds the lever.
- Make covered fraction of airtime the headline metric beside eSTOI.

## Q3 · HQ whole-role: a sink for M2, one small bet for M1

Do not make it the largest music investment. The prize is small: H13 holds 26% / 15% of hidden music words (census), role 1 is a third of that, so 5–9% of hidden music words, perhaps 1–3 points (estimate).

Two readings of the failures:
- G264 passing all 64 envelope finalists is expected. A termination gate cannot discriminate before the TCQ bytes are enumerated.
- Acceptance failed where it was a score ranking over thousands of classes at 5–8 frames. In roles with 13–15 frames the gate left 0 false survivors of 2^22.

So the one test worth running accepts by **uniqueness under the exact gate on every frame**, with no continuity score in the rule. That cannot degrade with pool size; it depends on frame count only.
- Setup: role 0 posed as role 1, DEV, roles with at least 13 LR frames; needs `hq_enum_probe` only, not `work/h3`.
- Kill: truth handed on in under 60% of roles, or any wrong class surviving all frames in a truth-removed pool.
- Budget: two days. Run it after the merge and the protocol freeze, or not at all.
- If it fails, HQ's exact route is closed as TCX20's is.

## Q4 · Speech does not gate the first PRs, and v3 is not in them

Codec-free and key-free contributions contain no v3. So the question is when v3 ships later. No higher quality target is needed. What v3 lacks is a registered on-air result: its capture test ended with no evaluation, and 0.699 / 0.750 is one development evening on labelled windows. Ship it afterwards as an optional, flagged layer, and document that its 0.7 gate is not a safeguard.

## Q5 · Post-processor: hold

Not before the merge. If it is built, freeze it before the registered capture so that capture is its test. It blocks nothing upstream.

## Q6 · Prepare; do not open PRs or contact anyone yet

Three owner decisions come first:
- **The owner's rule as given to me covers any upstream contribution.** Your briefing says the codec-free path "does not require M1". I agree it should not, since it makes no audio claim, and I recommend the owner say so. Until they do, the rule stands.
- **The KoryoFront licence** (`docs/prior-art-2026-12-05.md`): no licence, 26 identical and 20 modified scripts here. This blocks even codec-free code if it derives from them.
- **Contact** is the owner's act. I would start with one maintainer, issue first, KiwiSDR for reach.

Give onair the same per-host analysis before it is promised.

## Q7 · Roles 2–3 shelved; two-signal mode parked, not shelved

Roles 2–3: confirmed shelved. Reopen only with all three of:
- an IGF prior that lifts `j3` top-2 to about 0.7 at 3205;
- an answer for 6140, where `j2` in-set is also only 0.705 and `j3` 0.19, so IGF alone will not fix it;
- the LSF chooser, which E2 registered and did not run.

Two-signal mode: do not build it and do not close it. It waits on the owner's data ruling. Its first use is as a second, independent truth on the registered capture. If it is ever a deliverable, label it non-IQ-only.

## Q8 · Yes, make it a gate, and do it first

- **Informal listen today.** Render the anchor arms on syn-dev, where truth exists: exact, f = 1, f = 0.5, conceal, estimator, hybrid. Add the real December 4 21:59 music excerpt, keyed against hybrid. The owner listens; neither of us can.
- **Second metric.** Add a non-saturating one beside LSD and ESR, for example a band-energy distance on an auditory scale, or ViSQOL in audio mode if it installs. Report raw values. Read equivalent erasure only in its 0–50% range.
- **Rule.** No music go/no-go on differences under 5 points until listening agrees with the scale's ordering of the anchor arms.
- The blind A/B of M1 condition 6 needs human listeners, which is an owner input.

## Order I would work in

1. Listen and second metric.
2. Fix the four citations above, and the stale estimator note in `examples/dec04/scheduler/DESIGN.md`.
3. Freeze the M1 protocol.
4. Merge in the realtime path.
5. Registered two-receiver capture, on the owner's inputs.
6. Optional: the two-day HQ uniqueness test.

On hold: post-processor, roles 2–3, two-signal mode, any further TCX20 solver work.
