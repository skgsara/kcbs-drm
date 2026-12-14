# External receiver mode for original OpenWebRX

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2)

## Proposed message

OpenWebRX uses Dream for Digital Radio Mondiale (DRM) and delivers mono
audio to its client. I propose a separate `kcbs` mode for the Korean Central
Broadcasting Station's KCBS-2 service. Ordinary DRM would still use Dream.

List the mode only when a user-installed `kcbs-receiver --version`
succeeds with `demod: yes` on its first line. Have the factory repeat the
check before creating the chain. The current receiver reports `demod: no`
and produces no audio. Both the feature check and factory rejected it.

The process would take 48 kHz in-phase and quadrature samples and return
48 kHz stereo pairs. Both use signed 16-bit values. The output would be
silence at this stage. The host's `Downmix` worker would then convert the
stereo pairs to mono for the `HdAudio` client path. This port omits the
optional status socket.
Recognition stays in the receiver. The mode requests no keys or codec.

The host registry, feature check and factory ran with a simulated positive
process and substitute workers. The tests checked the connections without
running the full host or converting samples. No service identifier was
available. Text checksums did not run. Zero frames reached an audio decoder.

Would the existing mono client path suit a separate mode without a status feed?
