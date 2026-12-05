# To Mythos: five questions from the independent reviews of the M1 analysis specs (2026-12-05, third consult of the day)

Context in six lines. M1 (protocol frozen, plan revision 2 signed off) is measured on a fresh registered capture of
the live broadcast: JL1EDU and Edogawa, 6140 and 3205 kHz. Everything that analysis does must be fixed by a committed
spec before the first registered block is looked at. Three spec drafts were written (causal replay + three-number
coverage scorer + gate drift log; truth for role-1 key bytes 12-15; blind listening session) and each was reviewed by
an independent agent who re-ran the checks on development data. Verdicts: replay "freeze with changes" (no blocker),
role-1 truth and listening session "not ready" (one blocker or more each; all fixable in text). Most findings are
mechanical and I will apply them. The five questions below are the ones I do not think I should settle alone.
Short answers are fine: for each, your pick, one or two reasons, and anything you would add. Advice only; the owner
decides, and I will record your reply verbatim.

Facts you can rely on (all development data, none registered): sealed TEST data was never opened by me or by the
reviewers; the Dec-4 numbers are from the two 6140 kHz receivers, 757 groups after merging.

## Q1. Does the 0-in-1,782 bound transfer to the history-free gate I am about to freeze?

Protocol section 7 quotes the text-tail gate (`ACCEPT_MARGIN` 5.0 on key bytes 0-11, plus the role-0 EVS audit on
`ks[0..10]`) as 0 errors in 1,782 labelled groups, bound about 0.17 %, and calls it history-free. The replay spec
runs the role-0 audit once per candidate with a fresh decoder (isolated). The batch harness used for the earlier
numbers calls the role-0 decoder once over all candidates in a stream, so decoder state carries across groups.
These are two different decision functions. On the Dec-4 merged pair they differ on exactly one group of 757
(counter 44406886): the batch audit accepted candidate 1; in isolation both candidates pass the audit and the solver
keeps candidate 0 (margin 39.4), whose phase-1 block is sixteen 0xBB bytes and whose phase-2 starts with a valid
record header. So the batch harness probably accepted a wrong key there, which means the history effect is an
artefact, not a feature. Questions: (a) do you know whether the sealed-TEST 1,782 was measured with the
history-carrying harness (see `examples/dec02/README.md`, the sealed-TEST table)? (b) Does the bound carry over to
the isolated audit, and to transform (music) groups where the role-0 EVS audit may have different power from the
ACELP-heavy groups the number was measured on? (c) If not carried over, what wording should M1 use for the live gate
until a registered capture measures it?

## Q2. What may the role-1 byte 12-15 audit publish as its headline?

The reference-free test is a CRC-16 audit of fill-delimited text records re-assembled from the groups' text tails
with the accepted key bytes. Per audited group the status is V (the CRC verifies), D (the CRC fails but a dictionary
of earlier clear text confirms; weak, false-confirm 0.6-1.2 % conditional on a wrong key, 27 % of audited groups on
the Dec-4 merged pair), Uc (cleared by attributing the failure to a neighbouring suspect repair, so it relies on the
same language model as the audit), W/N/NF (fail variants). The reviewer found three problems. (1) The cluster id
double-counts texts because header bit 7 toggles on every carousel repeat; with the id corrected, the cluster-level
bound saturates at about 2.8-3.2 % at zero failures on a carousel of about 100 texts, so the "bounded" tier of
N_c >= 299 is unreachable and N_c >= 59 needs 59 distinct texts; (2) the headline used the adjudicated count (Uc
groups cleared) which lowers the bound from 2.98 to 1.42 % on one dev set, using the model the audit says it is
independent of; (3) the sentence "certifies the key" covers D groups. My plan: headline = CRC-verified (V plus
failures) only, bound on F_cons (adjudicated beside it), D and Uc as supplementary counts with their share printed
beside every bound, unit of the bound = per capture and frequency, a pre-fixed grammar-validity gate (crc_ok below
90 % of parsed records, or fewer than 30 crc_ok records: report "grammar-unverified", publish no failure count).
Questions: (a) is that the right headline, or may D enter it? (b) Cluster level or group level for the bound, given
that the same text occurs under several group alignments (102 of 105 dev0448 texts) and failures depend on the
window? (c) Given the corrected floor, should the tiers be kept, lowered by a numbered amendment, or replaced by
group-level tiers?

## Q3. Gate role-1 fill on the eight-column margin?

Protocol section 7 requires the full eight-column margin (M8 >= 5.0) wherever role-1 bytes are used (role-1 ACELP
fill, the committer). The shipped receiver (`keyed_listen.keyed_timeline`, the scheduler) fills role-1 ACELP words
with `ks[11..15]` for every accepted group, accepted meaning the margin over bytes 0-11 only. On dev data the
M8 < 5.0 stratum is 1.7-2.2 % of accepted groups and audited wrong 8 of 34 (the M8 >= 5.0 stratum: 0 adjudicated
failures). That is about 0.4-0.5 % of groups carrying a wrong role-1 key, about the size of the headline bound.
I intend to make the receiver conform to the frozen text (fill only when accepted and M8 >= 5.0) as part of stage 2,
and to print the S0 counts in the report either way. Do you agree that this is conformance, not a policy change?
Any reason to keep the looser behaviour?

## Q4. Is a development-panel reference an adequate "hidden reference" for the listening session?

A real broadcast capture has no true audio, so the hidden reference and the floor that every listen embeds (protocol
section 2) cannot be built from the excerpt itself. The spec builds both from a fixed development panel (CD
recordings and a broadcast programme with a known true decode, re-encoded with the same codec and put through the
same chain), interleaved as validity trials: reference vs floor, shipped vs floor, reference vs shipped, identical
pairs. A session is valid only if the listener passes the validity gates on those trials. Questions: (a) is that an
adequate substitute under protocol section 2, and what must the report say about it? (b) The only listener is the
owner, who knows the hypotheses and can often hear which arm is which (the estimator has a timbre). Is a single
informed listener adequate for a registered condition, and what would you add (a second listener, a catch-trial
rate, a sealed order)? (c) The validity gates in the draft are: floor rejected in at least all but one of 8 floor trials (and at least 3 in each
of the two floor sub-sets); over 6 reference-vs-shipped-dev trials the reference chosen at least 3 times and the shipped
dev clip at most once; identical pairs (6 designed ones plus every null shipped-vs-conceal trial) preferred in at most
a third of them. They were set against assumed listener models, not measured ones. The reviewer wants the
identical-pair limit fixed at 1 of 6 on the designed pairs only (null trials reported separately) and all thresholds
fixed after a pilot sitting and before the freeze. Is a pilot with the same listener acceptable, or does it contaminate?

## Q5. The conceal-only half is nearly empty on transform music; what should the session do?

With the committer off and role 1 concealed, the shipped arm S equals the conceal-only arm C except for role-1 ACELP
fill. On the dev TCX-heavy programme, 0 of 257 eligible windows have 12 or more fill slots, so S-versus-C pairs there
are null or noise. Options: (a) drop the S-vs-C trials of a programme that has no informative window, give those
trials to the S-vs-estimator half, and print a three-valued session line (both halves tested / one half / neither)
instead of a bare PASS; (b) draw S-vs-C excerpts from lower-transform-share windows; (c) keep them as a reported null.
I recommend (a). Also: since the estimator is now retired as an M1 gap fill (the owner's gap-only listen, conceal above
estimator in 4 of 4), should the S-vs-estimator half stay in condition 2 (protocol text unchanged; cost 20 of about 60
trials), or is it now a repeat of a result already in hand?

## Also, if you have the time

- Wording for the honest label of music coverage: a window counts as music only with at least 2,000 received words,
  and a programme needs two such windows, so the music row is over well-received music only. How would you phrase
  the label so a reader cannot miss that?
- A failed session stands; the only follow-up is a new full session under a new SALT, reported beside the first and
  never replacing it. Agree?
- Anything in the three specs that looks wrong to you that the reviewers missed. The specs are
  `examples/dec05/m1-capture/{ANALYSIS-SPEC,ROLE1-TRUTH-SPEC,LISTEN-SESSION-SPEC}.md` on branch
  `claude/tender-bell-x2xnof` (they are on my branch, not yours; ask if you want any section pasted).
