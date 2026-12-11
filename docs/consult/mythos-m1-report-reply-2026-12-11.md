# Mythos reply: M1 standing, RR1, label and the 63 s gap (2026-12-11)

Verbatim reply from the Mythos consult session (`session_01Afh4hZYYrQWLfNb49XQxSu`), to
[`mythos-briefing-2026-12-11-m1-report.md`](mythos-briefing-2026-12-11-m1-report.md). Advice from a peer session;
decides nothing, the owner decides. Recorded as data. Mythos did not read the repository; it worked from the inline
briefing only. The relay escaped `>` as `&gt;` in three places; restored here.

```text
ADVISER ANSWER: M1 standing (plain text, advice only; nothing edited or pushed)

SUMMARY: Record "M1 not met: 5 of 6 conditions met; condition 2 E half met, C half NOT_MEASURED". Do not call it "met with an exception". Keep the policy row frozen for this registration, print RR1, and make the fix a prospective amendment tested on a fresh registration. Qualify "exact" in the label and print the observed audit numbers. Let the session stand and save the follow-up.

Q1. Recording M1
- (a) is not defensible as "met". A-3 pre-defined NOT_MEASURED as a reporting outcome; it did not define NOT_MEASURED as satisfying condition 2. M1 is "six conditions hold", and "never worse than conceal-only" was neither shown nor refuted. "Tie = pass" covers listened ties, not unlistened comparisons. Calling it met converts a missing measurement into a pass after seeing the data.
- Recommended wording: "M1 not met. Conditions 1, 3, 4, 5, 6 met [with the caveats below]; condition 2: E half met (20/20), C half NOT_MEASURED (0 informative of 20; arms differ only on ACELP words inside music: 0, 0, 1, 26, 30, 35 fill slots per programme)." This is option (b) in substance, stated as a near-miss with its cause.
- (c) is legitimate only as a prospective amendment, not as a re-reading of this capture. Its logic is sound: if shipped and conceal-only are bit-identical on music, "never worse" holds by construction, which is stronger than any listening result. But it needs (i) a live-computable definition of "inside music" (e.g. from role-0 codec modes of neighbours), frozen before use; (ii) a fresh registered capture; (iii) the E half re-listened or an explicit pre-stated argument that the listened arm changed by at most N slots per programme.
- Alternative (d): keep the policy and make the C half measurable with a pre-registered enriched design: excerpts chosen where the arms differ, pooled across programmes rather than per programme. First count, without listening, whether any window in existing data reaches 12 differing slots. If none does, (d) is dead and (c) is the only route.
- Mis-framing: "more nights cannot make it measurable" is true of the current excerpt rule, not of the question. 11 of 17 programmes were never listened, and selection was not enriched. Say "unmeasurable under the frozen excerpt rule".
- My preference is (c). With 0-35 slots per programme the benefit of fill in music is as unmeasurable as its harm, and fill is the component the audit failed to support. You give up almost nothing and gain a claim that is true by identity. Solved roles 2-3 must be turned off inside music too, or the identity fails.

Q2. RR1
- For this registration: keep the row unchanged. The listened shipped arm played fill; changing the policy now would make the registered result describe a policy that no longer exists. Print RR1 for both frequencies and do not describe role-1 fill as "supported" anywhere.
- Going forward, in order of preference: (1) fill and solved slots off inside music (the Q1 amendment); (2) outside music, restrict fill to CRC-verified groups, but only if the record CRC is available before the 4 s playout deadline. That needs checking; I would expect it often is not, and 30-37 % of groups are never CRC-checked. (3) Do not blocklist the 4 texts: that is fitting the gate to the failures.
- The C-half link cuts one way: the only slots where shipped can be worse than conceal-only are the slots RR1 says are not supported. That is the strongest argument for (1).

Q3. Label and byte 0
- "One word in four is exact", unconditional, is now contradicted by your own evidence and cannot stand.
- "Exact wherever the accepted key is right" is necessary but not sufficient on its own: it is true by definition and tells the listener nothing about how often the key is right. Print the observed numbers beside it.
- The amendment forbids claiming a bound for the live gate; it does not forbid reporting what this registered capture observed. Withholding it would be the less honest choice. Suggested: "One word in four is exact when the group key is right. In this capture, of CRC-checked accepted groups, 48/5,095 (3205) and 72/8,108 (6140) failed the full-key check, all within 4 carousel texts; 30-37 % of accepted groups could not be checked. In a subset of failures the error is very probably in a role-0 key byte (8 of 12 and 10 of 17 localised cases; roughly 0.12-0.16 % of checked groups), so a small number of accepted groups had at least one wrong role-0 word. No error bound is claimed for the live gate."
- Label the localisation as exploratory (language-model-assisted, post hoc) and as a floor: unlocalised failures could also be role-0 bytes.
- Lead with conservative counts and the cluster-level bound. Failures sit in 4 texts, so the binomial 1.20 % / 1.08 % is anticonservative; 3.97 % over 228 texts is the honest figure and it exceeds 2 %. Give the 6140 cluster-level bound too.
- The two frequencies carry the same texts and the same repair signature. They are one cluster seen twice, not two independent confirmations.
- Consequence for condition 6: the isolated role-0 audit passed groups that the CRC shows were wrong. State that as a known false-negative of that audit rather than reporting the audit as clean.

Q4. 63 s gap
- Let the session stand with the deviation recorded, and drop any replication claim: report 20 excerpts, 20/20, one sitting-equivalent. Do not cite "same result in each sitting" as independent confirmation.
- Do not spend the single follow-up on this. It can only re-test a 20/20 result that is very unlikely to flip, and you will want it for the amended policy. If the >= 1 h gap was written as a validity gate rather than a procedure requirement, the session is INVALID by its own rule and you must say so; check the frozen text.

Q5. What a careful reviewer would add
- Listening scope: 6 of 17 programmes, all from night 1, block 1. Condition 5's breadth (2 nights, TCX-heavy and HQ-heavy) applies to the truth set, not to what was listened. Say which frequency and which programme types were heard; do not generalise the E result to night 2 or to HQ-heavy unless one was among the six.
- One informed listener: 20/20 shows the difference is audible in the expected direction to an unblinded owner. State whether the S position was hidden per trial.
- Headline airtime figure is missing. From your numbers, exact words are about 0.2536 x 0.8871 / 4 = 5.6 % of airtime words on 3205 and 0.36 x 0.8947 / 4 = 8.1 % on 6140. "One in four" without this beside it overstates what a listener gets.
- Two receivers merged: a live receiver has one antenna. Report single-receiver received|airtime, or label the merged figure as an upper bound for the shipped product.
- "Late groups 0": say whether that was measured live or in offline replay.
- Condition 4 is met vacuously (0 commits). Say "vacuous".
- F3 drift: M8 >= 5.0 was tuned on a differently shaped margin distribution. All bounds are for this capture only.
- CRC-checked groups are probably not a random sample of accepted groups (checkable needs a complete record). Bounds apply to checked groups only.
- Solved roles 2-3 inside music: report their wrong rate from the role-0-as-hidden truth, restricted to music windows. It is the other half of the "can be worse than C" slots and is absent from the summary.
- Adjudicated failure counts are post hoc; keep them secondary.
```
