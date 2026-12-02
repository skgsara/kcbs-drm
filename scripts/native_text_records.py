"""Inspect literal scrolling-text tails from a contiguous run of verified native groups."""

from parse_text_records import BLOCK_SIZE, scan_records


def scan_tail_run(raw: bytes, *, run: int, first_native_row: int, first_counter: int) -> list[dict]:
    """Scan the 16-byte DU tails of successive phases 0/1/2 in received order.

    The caller verifies each DU and splits runs on row gaps and counter
    discontinuities. Offsets are relative to byte zero of the joined tails.
    """
    if len(raw) % (3 * BLOCK_SIZE):
        raise ValueError("expected three full text-tail blocks per group")
    records = []
    for record in scan_records(raw):
        first_block = record.offset // BLOCK_SIZE
        group_offset, phase = divmod(first_block, 3)
        crc_offset = record.offset + 2 + record.body_length
        records.append(dict(run=run, native_row=first_native_row + first_block,
                            last_native_row=first_native_row + (record.offset + record.size - 1) // BLOCK_SIZE,
                            counter=(first_counter + group_offset) % (1 << 32), phase=phase, text=record.text,
                            header_hex=record.header_hex, record_bytes=record.size, crc_offset=crc_offset,
                            text_crc=raw[crc_offset:crc_offset + 2].hex()))
    return records
