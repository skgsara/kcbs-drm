# Independent review of the start_block.sh block records (stage 2, 2026-12-06)

Reviewed: the edit of `examples/dec05/m1-capture/start_block.sh` that writes `OUTDIR/start_end.txt` and appends
`block_id,start_utc,end_utc` to `results/session/recorded-blocks.txt` at block start (ANALYSIS-SPEC 1.6 item 6, 4.9
item 0). Reviewer: a fresh read-only agent working in sandbox trees with a stubbed `record_loop_grid.sh`, never against
a receiver. Verdict: **accept with changes**, no blocker. Original behaviour unchanged (twelve differential scenarios,
same return codes and stderr; the loop invocation and the loop script sha256 c0420a43 untouched).

| finding | disposition |
|---|---|
| M1 (major): the new refusals fired after the wait, so a stale `start_end.txt`, a conflicting registry line or an unwritable registry cost the night | fixed: read-only `records_ok` runs before the wait and again at launch; an unwritable registry is refused before the wait; writes stay at launch |
| m1: tests did not pin write-before-launch, the stale-file refusal, an offset START | fixed: the stub records the state at launch (4 of 4 loops saw the records); new tests for the stale file, the conflicting registry line and the unwritable location (each must return in under 10 s with START 25 s ahead), and an offset START recorded in UTC |
| m2: a registry refusal after the start_end write left a stale file | closed by the M1 ordering |
| m3: a hand-edited registry without a final newline got the next line glued on | fixed: a newline is added first; test added |
| m4: test skip window missed 00:00:00-00:00:59 | fixed |
| m5: `waiters()` matches `start_session*.sh` only, so two `start_block.sh` waiters for one OUTDIR both arm (pre-existing) | not changed (behaviour change of the registered starter; the records are idempotent so a second waiter does no extra harm). Operator rule: arm one waiter per block |
| m6: no pre-wait check that the loop script, its sha256 and the recorder python exist (pre-existing) | not changed; the watcher (`watch.sh`) reports a silent site; the operator checks the recorder environment before arming |

After the fix: 12 tests pass; four mutants of the new code (pre-wait check removed, registry never appended, append after
the loops, stale-file refusal not exiting) are each caught.

## Spec issues raised (for ANALYSIS-SPEC 1.6 and 4.9; to be settled in the freeze commit, none changes a number)

1. 1.6 says B0 is the START argument "verbatim" (and `start_end_sha256` "START and END as given"). The script accepts
   compact, ISO and offset forms and writes the UTC start normalised: B0 = START normalised to UTC
   `YYYY-MM-DDTHH:MM:SSZ`, equal to the `start_utc` line of `start_end.txt`.
2. `end_utc` is START's UTC date plus END (HH:MM). The spec should say "UTC date".
3. `start_end.txt` holds the nominal END only; the loop stops about 10 s before END (contract C-12) and can end earlier
   after dropouts, and a late launch time is only in the loop logs.
4. A registry line for a block that launched but recorded no cell blocks `session_manifest.py` (refusal R10). The spec
   does not say whether a manifest with no cells is allowed or how a registry line is retired (a committed removal
   with its reason).
5. The registry line carries no OUTDIR; the same block_id with two OUTDIRs (a restart after a mistyped OUTDIR) is not
   forbidden. 1.6 assumes one block directory per block: a procedure point.

`start_end.txt` format (written by the script): three lines `start_utc=YYYY-MM-DDTHH:MM:SSZ`, `end_utc=...`,
`end_hhmm=HH:MM`, LF endings, one trailing LF.
