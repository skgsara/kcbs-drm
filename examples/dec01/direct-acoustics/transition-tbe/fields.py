"""Conservative SWB transition TBE index domains from physically observed word bits."""
import numpy as np

# Zero-based MSB-first bit position in the entire 264-bit primary word.
CLASS_START = {1:233, 2:232, 3:230, 4:227, 64:231, 128:227, 192:233}
MODE_CLASSES = {0x60:(64,128,192), 0x61:(2,3,4), 0x62:(1,), 0x63:(1,)}
WIDTHS = {'shape':5, 'frame':5, 'q0':4, 'q1':4, 'q2':3, 'q3':3, 'q4':3, 'mirror':2, 'grid':2}


def domains(word, observed):
    """Map each named field to a bitset of possible integers. Empty map means no safe mode."""
    if word.shape != (33,) or observed.shape != (33,):
        raise ValueError('Expected one 33-octet word and an octet observation mask')
    if not observed[0] or int(word[0]) not in MODE_CLASSES:
        return {}
    possible_starts = {CLASS_START[tc] for tc in MODE_CLASSES[int(word[0])]}
    direct = np.unpackbits(np.where(observed, word, 0).astype(np.uint8))
    visible = np.repeat(observed, 8)
    result = {}
    offset = 0
    for field, width in WIDTHS.items():
        union = 0
        for start in possible_starts:
            value, mask = 0, 0
            for bit in range(start+offset, start+offset+width):
                mask = (mask << 1) | int(visible[bit])
                value = (value << 1) | int(direct[bit])
            for possible in range(1 << width):
                if possible & mask == value:
                    union |= 1 << possible
        result[field] = union
        offset += width
    return result


def consistent_bits(domain, width):
    """Known-value/known-mask pair, using ordinary MSB-first integer index notation."""
    full = (1 << width)-1
    ones, zeros = full, full
    for value in range(1 << width):
        if domain & (1 << value):
            ones &= value
            zeros &= ~value
    return ones, (ones | zeros) & full
