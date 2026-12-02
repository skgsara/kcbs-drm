"""Exact high-band extension fields in ordinary 13.2 kb/s SWB HQ_HARMONIC words."""

# Decoder float32 results of pow(10.0, gain_table_SWB_BWE[index]).
NONTONAL_GAIN = (0.3981071710586548, 1.258925437927246, 3.981071949005127, 12.589254379272461)


def hq_harmonic_suffix(word, known):
    """Read the two lag selectors and gain when mode and final word octet are received."""
    if not known[0] or word[0] != 0xF9 or not known[32]:
        return None
    tail = int(word[32])
    index = tail & 3
    return dict(lag_0=(tail >> 3) & 1, lag_1=(tail >> 2) & 1,
                gain_index=index, noise_amplitude_gain=NONTONAL_GAIN[index])
