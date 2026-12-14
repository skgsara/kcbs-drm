/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_evs.h"
#include <stdlib.h>
#include <string.h>

struct kcbs_evs { unsigned samples; };
#define EXPORT __attribute__((visibility("default")))

EXPORT int kcbs_evs_abi(void)
{
    return KCBS_EVS_ABI_VERSION;
}

EXPORT int kcbs_evs_open(uint32_t rate, kcbs_evs **out)
{
    if (!out) return KCBS_EVS_E_ARG;
    *out = NULL;
    if (rate != 8000 && rate != 16000 && rate != 32000 && rate != 48000) return KCBS_EVS_E_ARG;
    *out = malloc(sizeof **out);
    if (!*out) return KCBS_EVS_E_NOMEM;
    (*out)->samples = rate/50;
    return 0;
}

EXPORT int kcbs_evs_frame(kcbs_evs *h, const uint8_t *frame, size_t len, int bfi,
                          int16_t *pcm, size_t cap)
{
    if (!h || !pcm || (bfi != 0 && bfi != 1) || (!bfi && (!frame || len != 33)))
        return KCBS_EVS_E_ARG;
    if (cap < h->samples) return KCBS_EVS_E_SPACE;
    memset(pcm, 0, h->samples*sizeof *pcm);
    return (int)h->samples;
}

EXPORT void kcbs_evs_close(kcbs_evs *h) { free(h); }

#if WITH_AUDIT
/* Tests configure the flags by setting byte zero in selected slots.
 * 0xfe in a present slot simulates a decoder error. */
EXPORT int kcbs_evs_audit(const uint8_t *frames, const uint8_t *bfi, size_t n, uint8_t *flags)
{
    size_t i;
    int total = 0;
    uint8_t f[KCBS_EVS_AUDIT_MAX_SLOTS] = {0};
    if (!bfi || !n || n > KCBS_EVS_AUDIT_MAX_SLOTS) return KCBS_EVS_E_ARG;
    for (i = 0; i < n; ++i)
        if (bfi[i] > 1 || (!bfi[i] && !frames)) return KCBS_EVS_E_ARG;
    for (i = 0; i < n; ++i) {
        if (bfi[i]) continue;
        if (frames[33*i] == 0xfe) return KCBS_EVS_E_DECODER;
        f[i] = frames[33*i] == 0xff;
        total += f[i];
    }
    if (flags) memcpy(flags, f, n);
    return total;
}
#endif
