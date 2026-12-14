<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# upstream: code and specifications meant for other receiver projects

Status: layer L1, `libkcbs-core`, layer-L2 specification and vectors, and `libkcbs-keys` reviewed and confirmed by the
owner on 2026-12-13 (rounds 29 and 30, agent C parity audit, L2 rounds 1 and 2, Step 5 parity audit). The independent
verifier accepted the step 6 receiver and wrapper. The [owner confirmed step 6](../docs/owner-decisions-step6-2026-12-14.md)
on 2026-12-14 UTC and [accepted the six local step 7 drafts](../docs/owner-decisions-step7-2026-12-14.md)
at `b9e2aaa`. This folder was started on 2026-12-11.

This folder holds the work that this project plans to offer to open receiver projects (Dream, DecDRM, OpenWebRX and
OpenWebRX+, KiwiSDR, OnAir): a C library that recovers the data units and EVS (Enhanced Voice Services) frames of
KCBS-2, the Digital Radio Mondiale (DRM) shortwave service of North Korea's Korean Central Broadcasting Station (KCBS),
without a key or a codec, and the formats and programs around it. Nothing here has been offered to anyone yet; each
contact needs the owner's approval, one by one.

| Folder | Holds | Licence | State on 2026-12-14 UTC |
|---|---|---|---|
| [`spec/`](spec/) | the specification; start at [`spec/README.md`](spec/README.md) | GPL-2.0-or-later (the GNU General Public License, version 2 or later), except four MIT files named there | confirmed by owner (L1 and L2); accepted by verifiers |
| [`vectors/`](vectors/) | the test vectors and the programs that make them | by the spec each vector tests; the programs GPL-2.0-or-later | confirmed by owner (L1 and L2); accepted by verifiers |
| [`libkcbs-core/`](libkcbs-core/) | the library, written from `spec/` and `vectors/` only | GPL-2.0-or-later | confirmed by owner; verified by agent C (parity and clean-room audit) |
| [`libkcbs-keys/`](libkcbs-keys/) | the key layer, behind `KCBS_ENABLE_KEYS` | GPL-2.0-or-later | confirmed by owner; verified by independent verifier (clean-room audit and development-group parity) |
| [`kcbsd/`](kcbsd/README.md) | The command-line receiver reads dumps and KCBX streams. Build with `KCBS_ENABLE_KEYS=1` for layer L2. The `kcbs-receiver` and `dream` entry points report `demod: no`. | GPL-2.0-or-later | [Verified](kcbsd/PARITY-PROVENANCE.md), confirmed by owner |
| [`evs-plugin/`](evs-plugin/README.md) | Users build the EVS wrapper locally with their own 3rd Generation Partnership Project (3GPP) decoder. This wrapper stays here and is never proposed upstream (D7). | MIT | [Verified with a mock decoder](evs-plugin/PARITY-PROVENANCE.md), confirmed by owner |
| [`adapters/`](adapters/) | Local drafts for six hosts. No live receiver or full host build. | The owner chose [terms per host](../docs/upstream-adapter-checks.md#decisions-and-test-scope). | [Independently verified for step 7](../docs/upstream-adapter-checks.md#independent-results), confirmed by owner |

The [owner accepted step 8](../docs/owner-decisions-step8-2026-12-14.md) at `41af022` after independent
review of the [six local proposals](../docs/upstream-proposal-checks.md). They need no keys or codec.
No proposal has been sent. Each contact needs separate owner approval under D8.
Both OpenWebRX modes reject the current `demod: no` build. Ordinary DRM still selects Dream.

The rules of the work, among them the two-person clean room and what each agent may read, are in the work plan
[`../docs/upstream-prep-plan-draft-2026-12-11.md`](../docs/upstream-prep-plan-draft-2026-12-11.md). No EVS source or
binary and no FDK-AAC (the Fraunhofer decoder of AAC, Advanced Audio Coding) goes into anything in this folder that is
distributed or proposed upstream.
