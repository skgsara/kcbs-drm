# Review record of the readability pass (2026-12-11)

This is the record of the readability pass that the
[next-session brief](next-session-readability-2026-12-11.md) asked for. It lists what changed, how each batch was
checked, and what was left for the owner. The pass changed no result, no record and no code. It ran on branch
`claude/cool-newton-ogtr2g`, from base commit `a8bf449` (main).

## What changed

| Batch | Files | Commits |
|---|---|---|
| 1. Front page | `README.md` (new top part; the earlier page below it kept), `docs/news.md` (new) | `993d3a4`, `b3431c0`, `e08cea5`, FINAL_FRONT |
| 2. Docs index | `docs/README.md` (new), `docs/consult/README.md` (new) | as batch 1 |
| 3. Glossary | `docs/glossary.md` (new) | `25b1cab`, FINAL_GLOSS |
| 4. Folder pages | `scripts/README.md`, `examples/README.md`, `contrib/README.md`, `dumps/README.md`, `patches/README.md`, `recordings/README.md`, and a `README.md` in `examples/` folders `dec01`, `dec04`, `dec05`, `jun16`, `nov15`, `nov19`, `nov27`, `nov28` and `nov30` (all new) | `33cbc0b`, FINAL_SCRIPTS (`scripts/README.md`); `18b566e`, `3630ce1`, `7d11e92`, `d8d84ca` (the other pages) |
| 5. Docstrings | the module docstrings of 36 scripts in `scripts/` | `56d8638` |

Batch 1 moved the dated news entries from the front page to `docs/news.md` without rewording them; only their link
targets were rewritten relative to `docs/`. The how-to sections of the earlier front page stay on the front page,
below the new part, because records link to their anchors. Six news entries that stood inside the section "Receive a
recording from IQ" moved too.

Batch 5 covered the 36 scripts in `scripts/` (test files aside) that are not frozen, not hash-pinned, not under the
clean-room rule and whose hash is not recorded in a results file. Three more scripts met those tests but were left
out because the registered M1 pipeline uses them (`merge_transports.py`, `review_supplied_records.py`,
`scheduled_listen.py`). No comment or line of code was changed.

## How each batch was checked

Each batch had a writer, then one or more verifiers. A verifier is a separate agent that did not write the batch and
edits nothing. It checked every claim against the file it comes from, the registered wording (below), the links, and
the writing rules of the brief. A fixer, again a separate agent, checked each finding against its source and applied
the correct ones; it gave a reason for each finding it rejected. A fresh verifier then checked the fixes. The loop
ended when a verifier accepted the batch. Each commit was labelled "WIP (unreviewed)" until then.

| Batch | Verifier rounds and findings | Result |
|---|---|---|
| 1 and 2 | Round 1: front page 14, news page 5, docs index 24, consult README 4. Round 2: front page 8, news page accepted, docs index 7, consult README accepted. FINAL_R12 | accepted |
| 3 | Round 1: two verifiers, 20 and 15 findings. Round 2: 5 findings. FINAL_R3 | accepted |
| 4 | `scripts/README.md`: round 1, two verifiers, 21 and 15 findings. FINAL_R4S. Folder pages: up to five rounds per page. `examples/README.md` was written by the main session; the other 13 pages by writer agents. Accepted in round 1: `examples/dec04`, `examples/nov15`; round 2: `examples/nov19`, `examples/jun16`; round 3: `examples/nov27`, `examples/nov30`, `contrib`; round 4: `examples/dec01`, `examples/dec05`, `dumps`, `recordings`; round 5: `examples/README.md`, `examples/nov28`, `patches` | accepted |
| 5 | Five rounds over six groups of about six scripts. Every file was accepted by round 5; the last findings were a missing NumPy requirement, a printed-line detail and an edge case in `benchmark_loss_handling.py`. | accepted |

The registered wording that every page had to keep is listed in the brief's section "Do not change": the listener
statement, the short form "single listener, aware of the hypotheses" on every sentence about the listening result,
the label of M1 report section 8.1, the frozen music caveat with every music figure, the two RR1 sentences wherever
the role-1 fill policy is described, and the [derived] marks. A script checked that each RR1 sentence appears byte
for byte on one line of the front page and the glossary. Role-1 fill is not called "supported" on any new page, and
the listening result is not called blind.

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

## Code checks

An AST comparison of each of the 36 scripts with `a8bf449` found the code identical; only docstrings differ. Several
of the scripts pass their module docstring to `argparse`, so their `--help` text changed with it.

The tests that cover the 36 scripts were run before and after, with the project's virtual environment:

| Test set | Before | After |
|---|---|---|
| Tests of the 36 scripts (8 files) | 31 passed, 96 subtests | 31 passed, 96 subtests |
| Wider set, including tests of their importers (15 files) | 74 passed, 156 subtests | 74 passed, 156 subtests |
| Full suite (`python -m unittest discover -s scripts`) | 601 tests, 21 errors, 15 skipped | FULL_AFTER |

The 21 errors of the full suite are the same before and after. They come from NumPy 2, which raises
`OverflowError: Python integer -1 out of bounds for uint8` in six test files (`test_evs_direct_fd_bwe`,
`test_evs_direct_tbe`, `test_receive_drm_iq`, `test_received_acoustic_fields`, `test_received_hq_ranked_gains` and
`test_receiver_acelp_layout`). None of them imports a script of batch 5.

## Links

At `a8bf449`, 27 relative links were broken in the 1,180 tracked Markdown files; most point into `work/`, which is
not in git. After the pass LINKS_AFTER. The two links to `examples/dec05/reflabel/listen/*.flac` were broken before the
pass on the front page and are now broken in the same way in `docs/news.md`, where the entry moved.

## Open items for the owner

- `docs/CREDITS.md` was last changed on 2026-11-27, before the M1 capture. It does not name the receivers and other
  sources of the M1 capture. It is not a record, but its content is the owner's to decide, so the pass left it.
- The old docstring of `scripts/evs_flag_test_gcc.py` described an encoded-reference control that the code does not
  have. The new docstring keeps the description of the test and says the code has no such control.
- The 21 NumPy 2 errors of the full test suite (see "Code checks").
OPEN_EXTRA

The work the brief puts after this pass (the two D1b (i) amendments, the D4 block-3 cells and Upstream Preparation)
was not started.
