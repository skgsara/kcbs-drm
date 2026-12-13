/* SPDX-License-Identifier: MIT */
/*
 * kcbx.h - constants and the decoded header of the KCBX wire format,
 * version 1. Status: version-1 core reviewed and confirmed by the owner on
 * 2026-12-13 (rounds 29 and 30); layer-L2 additions (GROUP L2 flags and
 * kind 8 TEXT) accepted by the independent verifier (L2 rounds 1 and 2);
 * awaiting owner review. The format is defined in KCBX.md; where
 * this header and KCBX.md differ, KCBX.md wins.
 *
 * On the wire every integer is little-endian and no field is aligned:
 * read and write the fields byte by byte at the offsets below. The structs
 * are the decoded form, not a memory image of the wire bytes.
 *
 * This header includes only <stdint.h> and <stddef.h>.
 */
#ifndef KCBX_H
#define KCBX_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KCBX_VERSION 1u
#define KCBX_MAGIC0 0x4Bu /* 'K' */
#define KCBX_MAGIC1 0x43u /* 'C' */
#define KCBX_MAGIC2 0x42u /* 'B' */
#define KCBX_MAGIC3 0x58u /* 'X' */

#define KCBX_HEADER_BYTES 32u
#define KCBX_META_BYTES 16u
#define KCBX_MAX_MSC_BYTES 1048576u
#define KCBX_MAX_PAYLOAD_BYTES (KCBX_META_BYTES + KCBX_MAX_MSC_BYTES)
#define KCBX_UNIT_BYTES 716u
#define KCBX_UNIT_PAYLOAD_BYTES 736u
#define KCBX_GROUP_PAYLOAD_BYTES 2528u
#define KCBX_TEXT_HEADER_BYTES 16u
#define KCBX_MAX_TEXT_UTF8_BYTES 189u

/* Header offsets (KCBX.md section 2). */
#define KCBX_OFF_MAGIC 0u
#define KCBX_OFF_VERSION 4u
#define KCBX_OFF_KIND 5u
#define KCBX_OFF_HEADER_BYTES 6u
#define KCBX_OFF_PAYLOAD_BYTES 8u
#define KCBX_OFF_SOURCE_ID 12u
#define KCBX_OFF_SEQ 16u
#define KCBX_OFF_RX_TIME_US 20u
#define KCBX_OFF_CRC32 28u

/* Meta block offsets, from the start of the payload (KCBX.md section 3.1). */
#define KCBX_META_OFF_FREQ_HZ 0u
#define KCBX_META_OFF_SNR_CDB 4u
#define KCBX_META_OFF_ROBUSTNESS 6u
#define KCBX_META_OFF_FLAGS 8u

/* TEXT payload offsets, from the start of the payload (KCBX.md section 3.8). */
#define KCBX_TEXT_OFF_START_COUNTER 0u
#define KCBX_TEXT_OFF_START_PHASE 4u
#define KCBX_TEXT_OFF_BLOCK_COUNT 5u
#define KCBX_TEXT_OFF_HEADER0 6u
#define KCBX_TEXT_OFF_HEADER1 7u
#define KCBX_TEXT_OFF_FLAGS 8u
#define KCBX_TEXT_OFF_SEQUENCE 9u
#define KCBX_TEXT_OFF_BODY_LENGTH 10u
#define KCBX_TEXT_OFF_UTF8_BYTES 12u
#define KCBX_TEXT_OFF_RESERVED 14u
#define KCBX_TEXT_OFF_UTF8_TEXT 16u

/* Kinds (KCBX.md section 3). Kind 7 stays reserved. */
#define KCBX_KIND_MSC 1u
#define KCBX_KIND_UNIT 2u
#define KCBX_KIND_SERVICE 3u
#define KCBX_KIND_HELLO 4u
#define KCBX_KIND_END 5u
#define KCBX_KIND_GROUP 6u
#define KCBX_KIND_TEXT 8u
#define KCBX_KIND_PRIVATE_FIRST 128u

/* Meta flags. */
#define KCBX_FLAG_CLOCK_SYNCED 0x1u
#define KCBX_FLAG_FROM_FILE 0x2u
#define KCBX_FLAG_SEQ_NOT_FRAME_ACCURATE 0x4u

/* GROUP flags (KCBX.md section 3.7). */
#define KCBX_GROUP_COMPLETE 0x1u
#define KCBX_GROUP_BASELINE 0x2u
#define KCBX_GROUP_KEY_ACCEPTED 0x4u
#define KCBX_GROUP_M8_USABLE 0x8u
#define KCBX_GROUP_KEY_IDLE 0x10u

/* TEXT flags (KCBX.md section 3.8). */
#define KCBX_TEXT_FLAG_ITEM_TOGGLE 0x1u
#define KCBX_TEXT_FLAG_FINAL 0x2u
#define KCBX_TEXT_FLAG_CHARSET_GATED 0x4u

/* END reasons (KCBX.md section 3.6). */
#define KCBX_END_NORMAL 0u
#define KCBX_END_DISCONNECT 1u
#define KCBX_END_ERROR 2u

/* Unknown values. */
#define KCBX_SNR_UNKNOWN (-32768)
#define KCBX_ROBUSTNESS_UNKNOWN 255u

/* Source id (KCBX.md section 4). */
#define KCBX_FNV1A_OFFSET 0x811C9DC5u
#define KCBX_FNV1A_PRIME 0x01000193u

/* CRC-32 (KCBX.md section 5). */
#define KCBX_CRC32_POLY_REFLECTED 0xEDB88320u
#define KCBX_CRC32_CHECK 0xCBF43926u

typedef struct kcbx_header {
    uint8_t version;
    uint8_t kind;
    uint16_t header_bytes;
    uint32_t payload_bytes;
    uint32_t source_id;
    uint32_t seq;
    int64_t rx_time_us;
    uint32_t crc32;
} kcbx_header;

typedef struct kcbx_meta {
    uint32_t freq_hz;
    int16_t snr_cdb;
    uint8_t robustness;
    uint32_t flags;
} kcbx_meta;

typedef struct kcbx_text_header {
    uint32_t start_counter;
    uint8_t start_phase;
    uint8_t block_count;
    uint8_t header0;
    uint8_t header1;
    uint8_t flags;
    uint8_t sequence;
    uint16_t body_length;
    uint16_t utf8_bytes;
} kcbx_text_header;

#ifdef __cplusplus
}
#endif

#endif /* KCBX_H */
