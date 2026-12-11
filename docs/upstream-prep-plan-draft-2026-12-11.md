# Upstream preparation: draft work plan (2026-12-11)

Status: draft, not reviewed and not decided. It was written at the end of the session that produced the M1 Registered
Report, before the owner moved upstream preparation to a later session. The session that starts upstream preparation
reviews it first and brings any change of plan to the owner.

It follows owner decisions D6 to D8 (M1 report section 10;
[`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md)), the architecture in
[`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md), and the licence desk study
[`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md). Codec-free and key-free first
(D7). No maintainer contact before the shared core is tested (D8), and no external issue or PR and nothing pushed
outside this repository without the owner's approval (standing rule). Heavy build and test runs pause while a recorder
runs (the owner's rule beside A7; no recording is scheduled).

## Where the new code lives

- `upstream/spec/`: the interface and format specification, written by the spec side only. GPL-2.0-or-later, except
  `KCBX.md` and `kcbx.h` (MIT).
- `upstream/vectors/`: synthetic test vectors and their generator (spec side), with expected outputs. Vectors from
  black-box runs of the in-tree tools are marked as such.
- `upstream/libkcbs-core/`: C99, no dependencies, GPL-2.0-or-later (implementer side only).
- `upstream/libkcbs-keys/`: C99 port of `scripts/group_text_keys.py` (that file is now also offered under GPL-2.0-or-later),
  behind `KCBS_ENABLE_KEYS`; the character model stays an external file.
- `upstream/kcbsd/`: the source-agnostic receiver (CLI first: dumps and KCBX in; G.192/MIME, text, status JSON and
  KCBX out). RSCI input next.
- `upstream/evs-plugin/`: the MIT shim source for the user-built EVS stage (no 3GPP file in the tree).
- `upstream/adapters/<host>/`: thin adapter drafts, kept in this repository until the owner approves each contact.
- `core/` stays frozen (GPL-3.0-only, single-agent clean room); nothing is copied from it.

## Two-person clean room (D6)

- Spec side (agent A): reads this repository's documents, `core/SPEC.md` and `core/PROVENANCE.md` (black-box
  behaviour, no code), `scripts/group_text_keys.py`, `scripts/merge_transports.py` and `scripts/group_store.py`
  (which the KoryoFront desk study says look clean), and the `write_g192` function of `scripts/group_key_audit.py`
  (which the study calls clean and trivial); runs
  `scripts/salvage_msc_packets.py` and the other fenced tools only as black boxes. Never reads the fenced sources,
  `contrib/kcbsdrm`, anything from KoryoFront, PWxDev's `core/*.cpp` or `core/*.c` of this repository. Writes the
  spec, the vectors and a provenance file.
- Implementer side (agent B, fresh): reads only `upstream/spec/` and `upstream/vectors/`; writes the C code and
  its tests and a provenance file listing everything it read.
- Verifier (agent C, fresh): checks parity of the C build against the black-box oracle on the bundled dumps and
  vectors, and audits the provenance statements.
- Every snapshot is labelled WIP (unreviewed) until a verifier accepts it.

## Order

1. onair desk study, matching `docs/upstream-hosts-2026-12-05.md` (integration point, licence fit, reach,
   maintainer), plus whether UberSDR deserves a kcbsd input adapter or a host entry (PWxDev review note, section 2).
2. Spec and vectors (A): `kcbs.h` ABI v1, KCBX wire format, status JSON (a superset of Dream 2.2), the
   `kcbs-receiver` process contract, the EVS plug-in ABI, and the L1 format: CRC, packets, units, salvage, merge,
   quarantine, the 60-word extraction, G.192/MIME.
3. libkcbs-core (B), then parity (C) on `dumps/*.msc.bin` and the vectors.
4. libkcbs-keys: port and parity against `group_text_keys.py` on development groups (no sealed data).
5. kcbsd CLI on L1 and L2; status JSON; KCBX; G.192/MIME out.
6. Thin adapter drafts per host, in this repository only.
