# Gap-only blind listen: result (owner, 2026-12-05)

Kit, plan and rules: [`GAPONLY-PLAN.md`](GAPONLY-PLAN.md), sheet [`GAPONLY.md`](GAPONLY.md). One listener (the owner), four
excerpts, 20 clips; the answer key was opened only after the rankings were written down. Scored with
`gaponly_listen.py score` (output kept in [`gaponly_results.json`](gaponly_results.json)). No audio is in the repository.

## What the owner answered (verbatim, `=` is a tie)

```
E1-n4b = E1-zx3 > E1-vpb > E1-vs7 > E1-ujs
E2-836 = E2-gcn > E2-xuw > E2-ute > E2-2hz
E3-6kn = E3-32s > E3-wjj > E3-78s > E3-7hy
E4-tx5 = E4-unj > E4-udc > E4-dc5 > E4-ufk
```

The optional "first clearly bad step" lines were not given.

## The key, after the rankings

| excerpt | source | tied top | CONCEAL (shipped) | ESTIMATOR | FLOOR (broken) |
|---|---|---|---|---|---|
| E1 | nov27-programme (broadcast; in-selection for the estimator) | REF `zx3` = NEAR `n4b` | `vpb` (3rd) | `vs7` (4th) | `ujs` (last) |
| E2 | wangjaesan-02-seashore | REF `836` = NEAR `gcn` | `xuw` (3rd) | `ute` (4th) | `2hz` (last) |
| E3 | wjs-01-happy-country | REF `6kn` = NEAR `32s` | `wjj` (3rd) | `78s` (4th) | `7hy` (last) |
| E4 | wjs-07-wellside | REF `tx5` = NEAR `unj` | `udc` (3rd) | `dc5` (4th) | `ufk` (last) |

## Reading (the plan's rule, section 8; the owner decides)

- **Validity:** all four excerpts valid. The broken clip was strictly last in every excerpt, and the exact reference was tied for
  first (no clip above it) in every excerpt, so no excerpt is discarded.
- **Decision rule:** concealment was ranked strictly above the estimator in **4 of 4** excerpts and the estimator was never ranked above
  it. By the rule written before the listen this is **RETIRE as an M1 gap fill** (the estimator stays in the repository as research code,
  off by default as before). The E1 discount (an estimator win on the in-selection excerpt would not count toward a restore) did not
  matter: concealment also won all three held-out excerpts.
- **Fine end:** the exact reference and the 12 %-lost-frames clip were tied in all four excerpts, as in the November re-listen. The
  listen cannot separate those, so M1 does not rest anything on differences that small (protocol section 2).
- **Metrics against the ear (gap stretches only):** LSD and the second metric (MBLSD) rank the estimator better than concealment in
  4 of 4 excerpts (LSD about 10 to 12 for the estimator against 45 to 48 for concealment; MBLSD about 10 to 13 against 50 to 52), the
  opposite of the ear in 4 of 4. That is the third listen in which the metrics rank these fallbacks opposite to the ear, now on real
  programme music. They stay out of the decision for fallback arms, as protocol section 2 already says.

## What this does and does not show

- One listener, four excerpts. Only E1 is broadcast material (and it is in-selection); E2 to E4 are CD recordings re-encoded with the
  same codec. The context outside the stretches was exact and the post-gap decoder transient was cut, both of which favour
  concealment. RETIRE therefore means retired under these conditions, not under the deployed role-0-only context.
- Any restoration would need a second listener and the transient-inclusive, role-0-only context first (plan section 8). Nothing in
  this result asks for that.
- Nothing here tests keying, coverage or the committer.
- No frozen text was changed by this result: the M1 protocol already ships the estimator off. Whether to word section 4 of the protocol
  as retired rather than pending is the owner's call.
