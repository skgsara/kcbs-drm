# recordings/

This folder holds three KiwiSDR IQ recordings of KCBS-2 on 3,205 kHz, made on 2026-03-16 by the HL5NTR receiver in Daegu. The file names give the start times 19:49:43, 19:51:14 and 19:53:42 UTC. Martyn bundled the three recordings ([docs/CREDITS.md](../docs/CREDITS.md#recordings)). [build/README.md](../build/README.md#check-the-receiver-on-a-bundled-capture) uses the first one to check a Dream build. The front page's [March quickstart](../README.md#play-or-render-the-bundled-1906-recording) passes all three to its decode command. Their MSC dumps are in [dumps/](../dumps/README.md).

## Status

This folder holds dated records: capture data of 2026-03-16. The three recordings are not edited. No commit has changed them since the first commit of the repository on 2026-11-27.

- The folder has no child folders. No file here is frozen, registered or pinned by a manifest.
- Files under `examples/` record the sha256 of each recording: 7 files for each of the two shorter recordings and 19 files for the 19:53:42 recording. [sample-clock/transfer/inputs.json](../examples/receiver-control/fade-recovery/sample-clock/transfer/inputs.json) records all three. [march-signon/reception.json](../examples/dec01/direct-acoustics/march-signon/reception.json) records the 19:53:42 recording.

## Contents

The lengths and the nominal sample rate of 12 kHz are from [sample-clock/transfer/inputs.json](../examples/receiver-control/fade-recovery/sample-clock/transfer/inputs.json). The sizes are file sizes in bytes. The three files have the same date, so they are in order of start time.

| File | Date | What it holds |
|---|---|---|
| [hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000_iq.wav](hl5ntr.ddns.net_2026-03-16T19_49_43Z_3205.000_iq.wav) | 2026-03-16 | Is an 87.25 s IQ WAV at 12 kHz (4,194,348 bytes) that starts at 19:49:43 UTC. The example in build/README.md demodulates its first 45 s to check a Dream build. |
| [hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000_iq.wav](hl5ntr.ddns.net_2026-03-16T19_51_14Z_3205.000_iq.wav) | 2026-03-16 | Is a 111.74 s IQ WAV at 12 kHz (5,373,996 bytes) that starts at 19:51:14 UTC. |
| [hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav](hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav) | 2026-03-16 | Is a 910.12 s IQ WAV at 12 kHz (43,712,556 bytes) that starts at 19:53:42 UTC. [march-tone/](../examples/dec01/direct-acoustics/march-tone/README.md) studies the stationary tone at 20-80 s on the broadcast's native timeline, and [march-signon/](../examples/dec01/direct-acoustics/march-signon/README.md) the encoder activity after 220 s on that timeline. The offset from that timeline to the start of the file is not known. |
