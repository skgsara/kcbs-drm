# Local adapter checks for step 7

Two independent verifiers accepted the six local drafts within the
[limits below](#independent-results). The [owner accepted step 7](owner-decisions-step7-2026-12-14.md)
at `b9e2aaa`.
No host has received a proposal or a patch.

The owner chose the order and licences below during
[step 7](next-session-adapters-2026-12-14.md), then asked to write the
original OpenWebRX port last in this session. The decisions cover new
files here.

## Decisions and test scope

Each revision link names the exact GitHub repository and commit.
The host directories contain the instructions, licence evidence and
synthetic tests. The [work plan](upstream-prep-plan-draft-2026-12-11.md)
and [decisions D6 to D8](owner-decisions-2026-12-11.md) still apply.

| Order and target | Local boundary and checks | Owner's licence for new files and evidence |
|---|---|---|
| 1. [jks-prv/KiwiSDR, develop dcc2ae9](https://github.com/jks-prv/KiwiSDR/tree/dcc2ae912b93b38d17938b6afd853049edb94537) | [Service notice](../upstream/adapters/kiwisdr/README.md). Match raw signalling and clear the simulated panel on a station change. | GPL-2.0-or-later from the embedded Dream headers. Terms for `DRM.cpp` and `DRM.js` remain unclear. Both glue files and the station list stay untouched. |
| 2. [CasualArclamp/DecDRM, main 7ab4895](https://github.com/CasualArclamp/DecDRM/tree/7ab4895f4c757bb70038442fce96e737a7963111) | [Raw frame event](../upstream/adapters/decdrm/README.md) before packet filtering. Check metadata, loss and replay. | GPL-2.0-or-later from the workspace and data crate manifests. No packaged binary. |
| 3. [Drm-tools/dream, main 7b38ce5](https://github.com/Drm-tools/dream/tree/7b38ce59637a588960f7f379ca36f1851f68ce6e) | [Unsupported stream export](../upstream/adapters/dream/README.md). Check default off, ordinary dispatch and raw application bytes. | GPL-2.0-or-later in settings and data decoder headers. No live Dream build. |
| 4. [luarvique/openwebrx, master 9bfc921](https://github.com/luarvique/openwebrx/tree/9bfc9212f51c2f6088052a2f114c8e34da4dc908) | [OpenWebRX+ mode](../upstream/adapters/openwebrx-plus/README.md). Check availability, stereo and status reconnects. | AGPL-3.0-only. The README names version 3. The inspected notices give no later-version grant. |
| 4. [adswill/OnAir-SDR 7512830](https://github.com/adswill/OnAir-SDR/tree/751283019b2ab804daacdc9c9b4c2beae42cc704) | [Logical frame callback](../upstream/adapters/onair/README.md). Check the raw application domain and opt-in export at the screened revision only. | GPL-3.0-or-later with section 7(b) attribution under `ADDITIONAL-TERMS.md`. The submitter must sign each future external pull request commit under Developer Certificate of Origin 1.1. |
| 5. [jketterl/openwebrx, develop 640c5b0](https://github.com/jketterl/openwebrx/tree/640c5b0b3e19b10d823a7ee703f2a683ec848eac) | [Original OpenWebRX mode](../upstream/adapters/openwebrx/README.md). Check its separate process and audio interfaces and ordinary mode. | AGPL-3.0-only by separate decision. The README names version 3 and gives no later-version grant. |

GPL means GNU General Public License. AGPL means GNU Affero General Public
License. These are Software Package Data Exchange (SPDX) identifiers.
The licences of existing files remain unchanged.

## Independent results

Each verifier built a separate receiver. The tests ran the actual
keys-disabled receiver and the indicated host interfaces or simulations.
No complete host, radio or live demodulator ran. The OpenWebRX tests
used substitute workers because `pycsdr` was unavailable. They did not
exercise real sample conversion or measure the 500 ms status cadence.

| Review | What the verifier exercised | Result |
|---|---|---|
| [KiwiSDR](../upstream/adapters/kiwisdr/PARITY-PROVENANCE.md) | Simulated panel and real detection library | D01 to D14, 12 local cases and 70,029 independent signalling rows passed. |
| [DecDRM](../upstream/adapters/decdrm/PARITY-PROVENANCE.md) | Simulated Rust frame input before packet filtering | All 11 synthetic replay comparisons matched the direct group files and counters. |
| [Dream](../upstream/adapters/dream/PARITY-PROVENANCE.md) | Simulated C++ calls with preserved application bytes | The same 11 comparisons passed. DR-BAD-END exposed signed overflow on an invalid range. The fixed parser returned an empty result on retest. |
| [OpenWebRX+](../upstream/adapters/openwebrx-plus/PARITY-PROVENANCE.md) | Pinned feature, registry, factory and status monitor with simulated workers | W01 to W09 passed, including a local status socket reconnect and a no-signal report. |
| [OnAir](../upstream/adapters/onair/PARITY-PROVENANCE.md) | Simulated logical frames and service information | S01 with known positions matched direct replay. Callback order alone yielded zero complete groups, as expected. |
| [OpenWebRX](../upstream/adapters/openwebrx/PARITY-PROVENANCE.md) | Pinned feature, registry and factory with simulated workers | O01 to O08 passed. The test checked the stereo process format and the subsequent mono worker selection. |

The signalling tests included `A00002` and `123456`. OpenWebRX+ received
simulated status for both. Original OpenWebRX had no status feed or service
identifier. No adapter ran a text checksum stage. Each sent zero frames to
an audio decoder. The results do not measure audio quality.

## Common checks

- [Recognition](../upstream/spec/L1-FORMAT.md#42-the-match-rule) uses the
  service description channel. The service identifier and label are metadata.
  D12 changes the identifier to `123456`. D02 has the observed identifier
  `A00002` with the wrong application domain.
- [KCBX](glossary.md#kcbx) exports carry the original 728-byte
  [main service channel records](glossary.md#msc-msc-record-and-packet).
  Synthetic files were checked against direct replay with keys disabled. A
  callback index that cannot count lost frames must carry flag bit 2.
  Unknown receive time is zero.
- The two [OpenWebRX](glossary.md#openwebrx-and-openwebrx) modes use the
  [receiver process contract](../upstream/spec/KCBS-RECEIVER.md). The
  local test build reports `demod: no`. The positive tests simulate a
  different process. Ordinary Digital Radio Mondiale (DRM) keeps Dream.

## Local checks

The assigned branch `work` began at `1730588`. A named, tag-free fetch of
`origin main` and a fast-forward brought it to `8b19399`. The ancestry check
for `3bb0208` and all five comparisons in the [preflight](next-session-adapters-2026-12-14.md#prompt-to-paste)
passed. There were no local edits in the checked project paths.

Before each build or test batch, use a redacted `ps aux` listing to check for
a recorder. Pause under A7 if one is active. None was running.
Use the reading limits in the brief for every command. In Bash the following
wrapper keeps the command status and filters standard output and errors.
Start at the repository root. Keep the same temporary directory for the
adapter checks.

```bash
set -e
export PYTHONDONTWRITEBYTECODE=1
filtered() {
    "$@" 2>&1 | grep -vE 'kcbsdrm/(reference|keys)/'
    return "${PIPESTATUS[0]}"
}
D=$(filtered mktemp -d /tmp/step7.XXXXXXXX)
export TMPDIR="$D" VEC_TMP="$D/vec"
filtered python3 -I -B upstream/vectors/gen_formats.py check
filtered make -C upstream/libkcbs-core BUILD_DIR="$D/core" check-abi check-cpp check-vectors
filtered make -C upstream/kcbsd BUILD_DIR="$D/receiver" KCBS_ENABLE_KEYS=0 check
filtered "$D/receiver/kcbsd" --version
filtered "$D/receiver/kcbs-receiver" --version
filtered "$D/receiver/kcbsd" --verify upstream/vectors/l1/S01-rule-b-intact-group.json
for vector in upstream/vectors/recorded/R*.json
do
    filtered "$D/receiver/kcbsd" --verify "$vector" --dumps .
done
```

The format comparison passed for 74 vectors and five indexes. The core passed
16 application binary interface checks, the C++ build and 52 vector cases.
The receiver suite passed. Both suites intentionally skipped R01 to R07 with
dumps absent. S01 and all seven recorded cases passed with the explicit
commands above. There were no skips or changed inputs on development replay.
Both program names reported version 1.0.0 with keys, codec and demodulation
disabled. The extra synthetic `gen_vectors.py check` reproduced 33 cases and
the four sets of 33, 79, 300 and 300 runs.

For each recorded vector, a second pass supplied each source path in order
as `--dump PATH` with `--result` and `--status-file` under the temporary
directory. All seven reports and output digests matched. The independent preflight
also checked the six input digests.

| Case | Records | Final groups | Complete groups |
|---|---:|---:|---:|
| R01 | 388 | 71 | 69 |
| R02 | 457 | 90 | 88 |
| R03 | 999 | 245 | 240 |
| R04 | 998 | 247 | 241 |
| R05 | 999 | 236 | 215 |
| R06 | 426 | 81 | 80 |
| R07, pooled | 4,267 | 902 | 865 |

R07 yielded 2,646 units and 903 status lines. The receiver recognised the
service by bytes in each run. The dumps carry no signalled identifier. The
key-free build cannot classify idle groups. Text checksum checks did not run.
Zero frames went to an audio decoder. These results measure the frozen
receiver. No development recording entered an adapter test.

## Additional checks

The coordinator reran the local checks described in each host directory,
with the pinned generic OpenWebRX files listed in the
[original](../upstream/adapters/openwebrx/README.md) and
[plus](../upstream/adapters/openwebrx-plus/README.md) instructions.
For the KiwiSDR, Dream and OnAir probes a second pass used GNU C++ and
`-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie`.
The core archive used the same flags for that pass. All three passed.
The replay executable remained the keys-disabled preflight build.

The coordinator also checked these generic declarations through the GitHub
file reader at the revisions in the table. The purpose was to compare the
simulated interfaces with their hosts.

- DecDRM `crates/decdrm-data/src/lib.rs` lines 172 to 195 and `decoder.rs`
  lines 165 to 215 in the same directory for packet length and frame input.
- Dream `src/Parameter.h`, `src/util/Vector.h`, `src/datadecoding/DataDecoder.h`,
  `src/SDC/SDCReceive.cpp` and `src/util/Settings.cpp` for service access,
  indexed bits, the unsupported application type, entity offsets and argument handling.
- KiwiSDR's [author record](../upstream/adapters/kiwisdr/PROVENANCE.md) lists
  the licence and interface checks for the simulated panel.

## Project sources

The coordinator used the following project files at `8b19399` for decisions,
interfaces and validation. Each adapter's provenance lists its host reads.

- In `docs/`, the step 7 brief and `owner-decisions-step6-2026-12-14.md`,
  `owner-decisions-2026-12-11.md`, `owner-decisions-2026-12-13.md` and
  `owner-decisions-l2-2026-12-13.md` for scope and confirmed defaults.
- In `docs/`, `upstream-prep-plan-draft-2026-12-11.md` with line 135
  removed before filtering, the protected files and setup sections of
  `next-session-upstream-prep-2026-12-11.md`, and the writing section of
  `next-session-readability-2026-12-11.md` for process and limits.
- In `docs/`, the upstream section of `roadmap.md`,
  `upstream-hosts-2026-12-05.md` and `upstream-onair-2026-12-11.md` for
  host selection and screening. `README.md` and `glossary.md` for links.
- In `upstream/`, `README.md`, `kcbsd/README.md`, `kcbsd/PARITY-PROVENANCE.md`,
  `vectors/README.md` and `spec/README.md` for status and test scope.
  In `upstream/spec/`, `L1-FORMAT.md` sections 3 and 4, `KCBS-ABI.md`,
  `KCBX.md`, `kcbx.h`, `KCBSD-CLI.md`, `STATUS-JSON.md` and
  `KCBS-RECEIVER.md` for signalling, transport and process contracts.
  The commands above use the frozen builds and vectors. The first core
  run used Make's default vector scratch directory under `/tmp`. The repeat
  and independent runs set `VEC_TMP` explicitly.

## Accidental exposures

The DecDRM interface search also displayed three generic Rust documentation
example lines. See its [author record](../upstream/adapters/decdrm/PROVENANCE.md).
No excluded decoder or clean-room script source was reported. No oracle ran.
The [OnAir screen](../upstream/adapters/onair/PROVENANCE.md#screening-and-lineage)
covered the permitted paths. The two files with substring matches stayed
closed, as did the decoder linked from issue 898. No separate second-model
consultation tool was configured.
