<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# DecDRM draft record

The owner selected `main`, a generic opt-in raw event and export, and
`GPL-2.0-or-later` (GNU General Public License, version 2 or later).
The draft uses fresh Rust and the standard library. The host remains external.

## External reads

I used `git ls-remote --symref https://github.com/CasualArclamp/DecDRM.git HEAD`.
The [main revision](https://github.com/CasualArclamp/DecDRM/tree/7ab4895f4c757bb70038442fce96e737a7963111)
was `7ab4895f4c757bb70038442fce96e737a7963111`. The GitHub file reader used
this full revision for each path below.

| Path | What I checked |
|---|---|
| `Cargo.toml` lines 5 to 8 | Workspace version 0.7.1, Rust edition 2024 and licence |
| `crates/decdrm-data/Cargo.toml` lines 4 to 6 | The data crate inherits the workspace licence |
| `LICENSE` first six lines and `README.md` licence lines 180 to 186 | Version 2 text, explicit later-version grant and separate binary terms |
| `crates/decdrm-data/src/lib.rs` | Module and public signatures, domain mapping (86 to 114) and packet length including overhead (172 to 195) |
| `crates/decdrm-data/src/packet.rs` | Packet and data unit public signatures, including `PacketDemux::push_frame` at 229 |
| `crates/decdrm-data/src/decoder.rs` | Public event and method signatures, data events (58 to 77), `config` at 165 and frame input (196 to 214) |

For filenames I used `curl -fsSL` on the GitHub contents endpoint for
`crates/decdrm-data/src?ref=7ab4895f4c757bb70038442fce96e737a7963111`,
filtered to generic interface names with `python3 -I -B`. I screened the three Rust
files for station, codec and excluded project terms before displaying any content.
I used `git grep --no-index -nE` for declarations and module documentation on
those paths only, with name excludes for tests, codecs and excluded files,
and `sed -n` for the ranges above. No DecDRM checkout or host build was used.

## Local reads

At [project revision 8b19399](https://github.com/skgsara/kcbs-drm/tree/8b19399ed76e4c09a815aac91b0676a48bf04556)
the following documents guided the work. The session brief and owner decisions
were also in the coordinator's handoff.

- Under `docs/`, `next-session-adapters-2026-12-14.md`,
  `owner-decisions-step6-2026-12-14.md`, `owner-decisions-2026-12-11.md`,
  `owner-decisions-2026-12-13.md` and `owner-decisions-l2-2026-12-13.md`
  for authorisation, boundaries and confirmed defaults.
- In the same folder, `upstream-prep-plan-draft-2026-12-11.md` with line 135 removed
  by `sed '135d'`, `next-session-upstream-prep-2026-12-11.md` (preservation and
  container sections), `next-session-readability-2026-12-11.md` (writing),
  `roadmap.md` (upstream contribution), `upstream-hosts-2026-12-05.md` and
  `upstream-onair-2026-12-11.md` for constraints and integration context.
- Under `upstream/`, `README.md`, `kcbsd/README.md`, `kcbsd/PARITY-PROVENANCE.md`
  and `vectors/README.md` for limits, case formats and replay commands.
- Under `upstream/spec/`, `README.md`, `L1-FORMAT.md` section 4, `KCBS-ABI.md`,
  `KCBX.md`, `kcbx.h`, `KCBSD-CLI.md`, `STATUS-JSON.md` and
  `KCBS-RECEIVER.md` for detection, frame counts, metadata, framing and status.
- Synthetic inputs from `upstream/vectors/detect/` D01 through D14, and
  `upstream/vectors/l1/` S01, S05, S07 and S12. Each case identifier resolves
  to exactly one JSON file. I listed the S-series filenames in that folder
  to choose cases. Other inputs were the files in this adapter folder.

## Checks

I checked filtered `ps aux` before builds and tests. No recorder was running.
Commands ran with `PYTHONDONTWRITEBYTECODE=1` and both output streams filtered
through `grep -vE 'kcbsdrm/(reference|keys)/'` before display.
For a local compiler I used a private APT configuration with the Debian trixie
main repository over HTTPS, the Debian archive keyring and fresh index and
cache directories under `/tmp`. I used `apt-get update`, then
`apt-get download rustc libstd-rust-dev libstd-rust-1.85 rustfmt` and
`dpkg-deb -x` per package into a private prefix. No system install.
For that prefix set `PATH` to include its `usr/bin` and `LD_LIBRARY_PATH`
to include its `usr/lib/x86_64-linux-gnu`. The compiler was Rust 1.85.1.

I ran `rustfmt --edition=2024 upstream/adapters/decdrm/probe.rs` and
`rustc --edition=2024 -D warnings upstream/adapters/decdrm/probe.rs -o "$TMPDIR/probe"`.
The [runner command](README.md#run-the-checks) used the coordinator's
`KCBS_ENABLE_KEYS=0` receiver and compiled the probe afresh. It invoked
`kcbsd --version`, then `kcbsd --status-file - --kcbx-out FILE --overwrite`
with `--dump` or `--kcbx` for each source. All checks passed, exit 0,
including the retest after adding service switch and retune checks.

| Synthetic check | Result |
|---|---|
| D01 to D14 and overflowing stream sum | All detection outcomes matched. Signalling showed A00002 and 123456 on the matching cases. |
| S01, S05, S07 and S12 | Unchanged stream bytes. The complete KCBX group files and all receiver counters matched direct replay. Complete groups were 1, 0, 0 and 0 respectively. |
| Disabled export, nonmatching services, false channel hint, short frame | Ordinary events and hint passed through the simulated host unchanged. Short input was rejected by the observer. |
| Changed label, service switch, retune, gap, unreliable count, restart | Metadata, end records, repeated HELLO, one lost frame, suppressed baseline assignment and fresh sequence state matched. |
| Corrupted KCBX checksum | The receiver exited 3 as expected. |

Text checksums did not run. No audio decoder ran. Zero frames went to an audio decoder.
These results cover an interface simulation and actual file replay. They say nothing
about live timing or audio quality. I did not test a real DecDRM caller supplying
raw application bytes, stream lengths or a reliable sequence. No live connection,
host binary, decoder, model or development capture was used.

## Accidental exposures

The generic module documentation filter also displayed three Rust documentation
example lines from DecDRM's `crates/decdrm-data/src/lib.rs` (34, 47 and 49).
They concerned imports, a generated frame and a slideshow event. No example
code was copied. No excluded project script, test, KCBS-specific host code,
third-party codec implementation, sealed material or oracle output was displayed.
