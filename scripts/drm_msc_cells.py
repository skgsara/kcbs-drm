"""Read Dream MSC observer blocks, combine equalized cells and run the stock 16-QAM decoder.

This is a library module with no command line. The observer blocks hold the deinterleaved,
equalized MSC cells that the MSCObs1 observer patch records at the input of Dream's channel
decoder. The format is described in examples/nov28/same-6140-1232/diversity/observer/README.md.

read_blocks(raw) parses the bytes of an MSCObs1 trace (cells.bin). The trace starts with the
8 bytes "MSCObs1\\n". Each block has 28 little-endian int32 header fields, one float64 triple per
cell (real part, imaginary part, reliability) and ceil(bits / 8) bytes of original hard decisions.
Block indices must count up from 0. The cell count must be from 1 to 99,999 and the bit count from
1 to 999,999. A bad or truncated trace raises ValueError. The result is a list of Block objects.
Block.geometry() returns the header without the callback ordinal (index 0), the receiver frame ID
(index 10) and the SNR (index 27).

combine(left_block, right_block, cell_shift) combines the cells of two receivers. A cell is usable
when its values are finite and its reliability is above 0 and below 1e30. Each usable cell gets
the weight S * r**2 / mean(r**2). S is the block SNR as a power ratio, r is the cell reliability,
and the mean runs over the usable cells of the block. The observer stores the block SNR in
millidecibels at header index 27. The right block is rolled by -cell_shift cells first. The result
is the weighted mean of the two cells, with the square root of the summed weight as its
reliability. A cell that neither receiver supplies gets reliability 3.4e38, Dream's
ERASURE_TAG_VALUE.

decode(executable, items) runs the native 16-QAM channel decoder on (block, cells) pairs. It
sends at most 16 pairs per decoder run to limit the application and subprocess buffers for longer
observations. For each pair it writes 15 little-endian int32 header values (indices 1 to 4, 6, 7,
11 and 18 to 25) and the cells as float64 to the decoder's stdin. It splits the decoder's stdout
by each block's hard-decision length. Header index 5 must be 1, the standard 16-QAM mapping.
ValueError is raised if it is not, or if the decoder output length differs from the declared
block sizes. A decoder failure raises subprocess.CalledProcessError.

Inputs: the bytes of an MSCObs1 trace, Block objects, and the path of the decoder executable. The
decoder is built from examples/nov28/same-6140-1232/diversity/fusion/harness.mk.

Outputs: return values only. The module writes no files and prints nothing.

Used by:
examples/nov28/same-6140-1232/diversity/fusion/combine.py imports read_blocks, combine and decode
for the 12:32 UTC development comparison. Its results are in README.md in that folder.
examples/dec05/soft-combining/PLAN.md, section "Frozen pieces", names drm_msc_cells.combine as
the combining rule (weights = block SNR times channel gain squared, cell shift 0).
examples/dec05/soft-combining/soft_dec04.py imports Block, combine and decode. test_soft_dec04.py
in the same folder imports Block.
scripts/observe_drm_iq.py imports read_blocks.
Tests: scripts/test_drm_diversity.py checks read_blocks and combine.
"""
from dataclasses import dataclass
import struct
import subprocess

import numpy as np


HEADER = struct.Struct("<28i")


@dataclass
class Block:
    header: tuple
    cells: np.ndarray
    hard: bytes

    def geometry(self):
        # Disregard callback ordinal, current receiver frame ID and SNR.
        return self.header[1:10] + self.header[11:27]


def read_blocks(raw):
    if raw[:8] != b"MSCObs1\n":
        raise ValueError("unsupported MSC observer format")
    offset = 8
    blocks = []
    while offset < len(raw):
        if len(raw) - offset < HEADER.size:
            raise ValueError("truncated observer header")
        h = HEADER.unpack_from(raw, offset)
        offset += HEADER.size
        count, bits = h[1:3]
        if h[0] != len(blocks) or not 0 < count < 100000 or not 0 < bits < 1000000:
            raise ValueError("invalid observer block index or dimensions")
        cells = np.frombuffer(raw, dtype="<f8", count=count * 3, offset=offset).reshape(count, 3)
        offset += count * 24
        size = (bits + 7) // 8
        hard = raw[offset:offset + size]
        if len(hard) != size:
            raise ValueError("truncated observer hard decisions")
        offset += size
        blocks.append(Block(h, cells, hard))
    return blocks


def decode_batch(executable, items):
    payload = bytearray()
    for block, cells in items:
        h = block.header
        if h[5] != 1:
            raise ValueError("expected the standard 16-QAM mapping")
        params = (h[1], h[2], h[3], h[4], h[6], h[7], h[11], *h[18:26])
        payload.extend(struct.pack("<15i", *params))
        payload.extend(np.ascontiguousarray(cells, dtype="<f8").tobytes())
    raw = subprocess.run([str(executable)], input=payload, stdout=subprocess.PIPE, check=True).stdout
    offset = 0
    result = []
    for block, _ in items:
        finish = offset + len(block.hard)
        result.append(raw[offset:finish])
        offset = finish
    if offset != len(raw):
        raise ValueError("native decoder output length differs from the declared block sizes")
    return result


def decode(executable, items):
    """Limit the application and subprocess buffers for longer observations."""
    result = []
    for offset in range(0, len(items), 16):
        result.extend(decode_batch(executable, items[offset:offset + 16]))
    return result


def weighted_cells(block):
    cells = block.cells
    usable = np.isfinite(cells).all(axis=1) & (cells[:, 2] > 0) & (cells[:, 2] < 1e30)
    power = np.zeros(len(cells))
    xy = np.zeros_like(cells[:, :2])
    if np.any(usable):
        gains = cells[usable, 2] ** 2
        # The observer stores Dream's block SNR in millidecibels.
        power[usable] = 10**(block.header[27] / 10000.0) * gains / gains.mean()
        xy[usable] = cells[usable, :2]
    return power, xy


def combine(left_block, right_block, cell_shift):
    left_weights, left = weighted_cells(left_block)
    right_weights, right = weighted_cells(right_block)
    if cell_shift:
        right_weights = np.roll(right_weights, -cell_shift, axis=0)
        right = np.roll(right, -cell_shift, axis=0)
    weights = left_weights + right_weights
    usable = weights > 0
    result = np.zeros((len(weights), 3), dtype="<f8")
    numerator = left_weights[:, None] * left + right_weights[:, None] * right
    result[usable, :2] = numerator[usable] / weights[usable, None]
    result[:, 2] = 3.4e38  # Dream's ERASURE_TAG_VALUE when neither receiver supplies a usable cell.
    result[usable, 2] = np.sqrt(weights[usable])
    return result
