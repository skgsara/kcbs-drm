# Review record of the readability pass (2026-12-11)

This is the record of the readability pass that the
[next-session brief](next-session-readability-2026-12-11.md) asked for. It lists what changed, how each batch was
checked, and what was left for the owner. The pass changed no result, no record and no code. It ran on branch
`claude/cool-newton-ogtr2g`, from base commit `a8bf449` (main).

## What changed

| Batch | Files | Commits |
|---|---|---|
| 1. Front page | `README.md` (new top part; the earlier page below it kept), `docs/news.md` (new) | `993d3a4`, `b3431c0`, `e08cea5`, `7d11e92`, `5026bf9` |
| 2. Docs index | `docs/README.md` (new), `docs/consult/README.md` (new) | `993d3a4`, `b3431c0`, `e08cea5`, `7d11e92`, `09abee1` |
| 3. Glossary | `docs/glossary.md` (new) | `25b1cab`, `7d11e92`, `09abee1` |
| 4. Folder pages | `scripts/README.md`, `examples/README.md`, `contrib/README.md`, `dumps/README.md`, `patches/README.md`, `recordings/README.md`, and a `README.md` in `examples/` folders `dec01`, `dec04`, `dec05`, `jun16`, `nov15`, `nov19`, `nov27`, `nov28` and `nov30` (all new) | `scripts/README.md`: `33cbc0b`, `5026bf9`, `09abee1` and the commit that adds this record; the other pages: `18b566e`, `3630ce1`, `7d11e92`, `d8d84ca` |
| 5. Docstrings | the module docstrings of 36 scripts in `scripts/` | `56d8638` |
| Record | this file (new) | `18b566e`, `5026bf9` (drafts) and the commit that completes it |

Batch 1 moved the dated news entries from the front page to `docs/news.md` without rewording them; only their link
targets were rewritten relative to `docs/`. Six of the entries stood inside the section "Receive a recording from IQ"
and moved too. The header of `docs/news.md` adds the frozen music caveat and the two RR1 sentences, because the
December 11 entry gives the listening result on music programmes and the role-1 fill policy. The how-to sections of
the earlier front page stay on the front page, below the new part, because records link to their anchors.

Batch 5 covered the 36 scripts in `scripts/` (test files aside) that are not frozen, not hash-pinned, not under the
clean-room rule and whose hash is not recorded in a results file. Three more scripts met those tests but were left
out because the registered M1 pipeline uses them (`merge_transports.py`, `review_supplied_records.py`,
`scheduled_listen.py`). No comment or line of code was changed.

## How each batch was checked

Each batch had a writer, then verifiers. A verifier is a separate agent that did not write the batch and edits
nothing. It checked every claim against the file it comes from, the registered wording (below), the links and the
writing rules of the brief. The findings were then applied, and a fresh verifier checked the result. The loop ended
when a verifier accepted the page. Each commit was labelled "WIP (unreviewed)" until then.

Who applied the findings differs by round. Where a separate fixer agent applied them, it first checked each finding
against its source and gave a reason for each one it rejected. In these rounds the main session (which also wrote
the front page, the docs index and `examples/README.md`, and generated `scripts/README.md`) applied the findings
itself:

- batches 1 and 2, rounds 1 and 2;
- batch 3, the 5 findings of round 2;
- `scripts/README.md`, round 1, by changing its generator;
- batch 5, the findings of round 4 on four scripts, and two later line rewraps;
- `examples/README.md`, one wording change after round 5 that the round-5 verifier proposed and found true.

Every one of these changes was then read by a fresh verifier: batches 1 to 4 in the final verification, the four
scripts in round 5. The one exception is the last `examples/README.md` wording change, which only renamed "The
manifests" to "These `MANIFEST.sha256` files". The final verification was done only by agents separate from the main
session: fresh verifiers read each page in full, a fixer agent applied the findings, and fresh verifiers checked the
fixes.

| Batch | Verifier rounds and findings | Result |
|---|---|---|
| 1 and 2 | Round 1: front page 14, news page 5, docs index 24, consult README 4. Round 2: front page 8, news page accepted, docs index 7, consult README accepted. Final verification: front page and news page 13, docs index and consult README 26 (two verifiers); after the fixes 3 and 3; after a second fix round none. | accepted |
| 3 | Round 1: two verifiers, 20 and 15 findings. Round 2: 5. Final verification: three verifiers, 23, 13 and 23; after the fixes 2; after a second fix round none. | accepted |
| 4 | `scripts/README.md`: round 1, two verifiers, 21 and 15 findings. Final verification: 19; after the fixes 2; after a second fix round none. Folder pages: up to five rounds per page. Accepted in round 1: `examples/dec04`, `examples/nov15`; round 2: `examples/nov19`, `examples/jun16`; round 3: `examples/nov27`, `examples/nov30`, `contrib`; round 4: `examples/dec01`, `examples/dec05`, `dumps`, `recordings`; round 5: `examples/README.md`, `examples/nov28`, `patches`. | accepted |
| 5 | Six groups of six scripts, five rounds. In round 4 four scripts still had findings (`locate_evs_slots.py`, `role1_smooth_fill.py`, `render_window_best.py`, `benchmark_loss_handling.py`); a fresh verifier accepted all four in round 5. | accepted |

Of the 117 findings of the final verification, the fixer rejected one: a link to this record, which was broken only
until this file was committed.

The registered wording that every page had to keep is listed in the brief's section "Do not change": the listener
statement, the short form "single listener, aware of the hypotheses" on every sentence about the listening result,
the label of M1 report section 8.1, the frozen music caveat with every music figure, the two RR1 sentences wherever
the role-1 fill policy is described, and the [derived] marks. A script checked that each RR1 sentence appears byte
for byte on one line of the front page, the news page, the docs index and the glossary. Role-1 fill is not called
"supported" on any new page, and the listening result is not called blind.

## Protection checks

Before editing, a script collected the paths that may not change: frozen code, hash-pinned files (from the pin tables,
`pins.json`, `MANIFEST.json` and `MANIFEST.sha256` files), the registered M1 folder, dated records and the clean-room
files. It found 1,101 paths. Each planned file was checked against that list.

During the pass a writer found that the list misses some files whose hash is recorded elsewhere. For example,
`examples/dec01/direct-acoustics` records the sha256 of 1,643 files, and the list held 235 of them. So a second check
was made for every file that existed before the pass and was changed (`README.md` and the 36 scripts): its sha256 (in
full, and as 16- and 12-character prefixes), git blob id, sha1 and md5 at `a8bf449` were searched for in every
tracked file outside the sealed folders and the clean-room files. There was no hit. Every other file of the pass is
new.

`git diff --name-status a8bf449` limited to `docs/` and `examples/` shows only added files, so no record was edited.
No file was renamed or moved.

One search during planning did not follow the clean-room rule as strictly as the later ones. It asked which
protected scripts import each candidate script, and it ran `grep -l` over the list of protected scripts, which
included the clean-room files. `grep` reads a file to search it, but `-l` prints only file names, and the clean-room
names were filtered out of the output. No line of a clean-room file was printed or seen. All later searches used a
wrapper that skips the clean-room files and the sealed folders.

Some verifiers listed file trees with `git ls-tree -r` over every local commit, limited to a folder such as
`patches/`. The repository holds only `main` and this branch, and no data branch, so no sealed file name was listed.

## Code checks

An AST comparison of each of the 36 scripts with `a8bf449` found the code identical; only docstrings differ. Several
of the scripts pass their module docstring to `argparse`, so their `--help` text changed with it.

The tests that cover the 36 scripts were run before and after, with the project's virtual environment (Python 3.13,
NumPy 2.5.5):

| Test set | Before | After |
|---|---|---|
| Tests of the 36 scripts (8 files) | 31 passed, 96 subtests | 31 passed, 96 subtests |
| Wider set, including tests of their importers (15 files) | 74 passed, 156 subtests | 74 passed, 156 subtests |
| Full suite (`python -m unittest discover -s scripts`) | 601 tests, 21 errors, 15 skipped | 601 tests, 21 errors, 15 skipped (two runs) |

The 21 errors of the full suite are the same before and after. They come from NumPy 2, which raises
`OverflowError: Python integer -1 out of bounds for uint8` in six test files (`test_evs_direct_fd_bwe`,
`test_evs_direct_tbe`, `test_receive_drm_iq`, `test_received_acoustic_fields`, `test_received_hq_ranked_gains` and
`test_receiver_acelp_layout`). None of them imports a script of batch 5.

A first full run after the pass was made while several verifier agents were running. It had one failure as well:
the `rate=11998` case of `test_flac_preserves_signed_precision_through_native_channel_filter` in
`test_drm_sample_clock.py`, where the filtered outputs of the WAV and FLAC copies of one input differed. That test file then passed four times
on its own, and two later full runs had no failure. The pass did not edit that test or the scripts it imports.

## Links

At `a8bf449`, 27 relative links were broken in the 1,180 tracked Markdown files; most point into `work/`, which is
not in git. After the pass, 27 links are broken in 1,200 files, and they are the same links except for one move. The
two links to `examples/dec05/reflabel/listen/*.flac` were broken before the pass on the front page and are now broken
in the same way in `docs/news.md`, where the entry moved.

## Open items for the owner

- `docs/CREDITS.md` was last changed on 2026-11-27, before the M1 capture. It does not name the receivers and other
  sources of the M1 capture. It is not a record, but its content is the owner's to decide, so the pass left it.
- The old docstring of `scripts/evs_flag_test_gcc.py` described an encoded-reference control that the code does not
  have. The new docstring keeps the description of the test and says the code has no such control.
- The 21 NumPy 2 errors of the full test suite (see "Code checks").
- The front page is longer than the brief's "short front page": the part above the earlier page is about 140 lines.
  Most of it is the registered wording that has to stand beside each result (the honest label with the ROLE1 failure
  counts, both RR1 sentences, the music caveat). The owner may want it shorter, for example by moving the policy
  paragraph to the glossary and keeping only the M1 standing on the front page.

The work the brief puts after this pass (the two D1b (i) amendments, the D4 block-3 cells and Upstream Preparation)
was not started.
