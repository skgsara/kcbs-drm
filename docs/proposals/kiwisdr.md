# KiwiSDR service notice

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2)

## Proposed message

KiwiSDR's embedded Dream receiver treats the Korean Central Broadcasting
Station's KCBS-2 data service as unsupported. A listener can see a service
label without knowing why there is no audio.

I propose a "KCBS-2 data service" notice beside the existing label in the
Digital Radio Mondiale (DRM) panel. At `DataEntityType5`, keep the raw
application bytes before the parser skips five bits. Check them with the
packet fields and lengths for the same stream. The service identifier and
label are metadata. Clear the notice on a retune, loss of sync or a failed
match. Ordinary services keep their current display and handlers.

The real detector passed all 14 signalling cases with a simulated panel.
The panel showed the notice for service `123456` in domain 1.
It stayed clear for `A00002` in domain 0. No server or browser ran.
The notice needs no keys or codec. It changes no station entries and
exports nothing. Text checksums did not run. Zero frames reached an audio
decoder.

Would a notice in the existing service row be useful even without playback?
