"""Observed amplitude corrections for the four highest allocation ranks in ordinary HQ."""


GAIN = {
    "long": (float.fromhex("0x1.e618p-1"), float.fromhex("0x1.0dacp+0")),
    "short": (float.fromhex("0x1.8adp-1"), float.fromhex("0x1.4bfcp+0")),
}


def from_tail(mode, tail):
    """Return conservative bounds with rank 0 the highest bit-allocation rank.

    Mode and the final octet must both be received. Missing earlier octets do
    not enter this function. The undecoded NORMAL BWE suffix is 0 to 6 bits.
    """
    if mode == 0xf9:
        layouts = [("long", 4)]
    elif mode == 0xf8:
        layouts = [("long", n) for n in range(7)] + [("short", 0)]
    else:
        return None
    individual = [set() for _ in range(4)]
    gain_values = [set() for _ in range(4)]
    positive_counts = []
    for shape, length in layouts:
        minimum = maximum = 0
        for rank in range(4):
            # The highest rank appears last; only positions within the final
            # octet have a known value for this broadcast projection.
            shift = length + rank
            possible = ((tail >> shift & 1),) if shift<8 else (0,1)
            minimum += min(possible)
            maximum += max(possible)
            individual[rank].update(possible)
            gain_values[rank].update(GAIN[shape][v] for v in possible)
        positive_counts.extend((minimum,maximum))
    return dict(selectors=[next(iter(s)) if len(s)==1 else -1 for s in individual],
                gains=[[min(g),max(g)] for g in gain_values],
                positive_count=[min(positive_counts),max(positive_counts)])


def ranks_from_words(words, known):
    if not known[0] or not known[32]:
        return None
    return from_tail(int(words[0]),int(words[32]))
