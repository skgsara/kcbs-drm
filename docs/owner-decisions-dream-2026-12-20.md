# Owner confirmation of offline Dream demodulation, 2026-12-20 UTC

The owner reviewed the [offline Dream demodulator work](next-session-dream-2026-12-14.md) at commit
`021ee375b8a6a9be067fe3973e54ac7290406c5e` on branch `offline-dream-demod` and replied `"1.1 yes, accept"` and
`"1.2 sure, record, merge, and push"`. This decision authorises this confirmation record, a merge commit into `main`,
and pushing `main` to `origin`.

## What the owner confirmed

- [`upstream/kcbs-dream/README.md`](../upstream/kcbs-dream/README.md),
  [`upstream/kcbs-dream/PROVENANCE.md`](../upstream/kcbs-dream/PROVENANCE.md), and the minimal `KCBS_ENABLE_DEMOD=1`
  host hooks in [`upstream/kcbsd/`](../upstream/kcbsd/README.md). The build is layer 1 only (`KCBS_ENABLE_KEYS=0`),
  codec-free, and links only Fastest Fourier Transform in the West 3 (`libfftw3`) plus standard C/C++ runtime and math
  libraries against an external checkout of `Drm-tools/dream` at `7b38ce59637a588960f7f379ca36f1851f68ce6e` under
  `/tmp`. Default `KCBS_ENABLE_DEMOD=0` builds keep `demod: no`, and `upstream/kcbsd/Makefile` rejects combining
  `KCBS_ENABLE_KEYS=1` with `KCBS_ENABLE_DEMOD=1`.
- Independent round-2 verification in
  [`upstream/kcbs-dream/PARITY-PROVENANCE.md`](../upstream/kcbs-dream/PARITY-PROVENANCE.md) (`ACCEPTED`, `0` must,
  `0` should), covering GNU Compiler Collection (GCC) and Clang builds including full-binary AddressSanitizer,
  UndefinedBehaviorSanitizer, and LeakSanitizer checks, byte-exact 2026-03-16 recording parity (`210/210`, `267/267`,
  and `2,123/2,123` common units exact against unmodified dumps; service identifier `A00002`,
  `"조선중앙제2라지오방송"`, detection state `"signalling"`), `kcbsd --verify` on `S01` and `R01` to `R07` (`0` skips;
  `R07` pooled figures apply only to dump replay; keys-off replay cannot classify idle groups), and offline
  OpenWebRX+ (`9bfc9212`) and original OpenWebRX (`640c5b0b`) checks (ordinary Digital Radio Mondiale (DRM) keeps stock
  Dream; `pycsdr` workers and software-defined radio (SDR) configuration wrappers were stubbed).

## Disclosures and accepted limits

- Text checksums were not run, `0` frames were sent to an audio decoder, and no audio quality claim is made.
- The unintentional opening of `src/MSC/audiosuperframe.cpp` lines 1 to 30 in the external Dream checkout (a framing
  timing comment, closed immediately, unused, and neither compiled nor linked) recorded in
  [`upstream/kcbs-dream/PROVENANCE.md`](../upstream/kcbs-dream/PROVENANCE.md#accidental-exposures) is accepted.
- Known limits remain recorded: `rx_time_us` uses host `CLOCK_REALTIME` Coordinated Universal Time (UTC) microseconds
  (`dump_msc.cpp` supplies deterministic synthetic UTC timestamps), `freq_hz` stays `0`, intra-epoch `seq` counts Dream
  main service channel (MSC) multiplex output iterations per frame-sync lock epoch without an independent orthogonal
  frequency-division multiplexing (OFDM) frame clock check for silent intra-epoch skips, and pinned OpenWebRX+
  `DrmMetaPanel.setIndicator` assigns Cascading Style Sheets (CSS) class `drm-off` when `status` fields equal `0` OK.

## Standing gates

All six local proposals in [`upstream-proposal-checks.md`](upstream-proposal-checks.md) remain unsent. Each maintainer
contact still needs separate owner approval under [decision D8](owner-decisions-2026-12-11.md). Item 0 of
[`upstream-hosts-2026-12-05.md`](upstream-hosts-2026-12-05.md#order-of-work) still applies before sharing any Dream
hook externally. This decision leaves [milestone M1](M1-registered-report-2026-12-11.md) unchanged.
