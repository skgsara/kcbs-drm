# Dream export for unsupported packet streams

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2) · [KCBX](../glossary.md#kcbx)

## Proposed message

Dream checks packets and assembles data units even when it has no handler
for the application. The assembled units alone cannot show which packets
failed their checks.

I propose a one-run option, `--export-unsupported SOURCE NEW_FILE`, in
`CSettings::ParseArguments`. Leave it off by default. In
`CDataDecoder::ProcessDataInternal`, copy the selected unsupported packet
stream before packet checks. Keep damaged packets, other packet identifiers
on that stream and the raw service description channel type 5 application
bytes. Flag sequence numbers that cannot account for losses. Continue ordinary
Digital Radio Mondiale (DRM) processing even if the file write fails.

The KCBX record format preserves each 728-byte main service channel record
for the Korean Central Broadcasting Station's KCBS-2 service. Export works
for any unsupported packet application. At replay, `kcbsd` checks signalling
and treats the identifier and label as metadata. Service `123456` matched in domain 1.
Service `A00002` failed in domain 0.

The tests simulated Dream. In 11 synthetic comparisons, the receiver
produced identical group files and counters from exports and direct dumps.
Synchronous writes may block. No keys or codec are needed. Text checksums
did not run. Zero frames reached an audio decoder.

Would you accept a per-run file option for this offline use?
