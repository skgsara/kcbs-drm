# contrib/

This folder holds work contributed from outside the project. Its one child folder, `kcbsdrm/`, is Martyn's KCBSDRM package from [martynw/KCBSDRM](https://github.com/martynw/KCBSDRM). It reached the project through [pull request 1 of KoryoFront/kcbs2-drm-decode](https://github.com/KoryoFront/kcbs2-drm-decode/pull/1). It has been in this repository since the first commit, on 2026-11-27. The package is described in its own [README.md](kcbsdrm/README.md) and in [docs/CREDITS.md](../docs/CREDITS.md#kcbs-2-receiver-research).

## Status

The package in `kcbsdrm/` is a contribution, and it is not edited. No commit has changed `kcbsdrm/README.md`, `kcbsdrm/LICENSE` or the scripts in `kcbsdrm/scripts/` since the first commit of the repository on 2026-11-27.

**The sub-folders `contrib/kcbsdrm/reference/` and `contrib/kcbsdrm/keys/` are sealed. Do not open, list, hash or search anything in them.**

Do not walk `contrib/` recursively with `find`, `ls -R`, `du`, `tree`, `git grep`, `grep -r` or a glob. The rule is in [docs/handoff-review-2026-11-30.md](../docs/handoff-review-2026-11-30.md), [docs/iq-only-handoff-2026-11-30.md](../docs/iq-only-handoff-2026-11-30.md) and [docs/handoff-2026-12-01.md](../docs/handoff-2026-12-01.md). To list the other files, use a command limited by path:

```bash
git ls-files -- contrib ':(exclude)contrib/kcbsdrm/reference/**' ':(exclude)contrib/kcbsdrm/keys/**'
```

- No child folder is frozen or registered.
- `kcbsdrm/` has 17 files outside the sealed sub-folders. One of them is hash-pinned: `scripts/pair_analyze.py` is listed in [examples/dec01/a3t-v2-e1/MANIFEST.sha256](../examples/dec01/a3t-v2-e1/MANIFEST.sha256). Its sha256 is also recorded in [results/syn-codecheck_run.json](../examples/dec01/a3t-v2-e1/results/syn-codecheck_run.json) of the same registration and in three READMEs of the review of 2026-11-30: [audit](../examples/nov30/handoff-review/audit/README.md), [census](../examples/nov30/handoff-review/census/README.md) and [role0-labelled](../examples/nov30/handoff-review/role0-labelled/README.md).
- The package declares GPL-3.0. [kcbsdrm/LICENSE](kcbsdrm/LICENSE) is a copy of the upstream licence text, the GNU General Public License version 3. The owner's licence decision of 2026-12-11 does not relicense this code. It stays out of the planned new core, which is to be written in a two-person clean room ([docs/owner-decisions-2026-12-11.md](../docs/owner-decisions-2026-12-11.md)).

## Contents

| Folder | Date | What it holds |
|---|---|---|
| [kcbsdrm/](kcbsdrm/README.md) | added 2026-11-27 | Is Martyn's KCBSDRM package: a README, the GPL-3.0 licence, 15 Python scripts and the two sealed sub-folders `reference/` and `keys/`. Its EVS check on role-0 words of the March 16 sign-on put 0.98 of the 100-7000 Hz power at 1 kHz (t = 20-80 s), against 0.01 with a wrong key. |
