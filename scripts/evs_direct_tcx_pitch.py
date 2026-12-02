"""Guaranteed 12.8 kHz TCX-LTP period intervals from directly received SWB word octets."""
from math import floor, log2


def _lag(index):
    # TS 26.443 tcx_ltp_decode_params(), PIT_{MIN,FR2,FR1}_12k8 and pit_res_max=4.
    if index < (121-29)*4:
        return 29 + index/4
    if index < (121-29)*4 + (154-121)*2:
        return 121 + (index-368)/2
    return 154 + index-434


def tcx_ltp_pitch_fields(word, known):
    """Describe the two legal pitch intervals only if both observed LTP flags are on.

    The short/long keys refer to one-/two-bit overlap signalling. Intervals
    are inclusive. The gain bits lie in unavailable octet 7 in both layouts.
    """
    if not known[0] or not 0xfc <= int(word[0]) <= 0xff or not known[6]:
        return {}
    b6 = int(word[6])
    if b6 & 0x18 != 0x18:
        return {}
    # MSB-first pitch begins at physical word bit 52 or 53. Its first four
    # or three bits are fully direct. Preserve all as-yet-unobserved suffixes.
    short = (b6 & 15) << 5
    long = (b6 & 7) << 6
    fields = {}
    for layout, low, high in (("short", short, short+31), ("long", long, long+63)):
        t0, t1 = _lag(low), _lag(high)
        fields[layout + "_index"] = (low, high)
        fields[layout + "_lag_samples"] = (t0, t1)
        fields[layout + "_hz"] = (12800/t1, 12800/t0)
    hz0 = min(fields["short_hz"][0], fields["long_hz"][0])
    hz1 = max(fields["short_hz"][1], fields["long_hz"][1])
    fields["span_semitones"] = 12*log2(hz1/hz0)
    low_oct = floor(log2(hz0/16.3515978312874))
    high_oct = floor(log2(hz1/16.3515978312874))
    if low_oct == high_oct:
        fields["scientific_pitch_octave"] = low_oct
    return fields
