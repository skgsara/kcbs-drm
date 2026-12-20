<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# upstream: code and specifications meant for other receiver projects

Status: layer L1, `libkcbs-core`, layer-L2 specification and vectors, and `libkcbs-keys` reviewed and confirmed by the
owner on 2026-12-13 (rounds 29 and 30, agent C parity audit, L2 rounds 1 and 2, Step 5 parity audit). The independent
verifier accepted the step 6 receiver and wrapper. The [owner confirmed step 6](../docs/owner-decisions-step6-2026-12-14.md)
on 2026-12-14 UTC, [accepted the six local step 7 drafts](../docs/owner-decisions-step7-2026-12-14.md)
at `b9e2aaa`, and [accepted the six step 8 proposals](../docs/owner-decisions-step8-2026-12-14.md) at `41af022`. The [owner confirmed the offline Dream demodulator build](../docs/owner-decisions-dream-2026-12-20.md) in [`kcbs-dream/`](kcbs-dream/README.md) at `021ee37` after independent verification ([verifier report](kcbs-dream/PARITY-PROVENANCE.md)) on 2026-12-18 UTC. This folder was started on 2026-12-11.

This folder holds the work that this project plans to offer to open receiver projects (Dream, DecDRM, OpenWebRX and
OpenWebRX+, KiwiSDR, OnAir): a C library that recovers the data units and EVS (Enhanced Voice Services) frames of
KCBS-2, the Digital Radio Mondiale (DRM) shortwave service of North Korea's Korean Central Broadcasting Station (KCBS),
without a key or a codec, and the formats and programs around it. Nothing here has been offered to anyone yet; each
contact needs the owner's approval, one by one.

| Folder | Holds | Licence | State |
|---|---|---|---|
| [`spec/`](spec/) | the specification; start at [`spec/README.md`](spec/README.md) | GPL-2.0-or-later (the GNU General Public License, version 2 or later), except four MIT files named there | confirmed by owner (L1 and L2); accepted by verifiers |
| [`vectors/`](vectors/) | the test vectors and the programs that make them | by the spec each vector tests; the programs GPL-2.0-or-later | confirmed by owner (L1 and L2); accepted by verifiers |
| [`libkcbs-core/`](libkcbs-core/) | the library, written from `spec/` and `vectors/` only | GPL-2.0-or-later | confirmed by owner; verified by agent C (parity and clean-room audit) |
| [`libkcbs-keys/`](libkcbs-keys/) | the key layer, behind `KCBS_ENABLE_KEYS` | GPL-2.0-or-later | confirmed by owner; verified by independent verifier (clean-room audit and development-group parity) |
| [`kcbsd/`](kcbsd/README.md) | The command-line receiver reads dumps and KCBX streams. Build with `KCBS_ENABLE_KEYS=1` for layer L2. Default builds keep `KCBS_ENABLE_DEMOD=0` (`kcbs-receiver` and `dream` report `demod: no`); optional `KCBS_ENABLE_DEMOD=1` enables the local Dream backend (blocked when `KCBS_ENABLE_KEYS=1`). | GPL-2.0-or-later | [Verified](kcbsd/PARITY-PROVENANCE.md) for default L1/L2 (`KCBS_ENABLE_DEMOD=0`), confirmed by owner; Dream hooks (`KCBS_ENABLE_DEMOD=1`) [verified](kcbs-dream/PARITY-PROVENANCE.md), [confirmed by owner](../docs/owner-decisions-dream-2026-12-20.md) |
| [`kcbs-dream/`](kcbs-dream/README.md) | Optional offline Dream 2.3.0 (`7b38ce59`) demodulator for `kcbs-receiver` (`KCBS_ENABLE_KEYS=0`, codec-free, Fastest Fourier Transform in the West 3 (FFTW3) only), keeping external Dream source outside the repository under `/tmp`. | GPL-2.0-or-later | [Verified by independent verifier](kcbs-dream/PARITY-PROVENANCE.md), [confirmed by owner](../docs/owner-decisions-dream-2026-12-20.md) ([provenance](kcbs-dream/PROVENANCE.md)) |
| [`evs-plugin/`](evs-plugin/README.md) | Users build the EVS wrapper locally with their own 3rd Generation Partnership Project (3GPP) decoder. This wrapper stays here and is never proposed upstream (D7). | MIT | [Verified with a mock decoder](evs-plugin/PARITY-PROVENANCE.md), confirmed by owner |
| [`adapters/`](adapters/) | Local drafts for six hosts. No live receiver or full host build. | The owner chose [terms per host](../docs/upstream-adapter-checks.md#decisions-and-test-scope). | [Independently verified for step 7](../docs/upstream-adapter-checks.md#independent-results), confirmed by owner |

The [owner accepted step 8](../docs/owner-decisions-step8-2026-12-14.md) at `41af022` after independent
review of the [six local proposals](../docs/upstream-proposal-checks.md). They need no keys or codec.
No proposal has been sent. Each contact needs separate owner approval under D8.
Both OpenWebRX modes reject the default `demod: no` build and select `Kcbs` only against the local `demod: yes`
Dream build while keeping stock Dream for ordinary DRM. Offline replay of the three 2026-03-16 12 kHz recordings
upsampled 4x to 48 kHz matched 210/210 (`19_49_43`), 267/267 (`19_51_14`), and 2,123/2,123 (`19_53_42`) common units
byte-for-byte against unmodified dumps (service `A00002`, `"조선중앙제2라지오방송"`, detection state `"signalling"`),
text checksums were not run, zero frames were sent to an audio decoder, and no audio quality claim is made. In offline
OpenWebRX checks (`pycsdr` workers and software-defined radio (SDR) configuration stubbed; `kcbs-receiver`, `SocketMonitor`,
and Node.js `MetaPanel.js` real), OpenWebRX+'s frozen `DrmMetaPanel.setIndicator` assigns Cascading Style Sheets (CSS)
class `drm-off` when `status` fields equal `0` OK, while receiver timestamps reflect the host Coordinated Universal Time
(UTC) clock (`rx_time_us`), `freq_hz` stays `0`, and `seq` tracks multiplex output frames per sync lock epoch.

The rules of the work, among them the two-person clean room and what each agent may read, are in the work plan
[`../docs/upstream-prep-plan-draft-2026-12-11.md`](../docs/upstream-prep-plan-draft-2026-12-11.md). No EVS source or
binary and no FDK-AAC (the Fraunhofer decoder of AAC, Advanced Audio Coding) goes into anything in this folder that is
distributed or proposed upstream.
