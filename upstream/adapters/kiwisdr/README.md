<!-- SPDX-License-Identifier: GPL-2.0-or-later -->
# KiwiSDR service notice

[Independently verified](PARITY-PROVENANCE.md) for local tests.
The [owner accepted step 7](../../../docs/owner-decisions-step7-2026-12-14.md) at `b9e2aaa`.

[Target and licence evidence](PROVENANCE.md).
The [KCBS-2](../../../docs/glossary.md#kcbs-2) notice runs in a simulated
service row. It needs only the [layer 1 library](../../libkcbs-core/README.md).

## Where it fits

1. At the embedded Dream receiver's `DataEntityType5`, retain the validated
   service description channel (SDC) type 5 entity before the parser skips five
   application bits. Keep the two header bytes, starting at the length field.
   A zero user application identifier alone cannot establish two zero bytes.
2. For each current service, pair those bytes with the same stream's type 0
   part lengths and the fast access channel service identifier and data flag.
   Supply the current short identifier and stream index independently.
   Use one signalling configuration throughout. On a retune, a missing entity
   or loss of sync, clear the snapshot.
3. Call `kiwi_notice::notice(row)` from [notice.hpp](notice.hpp) once per
   service row. Display its static string in an optional notice field. A null
   result clears that field. Keep the host's original label, identifier and
   handlers in either case. The function borrows the bytes only during the call.

The [match rule](../../spec/L1-FORMAT.md#42-the-match-rule) comes from
`kcbs_is_kcbs2()`. No change to KiwiSDR glue, the station list, export or audio
is part of this draft.

## Check the notice

From the project root, follow the [recorder and output rules](../../../docs/upstream-adapter-checks.md#local-checks).
After the core build, run this command in the same shell.

```sh
filtered python3 -I -B upstream/adapters/kiwisdr/check.py "$D/core/libkcbs-core.a"
```

[check.py](check.py) packs the 14 frozen [detection cases](../../vectors/detect/)
as type 5 entities. It also checks a fixed byte sequence, wrong row associations,
truncation, a station change and a nonzero prefix with the same 11-bit
identifier. [panel.cpp](panel.cpp) prints the identifier and notice for each
snapshot. This tests the real library with synthetic signalling. It does not
run the KiwiSDR server or browser.
