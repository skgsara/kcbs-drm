/* SPDX-License-Identifier: MIT */
/*
 * kcbs_evs.h: EVS plug-in ABI, version 1. See EVS-PLUGIN.md.
 *
 * A plug-in is a shared library that the user builds from a wrapper and a
 * 3GPP EVS decoder. A host loads it at run time and finds the functions below
 * by name. This header includes only <stddef.h> and <stdint.h>; it never
 * includes kcbs.h or any 3GPP header.
 *
 * Status: version-1 core reviewed and confirmed by the owner on 2026-12-13
 * (rounds 29 and 30); layer-L2 audit additions accepted by the
 * independent verifier (L2 rounds 1 and 2); awaiting owner review.
 */
#ifndef KCBS_EVS_H
#define KCBS_EVS_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KCBS_EVS_ABI_VERSION 1

/* One frame: 13.2 kbit/s EVS primary mode, 264 bits, 20 ms. */
#define KCBS_EVS_FRAME_BYTES 33u
#define KCBS_EVS_FRAMES_PER_SECOND 50u

/* Slot limits for kcbs_evs_audit() (EVS-PLUGIN.md section 6). */
#define KCBS_EVS_AUDIT_GROUP_SLOTS 60u
#define KCBS_EVS_AUDIT_MAX_SLOTS 256u

/* Return values (EVS-PLUGIN.md section 5). */
#define KCBS_EVS_OK 0
#define KCBS_EVS_E_ARG (-1)
#define KCBS_EVS_E_UNSUPPORTED (-2)
#define KCBS_EVS_E_NOMEM (-3)
#define KCBS_EVS_E_SPACE (-4)
#define KCBS_EVS_E_DECODER (-5)

/* Names a host looks up. */
#define KCBS_EVS_SYM_ABI "kcbs_evs_abi"
#define KCBS_EVS_SYM_OPEN "kcbs_evs_open"
#define KCBS_EVS_SYM_FRAME "kcbs_evs_frame"
#define KCBS_EVS_SYM_CLOSE "kcbs_evs_close"
#define KCBS_EVS_SYM_AUDIT "kcbs_evs_audit"
/* Version-1 compatibility alias for KCBS_EVS_SYM_AUDIT. */
#define KCBS_EVS_SYM_AUDIT_RESERVED KCBS_EVS_SYM_AUDIT

typedef struct kcbs_evs kcbs_evs;

/* The required functions a plug-in exports, plus the optional audit entry. */
int kcbs_evs_abi(void);
int kcbs_evs_open(uint32_t out_hz, kcbs_evs **out);
int kcbs_evs_frame(kcbs_evs *h, const uint8_t *frame, size_t len, int bfi,
                   int16_t *pcm, size_t cap);
void kcbs_evs_close(kcbs_evs *h);
int kcbs_evs_audit(const uint8_t *frames, const uint8_t *bfi_in,
                   size_t count, uint8_t *flags_out);

/* Pointer types for a host that loads the plug-in at run time. */
typedef int (*kcbs_evs_abi_fn)(void);
typedef int (*kcbs_evs_open_fn)(uint32_t out_hz, kcbs_evs **out);
typedef int (*kcbs_evs_frame_fn)(kcbs_evs *h, const uint8_t *frame, size_t len,
                                 int bfi, int16_t *pcm, size_t cap);
typedef void (*kcbs_evs_close_fn)(kcbs_evs *h);
typedef int (*kcbs_evs_audit_fn)(const uint8_t *frames,
                                 const uint8_t *bfi_in,
                                 size_t count, uint8_t *flags_out);

#ifdef __cplusplus
}
#endif

#endif /* KCBS_EVS_H */
