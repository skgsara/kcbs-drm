# KCBS receiver integration roadmap

The December 2 standalone receiver runs from a single broadcast IQ. On the two original recordings it produced 167.52 seconds of supported estimates on 3205 kHz and 195.14 seconds on 6140 kHz. Intelligible Korean broadcast speech and music quality equivalent to 25% EVS frame erasure remain open milestones. Since December 3, the same IQ also yields exact role-0 EVS words for about 94% of complete groups, through per-group text-tail keys; keyed speech scores 0.411 eSTOI. [December 3 handoff](handoff-2026-12-03.md) · [December 2 handoff and resume points](handoff-2026-12-02.md) · [IQ-only roadmap and current measurements](iq-only-roadmap.md) · [Original 3205 command and audio](../examples/receiver-control/fade-recovery/sample-clock/delivery/original-3205/README.md) · [Original 6140 command and audio](../examples/receiver-control/fade-recovery/sample-clock/delivery/original-6140/README.md)

The earlier handoffs record the receiver design and the mask-prediction benchmark used below. [November 28 receiver handoff](receiver-handoff-2026-11-28.md) · [November 30 benchmark](mask-benchmark-handoff-2026-11-30.md)

1. **KiwiSDR first.** Fork KiwiSDR, check out the fork locally, and add KCBS decoding to its DRM receiver. Test with recorded KCBS IQ and submit a pull request to the upstream project. [KiwiSDR upstream](https://github.com/jks-prv/KiwiSDR)
2. **Dream, after KiwiSDR.** Fork the Dream DRM receiver from SourceForge. Once the project owner creates the GitHub repository, bring the fork there and add KCBS decoding. [Dream upstream](https://sourceforge.net/projects/drm/)
3. **DecDRM.** Add KCBS decoding to DecDRM, verify it against the recorded samples, and submit a pull request to its upstream project. [DecDRM upstream](https://github.com/CasualArclamp/DecDRM)

For each receiver, report the service ID, text checksum results, and number of received EVS frames supplied to the audio decoder. The existing November examples provide reference packets, frame counts, and audio for comparison. [Reference decodes](november-2026.md)
