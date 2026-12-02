"""Enumerate two public Boolean TCX controls compatible with the supplied direct octets."""
import numpy as np

INDEX_WIDTHS = (2, 3, 4, 5, 8)
ACELP_MODES = frozenset((*range(0x50, 0x54), *range(0x58, 0x5c), *range(0x60, 0x64)))
DIRECT = np.arange(33) % 3 != 1


def previous_core(mode):
    if mode in ACELP_MODES:
        return 0
    if 0xfc <= mode <= 0xff:
        return 1
    return None


def options(word, observed, position):
    octet, offset = divmod(position, 8)
    if not observed[octet]:
        return (0, 1)
    return ((int(word[octet]) >> (7-offset)) & 1,)


def possibilities(word, observed, previous=None):
    """Yield public syntax (context position, IGF position, context on, all-zero) possibilities."""
    if word.shape != (33,) or observed.shape != (33,) or np.any(observed & ~DIRECT):
        raise ValueError('Expected an ordinary direct-only 33-column word')
    if not observed[0] or int(word[0]) < 0xfc:
        return
    cores = (0, 1) if previous is None else (previous,)
    if any(core not in (0,1) for core in cores):
        raise ValueError('Invalid previous-core class')
    for ltp_start in (51, 52):
        for ltp in options(word, observed, ltp_start):
            start = ltp_start + 1 + 11*ltp
            for core in cores:
                mapping = options(word, observed, start) if core else (0,)
                for enabled in mapping:
                    widths = INDEX_WIDTHS if enabled and ltp else (8,) if enabled else (0,)
                    for width in widths:
                        pos = start + core + width
                        for all_zero in options(word, observed, pos):
                            yield start, pos, enabled, all_zero


def domain(word, observed, previous=None):
    value = 0
    for _, _, enabled, all_zero in possibilities(word, observed, previous):
        value |= 1 << (2*enabled + all_zero)
    return value


def exact(mask, field):
    states = [i for i in range(4) if mask & (1<<i)]
    vals = {s >> 1 if field == 'context' else s & 1 for s in states}
    return vals.pop() if len(vals) == 1 else -1
