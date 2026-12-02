"""Direct gains, noise filling and long-term prediction in 13.2 kb/s SWB TCX20."""


def tcx_envelope_fields(word, known):
    """Read only the mode and direct word octets 5 and 6 (zero-based).

    Return index bounds and exact bit masks for the seven-bit initial gain and
    three-bit noise-fill index. A complete invariant index also has its own
    key. The LTP enable flag is reported only when both overlap layouts agree.
    """
    if not known[0] or not 0xfc <= int(word[0]) <= 0xff or not known[6]:
        return {}
    b6 = int(word[6])
    fields = {}
    if known[5]:
        b5 = int(word[5])
        # In this profile the 31-bit LSF payload follows a one- or two-bit
        # overlap code. The seven gain-index bits start at bit 41 or 42.
        early, late = b5 & 127, ((b5 & 63) << 1) | (b6 >> 7)
        fields.update(gain_index_low=min(early, late), gain_index_high=max(early, late))
        invariant = ~(early ^ late) & 127
        if invariant:
            fields.update(gain_index_known_mask=invariant, gain_index_known_value=early & invariant)
        if early == late:
            fields["gain_index"] = early
    # Noise filling follows at 48 or 49. The LTP on/off follows at 51 or 52.
    early, late = b6 >> 5, (b6 >> 4) & 7
    fields.update(noise_index_low=min(early, late), noise_index_high=max(early, late))
    invariant = ~(early ^ late) & 7
    if invariant:
        fields.update(noise_index_known_mask=invariant, noise_index_known_value=early & invariant)
    if early == late:
        fields.update(noise_index=early, noise_filling_factor=early * 0.75 / 8.)
    ltp_early, ltp_late = (b6 >> 4) & 1, (b6 >> 3) & 1
    if ltp_early == ltp_late:
        fields["ltp_enabled"] = ltp_early
    return fields
