# Session hygiene: a3s-fill, second review round (FOR THE OPERATOR)

Not part of the registration and not pinned by `MANIFEST.sha256`. These items are for the operator to carry into `docs/handoff-2026-12-01.md`. The fix agent did not edit that file.

No item below opened, printed, listed, stat-ed or hashed a TEST capture, TEST key file, syn-test source, transfer dump or sealed task file. No DEV capture or key file was opened, and nothing under `contrib/` was opened or listed. No registered measurement ran. E1's files were not modified.

## Round 2 (2026-12-01)

1. **A refused glob.** The first listing command of this round was `ls -la examples/dec01/a3s-fill/ examples/dec01/a3s-fill/*/`: a one-level glob under `examples/`, inside this track folder. The permission system refused it before it ran, so nothing was listed. After that, only explicit, non-recursive listings were used: this folder, its `results/`, `scripts/` and `results/attempt1-stale/`, and `examples/dec01/` (five track-folder names printed).
2. **Files read outside this folder, by explicit path.**
   - `examples/dec01/a3t-v2-e1/protocol.md`: a grep and two line ranges (run order, restarts, summary command, reproduction).
   - `docs/handoff-2026-12-01.md`, lines 44–80.
   - The round-2 checker file in the session scratchpad.
3. **git metadata.** `git log --oneline` on explicit paths of this folder. `git show --stat 8a1b998` printed two file names: `docs/handoff-2026-12-01.md` and E1's DEV record file under `examples/dec01/a3t-v2-e1/results/`. Names only.
4. **The process table.** To design the E1 gate, a scratch script read `/proc/<pid>/cmdline` and `/proc/<pid>/stat` of every process, as `pgrep -f` does.
   - It printed, for the three processes whose command line named `e1_adapter`: pid, parent pid, command name, interpreter basename, argument count, and whether a token is the `e1_adapter.py` script. No other argument was printed.
   - Those processes were pid 195 (E1's launcher shell), pid 198 (E1's Python driver) and pid 26766 (another shell, parent pid 104, which has since exited).
   - A second check printed only a yes/no per pid: whether the command line contains `e1_adapter.py`.
5. **E1's completion receipt, existence only.** By operator decision, the E1 gate checks that `examples/dec01/a3t-v2-e1/results/dev_summary.json` exists (`os.stat`; never opened or hashed). Its live check ran in the dry run and in each of the two final static runs (the first was redone after a wording fix to the protocol), both in-process and in the registered summarizer that the refusal check starts as a subprocess. Every time, the receipt did not exist.
6. **What the static receipt records about E1.** `results/codecheck_static-postreview.json` records the live E1 gate: pid 198, interpreter `python3`, script path `examples/dec01/a3t-v2-e1/scripts/e1_adapter.py`, and receipt absent. No other E1 argument is recorded. The first round's version of that receipt, kept in commit `e1fb858`, recorded the first 300 characters of the command lines of pids 195 and 198. That part was not opened in this round.
7. **Data read by the code checks.** The prior-pool streams `librivox-ko-hyun-02` and `wjs-01-happy-country`, hash-checked: whole streams for the construction checks, and the first 10 groups for the decoded slice checks. No eval stream was decoded or parsed. As in round 1, the preflight snapshot in each receipt hashes the nine eval stream files, which are registered syn-dev data, not sealed.
8. **Receipts refreshed.** On the operator's instruction, the four `results/*-postreview.json` receipts were regenerated under the same names. The first round's versions were moved to the session scratchpad and are also in commit `e1fb858`. The final checks ran 04:46–04:47 UTC. A first set from 04:44–04:45, made before a one-sentence wording fix to the protocol, was moved to the scratchpad. No other committed file was removed.
9. **Bytecode and temporary files.** `PYTHONDONTWRITEBYTECODE=1` and `python3 -B` were used throughout, and `TMPDIR` and `--tmp` pointed to the session scratchpad, so nothing was written to a `__pycache__` in the repository. Two checks create self-removing temporary folders inside `results/`, as in round 1.
10. **Files created in this folder:** `addenda.md` (a header only) and this file. Nothing was committed, staged or pushed.
