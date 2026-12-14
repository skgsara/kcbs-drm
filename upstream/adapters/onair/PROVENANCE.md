<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# OnAir author record

The owner approved a local draft against
[adswill/OnAir-SDR at 751283019b2ab804daacdc9c9b4c2beae42cc704](https://github.com/adswill/OnAir-SDR/tree/751283019b2ab804daacdc9c9b4c2beae42cc704)
under `GPL-3.0-or-later` with the [attribution requirements](README.md#licence-and-attribution).
The observer and simulated snapshots were written here from interface facts.

## Screening and lineage

On 2026-12-14 UTC the GitHub read-only `fetch_issue` tool reported
[issue 898](https://github.com/adswill/OnAir-SDR/issues/898) open with zero comments.
The description points to PWxDev. No linked decoder was opened. The pinned
revision predates the issue. Repeat the screening before considering any
other version.

In a fresh directory under `/tmp` I ran `git ls-remote --symref` for `HEAD`
and `refs/heads/main`, then these commands with filtered output.
`git read-tree` populated the temporary index without checking out files.

```sh
git init -q "$H"
git -C "$H" remote add origin https://github.com/adswill/OnAir-SDR.git
git -C "$H" -c remote.origin.promisor=true fetch -q --no-tags --shallow-since=2026-12-06 --filter=blob:none origin main
REV=751283019b2ab804daacdc9c9b4c2beae42cc704
git -C "$H" merge-base --is-ancestor "$REV" FETCH_HEAD
git -C "$H" read-tree "$REV"
```

I repeated the [study's](../../../docs/upstream-onair-2026-12-11.md) name
and content checks before inspecting source. The session restricted searches
to permitted paths. Results cover the selected interfaces and terms only.

- `git ls-files` and a case-insensitive name check covered 60 paths under
  `rust/onair_drm/src/*.rs`, `core/include/dect2/drm/*.h`, `core/src/drm/*.cpp`
  and `app/drm/*.cpp` in **OnAir**, plus the five terms files below.
  Zero names matched `kcbs|dprk|evs|korea|kcbx|3gpp|pwxdev|koryofront`.
- The content screen printed matching filenames only. I used
  `git grep --cached -IilE` for `kcbs|dprk|\bEVS\b|korea|kcbx|3gpp|26[.]443|pwxdev|koryofront`
  and checked individual terms. An initial misplaced `--cached` returned 128
  without results. I corrected the option order. The additional substring
  check `git grep --cached -IlE 'EVS|26[.]443'` had zero matches.
  The wider case-insensitive checks found `korea` in `names.rs` and an unbounded
  `evs` substring in `drm_ui.cpp`. Neither file was opened.
- The explicit 18 content paths were the five terms files and these OnAir paths.
  The command excluded scripts, contributions, Python files, tests, examples,
  prototypes, third-party, codec, voice-key and KCBS-specific paths.
  - `rust/onair_drm/src/{names,sdc,ffi,lib}.rs`
  - `core/include/dect2/drm/drm_{msg,rx,defs,proto,tel}.h`
  - `core/src/drm/drm_{rx,msg,proto_rs}.cpp`
  - `app/drm/drm_ui.cpp`

Subsequent scoped `git grep --cached -nE` searches (also `-nEi`) read
selected declarations, mappings and documentation in the following files.

| OnAir paths | Purpose |
|---|---|
| `LICENSE` 1–2, `CONTRIBUTING.md` 32–46, `ADDITIONAL-TERMS.md`, `NOTICE.md`, `.github/workflows/dco.yml` | Licence, attribution, sign-off and its enforcement. Personal details were suppressed. |
| `rust/onair_drm/src/sdc.rs`, `rust/onair_drm/src/ffi.rs` | Check raw application domain and field mapping. Line 266 of `sdc.rs` retains the domain value. Lines 166–167 of `ffi.rs` expose a name lookup. |
| `core/include/dect2/drm/drm_msg.h`, `core/include/dect2/drm/drm_tel.h` | Fast access channel service, service description channel application and multiplex fields. The domain helper at `drm_msg.h` line 73 assumes 0. Telemetry line 46 describes its report count. |
| `core/include/dect2/drm/drm_rx.h` 41–50, `core/src/drm/drm_rx.cpp` | Public callback arguments, raw stream dispatch at 1221–1223 and application selection at 1492–1516. The existing application filter checks domain 0. |

## Project inputs

Project revision `8b19399ed76e4c09a815aac91b0676a48bf04556`.
I used the session brief and decisions, including those read by the coordinator,
and the following project files.

- In `docs/`, `next-session-adapters-2026-12-14.md`,
  `owner-decisions-step6-2026-12-14.md`, `owner-decisions-2026-12-11.md`,
  `owner-decisions-2026-12-13.md`, `owner-decisions-l2-2026-12-13.md` and
  `upstream-prep-plan-draft-2026-12-11.md` with line 135 removed by `sed '135d'`.
  I consulted the change limits, workspace and writing sections of
  `next-session-upstream-prep-2026-12-11.md` and `next-session-readability-2026-12-11.md`,
  the upstream section of `roadmap.md` and the studies
  `upstream-hosts-2026-12-05.md` and `upstream-onair-2026-12-11.md`.
- In `upstream/`, `README.md`, `kcbsd/README.md`, `kcbsd/PARITY-PROVENANCE.md`,
  `vectors/README.md`, the public `libkcbs-core/include/kcbs.h` and the
  following in `spec/` for recognition, metadata, export and replay contracts.
  `README.md`, `L1-FORMAT.md` section 4, `KCBS-ABI.md` (especially sections
  3 and 10), `KCBX.md`, `kcbx.h`, `KCBSD-CLI.md`, `STATUS-JSON.md` and
  `KCBS-RECEIVER.md`.
- Synthetic inputs under `upstream/vectors/` were `detect/D01` through `D14`
  (one JSON file per identifier) and `l1/S01-rule-b-intact-group.json`.

## Verification by the author

Filtered `ps aux` showed no recorder. All command output including errors
passed through `grep -vE 'kcbsdrm/(reference|keys)/'` before display.
I used the coordinator's fresh core archive and keys-disabled receiver made
with the [documented builds](README.md#check-from-the-project-root).
A separate compile with GNU C++ 14.2.0, `-std=c++20 -Wall -Wextra -Werror -pedantic`
and the public core and spec include directories passed.
`kcbsd --version` reported 1.0.0 with keys and demodulation disabled.

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 -I -B upstream/adapters/onair/check.py "$D/core/libkcbs-core.a" "$D/receiver/kcbsd"
```

The final run exited 0. The initial runner omitted the detection function call.
I added the call before replay and reran all 14 cases, including D02 (familiar
identifier, wrong domain) and D12 (changed identifier, matching structure).
All matched the frozen expectations.

The [runner](check.py) compares complete wire bytes against independently
packed Python records. It runs `kcbsd --kcbx FILE --status-file - --kcbx-out GROUPS`
and compares group bytes, counters, words and final group with direct replay.
The indexed fixture uses `--dump FILE` for direct replay. The other cases use
the independently packed records to preserve unreliable sequence flags, gaps
and source ends that a plain dump cannot express.

| Case | Final service identifier | Records | Complete groups | Expected and observed |
|---|---|---:|---:|---|
| indexed | A00002 | 3 | 1 | Known synthetic positions and receive times. Same group as the direct dump. |
| callbacks | A00002 | 3 | 0 | Unreliable sequence disables rule B. Split 100 + 628 bytes, longer application data and a UTF-8 label preserved. |
| gap | A00002 | 2 | 0 | A short callback produces one sequence gap. |
| restart | 123456 | 3 | 0 | Disconnect, new handshake, service switch and return to an ordinary service. |

Bad signalling, bad label encoding, a short buffer, a failing sink and a damaged
wire checksum all passed their negative tests. A bad checksum caused receiver
exit 3. The observer left the input unchanged. Text checksums did not run.
No audio decoder ran and zero frames went to one. No live reception, application
build, host interface compatibility test or audio assessment took place.

## Accidental exposures

None identified. I read no linked decoder, prohibited source or matching file
contents. No oracle was used and no OnAir source was copied.
