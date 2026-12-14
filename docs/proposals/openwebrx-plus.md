# OpenWebRX+ external receiver mode

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2)

## Proposed message

OpenWebRX+ uses Dream for Digital Radio Mondiale (DRM). It can list the
Korean Central Broadcasting Station's KCBS-2 data service without playing it.

I propose a separate `kcbs` mode in the registry and process factory.
Keep Dream for ordinary DRM. List the new mode only if a user-installed
`kcbs-receiver --version` succeeds with `demod: yes` on its first line.
Check again before starting the process. The current build reports
`demod: no`, so the mode stays unavailable.

The process would take 48 kHz in-phase and quadrature samples and return
48 kHz stereo pairs. Both use signed 16-bit values. The output would be
silence at this stage. `HdStereo` would select the stereo path. The panel
would get service status over a per-instance Unix socket. Recognition
stays in the receiver.
The mode requests no keys or codec. The current receiver produces no audio.

The host feature check and factory rejected the real build. With a simulated
positive process and substitute workers, the host monitor reconnected to a
local socket. The test server sent simulated service identifiers `A00002`
and `123456`. No full host ran. The tests did not measure update timing or
process samples. Text checksums did not run. Zero frames reached an audio
decoder.

Would you reuse the DRM service panel for this separate mode?
