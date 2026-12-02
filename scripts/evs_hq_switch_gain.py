"""Direct synthesis parameters in a 13.2 kbps SWB ACELP-to-HQ switch word."""

import numpy as np


def hq_switch_gain(word, known):
    """Return the transmitted signed, linear BWE gain when both required octets are direct.

    The FA header signals SWB low-rate HQ switching from a 12.8 kHz ACELP core.
    TS 26.443 acelp_core_switch_enc.c writes IND_CORE_SWITCHING_AUDIO_GAIN after
    the delay index. It occupies the final six bits of this 264-bit word.
    acelp_core_switch_dec.c reads it with NOOFGAINBITS1 and usdequant.
    """
    if len(word) != 33 or len(known) != 33:
        raise ValueError("expected 33 EVS octets and 33 direct-octet flags")
    if not (known[0] and known[32]) or word[0] != 0xfa:
        return None
    index = int(word[32]) & 0x3f
    # Match the single-precision usdequant() on [-2.5, 2.5].
    gain = np.float32(index) * np.float32(5 / 63) - np.float32(2.5)
    return dict(switch_bwe_gain_index=index, switch_bwe_gain=float(gain))


def hq_switch_fields(word, known):
    """Report each switch field independently when its octets were directly received."""
    fields = hq_switch_gain(word, known) or {}
    if known[0] and word[0] == 0xfa and known[26]:
        # FA's switching subframe starts at bit 199 with a ten-bit absolute
        # pitch index. Bit 209 selects LOW_PASS (0) or FULL_BAND (1) in lp_exc_d.c.
        fields["switch_excitation_filter"] = "bypass" if int(word[26]) & 0x40 else "low_pass"
    return fields
