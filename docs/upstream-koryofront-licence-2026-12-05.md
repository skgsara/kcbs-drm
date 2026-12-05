# KoryoFront licence / derivation risk — upstream readiness (2026-12-05)

Fact-gathering desk study for the owner's upstream decision, **not a legal ruling**. Read-only; sealed
`contrib/kcbsdrm/reference|keys` untouched; nothing modified. Sources read: `docs/prior-art-2026-12-05.md`,
`docs/upstream-hosts-2026-12-05.md`, `docs/CREDITS.md`, `docs/NOTICE.md`, `examples/nov28/koryofront-review/README.md`,
`README.md`, in-tree code comments. Commissioned after the owner chose "investigate the KoryoFront licence first"
(2026-12-05) before any upstream code.

## The problem in one line

KoryoFront (`github.com/KoryoFront/kcbs2-drm-decode` @ `2fc071b`) — the original Python KCBS-2 decoder this
project builds on — **has no LICENSE file, so it is all-rights-reserved** (`docs/prior-art-2026-12-05.md:142-143`,
marked *(checked)*). Unlicensed third-party code cannot be relicensed or redistributed by us
(`docs/upstream-hosts-2026-12-05.md:189,234`). Of KoryoFront's 48 scripts, **26 are byte-identical in our
`scripts/`, 20 are present but modified, 2 are absent** *(checked; `prior-art:146`)*. (An earlier "45 identical"
figure is wrong.)

## What this does and does not block

**The good news: the single most load-bearing upstream file looks clean.** The text-tail key solver chosen for
`libkcbs-keys`, `scripts/group_text_keys.py` (429 ln), is self-contained (stdlib + numpy), post-dates KoryoFront's
Nov-28 snapshot, carries no KF attribution, and uses a distinct per-group method. So does the multi-receiver merge
`scripts/merge_transports.py` (61 ln, added 2026-12-05; its merge rule now lives in `scripts/group_store.py`, written
later the same day as a refactor of that file, so the two carry the same provenance and are treated together). These need only **relicensing consent from this repo's own
authors** (GPL-3.0-only → GPL-2.0-or-later/MIT), not KoryoFront.

**At risk — the on-path packet-salvage + assembly chain.** These share KoryoFront filenames/functions (inside the
46-file overlap) and are the main liability on the codec-free path:

| file | role on the shared-core path | KF derivation |
|---|---|---|
| `scripts/salvage_msc_packets.py` (202 ln) | L1 packet salvage + counter/coordinate assignment | shares KF name (nov28 review links KF's file); identical-or-modified unknown |
| `scripts/kcbs_decode_fast.py` (239 ln) | L1 group assembly (`assemble_frames`, `group_runs`) — *EVS-render parts off-path* | **confirmed modified** from KF (ours 10,644 B vs KF 19,571 B, *(checked)*) |
| `scripts/tail_fill_audit.py` (164 ln) | CRC + idle/fill detection; dependency of the two above | unclear |
| `scripts/parse_text_records.py` (244 ln) | L2 text parsing — **only the `extended=True` grammar block** is KF-ported; base parser is this repo's | partial |

**Off-path (not shipped, liabilities only if later used):** `scripts/recover_carousel_keys.py` (explicit KF port of
`recover_text_keys.py`) and `scripts/render_supported_nonidle.py`. The upstream key layer uses `group_text_keys.py`
instead, and audio rendering is the user-built EVS stage. **Clean/trivial:** `write_g192` in
`scripts/group_key_audit.py` (standard G.192), `scripts/native_text_records.py` (thin wrapper).

Note: `contrib/kcbsdrm/scripts/*` are **martynw's GPL-3.0** study, a *separate* exclusion problem, not KoryoFront.

## Clean-room replacement scope (if we rebuild rather than seek consent)

The format is fully documented in `docs/upstream-hosts-2026-12-05.md` (L1 contents, merge rules §3, C-ABI sketch),
so reimplementing **from the spec, not from KF source** is feasible and is already the planned Order-of-work step 2:

1. **Packet salvage + counter/coordinate assignment** (replaces `salvage_msc_packets.py` + the CRC/fill helpers in
   `tail_fill_audit.py`): CRC poly 0x1021 / init 0xFFFF / xor-out 0xFFFF, header `80 01 02 43`, DU CRC at
   `du[714:716]`, `phase = du[1]>>4`, counter big-endian in phase 0 at `du[664:668]`, conflicting-copy quarantine.
   ~250–350 ln C99.
2. **Transport / group assembly + 60-word extraction** (replaces only the assembly subset of `kcbs_decode_fast.py`):
   60 words in phase/cycle/position order, payloads at `7/40/73/106 + 131c`, mode byte at `du[2+c]`. ~100–150 ln.
3. **Text-record grammar** (only if the base of `parse_text_records.py` is found KF-derived): header
   `len=((b0&7)<<4)|(b1&0x0F)`, `seq=b1>>4`, last-flag `b0&0x20`, UTF-16LE, CRC-16, 0x00 pad, 0xBB fill. ~50–80 ln.
4. **G.192/MIME writer** — already clean; confirm authorship, no rewrite.

`group_text_keys.py`, `merge_transports.py` and `group_store.py`: no rewrite if confirmed clean — relicensing consent only.

## Open questions for the owner (decisions)

1. **Direction of copying is NOT established.** "Byte-identical" is symmetric — we may have copied KoryoFront,
   KoryoFront may have copied us, or both descend from martynw. The repo's prose presumes KF is upstream (the worse
   case), but there is a documented reverse case (KoryoFront republished *our* Nov-27 measured masks;
   `prior-art:175`) and the KF root-commit authorship is unresolved (GitHub credits martynw; the clone was shallow,
   unverified; `prior-art:150-153`). **Who authored the shared code decides whether permission is even
   KoryoFront's to give.**
2. **No per-file list of the 26 identical / 20 modified exists.** Needed to know exactly which on-path files are
   affected. Not reproduced here: the KoryoFront clone was in a prior session's scratch, not in this tree, and
   re-cloning all-rights-reserved code to diff it was out of scope — **the owner should decide whether to authorize
   a controlled diff.**
3. **Remedy:** seek KoryoFront's written permission / relicensing for the shared scripts, **or** clean-room
   reimplement the at-risk pieces in the scope above? (Contact is the owner's call.)
4. **Relicensing consent from *this* repo's own authors** for the clean on-path files (`group_text_keys.py`,
   `merge_transports.py`, `write_g192`, `native_text_records.py`): GPL-3.0-only → GPL-2.0-or-later/MIT.
5. **Confirm `parse_text_records.py`'s base grammar is original here** (it could itself be a modified KF file).
6. **A local KF clone outside the repo** is referenced by a test (`scripts/test_recover_carousel_keys.py:536` →
   `/home/user/quarantine/koryofront-2026-11-28/`). Not sealed, not opened. The owner may want it handled/removed so
   unlicensed code is not retained — **surfaced, not acted on.**

## Bottom line

The codec-free/key-free upstream path is **not blocked outright**: the key solver and merge look clean (consent
only), and the at-risk salvage/assembly chain has a documented spec and is a few hundred lines to clean-room
rebuild. The gating owner decisions are #1 (authorship/direction) and #3 (consent vs rebuild); #2 (the per-file
diff) informs both.
