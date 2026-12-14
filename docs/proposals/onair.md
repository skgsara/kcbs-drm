# OnAir recognition and logical frame export

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2) · [KCBX](../glossary.md#kcbx)

## Proposed message

In OnAir 5.1, `dabUserApp()` checks domain 0. The Korean Central
Broadcasting Station's KCBS-2 data service uses raw domain 1. The public
stream callback lacks the raw fields needed to recognise this service.

I propose an observer at `DrmReceiver::Impl::onLogical`, before application
dispatch. Pair the selected logical frame with current service and stream
signalling. Check for raw domain 1 along with the application bytes,
packet fields and stream lengths. Keep the service identifier and label
as metadata. Leave the global mapping and ordinary Digital Radio Mondiale
(DRM) handling alone.

By default the observer only reports a match. On request it would save
each original 728-byte main service channel record in a KCBX file.
Callback order cannot count lost frames, so mark that sequence unreliable.
No keys, text decoding or audio are involved.

With simulated callbacks, service `123456` matched in domain 1.
Service `A00002` failed the check in domain 0.
The `kcbsd` receiver replayed three synthetic records. Known frame positions
gave one complete group, just as in direct replay. Callback order alone
gave none. No OnAir build or display ran. Text checksums did not run.
Zero frames reached an audio decoder.

Can `onLogical` supply frame positions that account for missed frames?
