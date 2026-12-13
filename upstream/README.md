<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# upstream: code and specifications meant for other receiver projects

Status: layer L1, `libkcbs-core`, and layer-L2 specification and vectors reviewed and confirmed by the owner on
2026-12-13 (rounds 29 and 30, agent C parity audit, L2 rounds 1 and 2); `libkcbs-keys` verified by independent
verifier (0 parity mismatches), pending owner review. The folder was started on 2026-12-11.

This folder holds the work that this project plans to offer to open receiver projects (Dream, DecDRM, OpenWebRX and
OpenWebRX+, KiwiSDR, OnAir): a C library that recovers the data units and EVS (Enhanced Voice Services) frames of
KCBS-2, the Digital Radio Mondiale (DRM) shortwave service of North Korea's Korean Central Broadcasting Station (KCBS),
without a key or a codec, and the formats and programs around it. Nothing here has been offered to anyone yet; each
contact needs the owner's approval, one by one.

| Folder | Holds | Licence | State on 2026-12-13 |
|---|---|---|---|
| [`spec/`](spec/) | the specification; start at [`spec/README.md`](spec/README.md) | GPL-2.0-or-later (the GNU General Public License, version 2 or later), except four MIT files named there | confirmed by owner (L1 and L2); accepted by verifiers |
| [`vectors/`](vectors/) | the test vectors and the programs that make them | by the spec each vector tests; the programs GPL-2.0-or-later | confirmed by owner (L1 and L2); accepted by verifiers |
| [`libkcbs-core/`](libkcbs-core/) | the library, written from `spec/` and `vectors/` only | GPL-2.0-or-later | confirmed by owner; verified by agent C (parity and clean-room audit) |
| [`libkcbs-keys/`](libkcbs-keys/) | the key layer, behind `KCBS_ENABLE_KEYS` | GPL-2.0-or-later | verified by independent verifier (clean-room audit and development-group parity); pending owner review |
| `kcbsd/` | the command-line receiver and `kcbs-receiver` | GPL-2.0-or-later | not started |
| `evs-plugin/` | the EVS plug-in wrapper that users build with the EVS decoder of the 3GPP (3rd Generation Partnership Project); never proposed upstream | MIT | not started |
| `adapters/<host>/` | glue for each host | the host's licence, decided per host | not started |

The rules of the work, among them the two-person clean room and what each agent may read, are in the work plan
[`../docs/upstream-prep-plan-draft-2026-12-11.md`](../docs/upstream-prep-plan-draft-2026-12-11.md). No EVS source or
binary and no FDK-AAC (the Fraunhofer decoder of AAC, Advanced Audio Coding) goes into anything in this folder that is
distributed or proposed upstream.
