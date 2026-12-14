# DecDRM raw frame event

Local draft. Independently checked. [Accepted by the owner](../owner-decisions-step8-2026-12-14.md). Unsent.
[Scope and evidence](../upstream-proposal-checks.md#drafts-and-licence-evidence) ·
[KCBS-2](../glossary.md#kcbs-2) · [KCBX](../glossary.md#kcbx)

## Proposed message

DecDRM's `DataEvent::Raw` lacks the individual packet checks and frame
sequence. That makes it hard to tell which packets survived a damaged
Digital Radio Mondiale (DRM) frame.

I propose an optional raw frame event at the call to
`DataDecoder::push_frame_with_hint`, before packet filtering. With export
off by default, the ordinary call stays in place. When enabled, the observer
keeps the decoder's events and channel hint intact, even if writing fails.

For the Korean Central Broadcasting Station's KCBS-2 service, match the
raw application bytes and stream fields. Treat the service identifier
and label as metadata. Use the KCBX record format to save the original
728-byte main service channel records, including damaged packets.
Use frame numbers only if they count losses. Otherwise mark the observation
index as unreliable. This offline export needs no keys, model or codec.

With a simulated Rust caller, the observer matched service `123456` in
domain 1. It rejected `A00002` in domain 0.
In 11 synthetic comparisons, the `kcbsd` receiver produced identical group
files and counters from exports and direct dumps. DecDRM itself did not run.
Text checksums did not run. Zero frames reached an audio decoder.

Could the caller supply the raw application bytes alongside each frame?
