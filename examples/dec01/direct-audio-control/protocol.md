# Direct-byte audio control

This development experiment tests the stock EVS decoder with the 22 octets per frame that the conservative KCBS packet projection observes. It uses all nine synthetic A1 development encodes and their clean decodes. It assumes perfect RF receipt. No broadcast words, keystreams, text-derived bytes or held-out audio enter this measurement.

1. Keep the mode and directly carried payload octets in every frame. Set the other eleven octets to zero and submit the word with the good-frame indicator. This is a fixed substitute. The EVS bad-frame indicator erases an entire word.
2. For a negative control, shuffle the 21 observed payload octets together across frames sharing the same mode octet within each source, with fixed seed 20261201. Preserve mode order and the zero substitution. Report the fraction of moved indices.
3. Decode continuously with the existing A1 tools and compare with each clean decode. Report speech eSTOI, low-band log spectral distance and the fraction of clipped PCM samples. Use each source's pre-existing erasure calibration for equivalent low-band log spectral distance. Report values beyond the calibration as above 75%.
4. Report paired differences against the shuffle and equal-source medians. The receiver milestone still requires less than 25% equivalent erasure within its registered scope. A positive difference against the shuffle alone does not establish usable audio. This control has a different input contract from the text-supported A1 baseline. It cannot claim the registered committed-byte gain.

Only consider a broadcast listening experiment if both speech and music median low-band equivalent erasure are below 25% and median speech eSTOI exceeds the published 0.4903 donor baseline. Otherwise, retain the current verified-word receiver output.
