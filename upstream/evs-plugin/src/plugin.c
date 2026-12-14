/* SPDX-License-Identifier: MIT */
#include "decoder.h"

#include <string.h>

#define PUBLIC __attribute__((visibility("default")))

PUBLIC int kcbs_evs_abi(void)
{
    return KCBS_EVS_ABI_VERSION;
}

PUBLIC int kcbs_evs_open(uint32_t out_hz, kcbs_evs **out)
{
    if (!out)
        return KCBS_EVS_E_ARG;
    *out = NULL;
    switch (out_hz) {
    case 8000:
    case 16000:
    case 32000:
    case 48000:
        return decoder_create(out_hz, out);
    default:
        return KCBS_EVS_E_ARG;
    }
}

PUBLIC int kcbs_evs_frame(kcbs_evs *h, const uint8_t *frame, size_t len,
                          int bfi, int16_t *pcm, size_t cap)
{
    size_t samples;
    int rc;
    uint8_t flag;

    if (!h || !pcm || (bfi != 0 && bfi != 1))
        return KCBS_EVS_E_ARG;
    if (!bfi && (!frame || len != KCBS_EVS_FRAME_BYTES))
        return KCBS_EVS_E_ARG;
    samples = decoder_samples(h);
    if (cap < samples)
        return KCBS_EVS_E_SPACE;

    rc = decoder_step(h, bfi ? NULL : frame, pcm, &flag);
    return rc < 0 ? rc : (int)samples;
}

PUBLIC void kcbs_evs_close(kcbs_evs *h)
{
    if (h)
        (void)decoder_release(h);
}

#if KCBS_WITH_AUDIT
PUBLIC int kcbs_evs_audit(const uint8_t *frames, const uint8_t *bfi_in,
                          size_t count, uint8_t *flags_out)
{
    kcbs_evs *h;
    uint8_t flags[KCBS_EVS_AUDIT_MAX_SLOTS];
    int16_t discarded[16000 / KCBS_EVS_FRAMES_PER_SECOND];
    size_t i;
    int rc, release_rc, total = 0;

    if (!bfi_in || !count || count > KCBS_EVS_AUDIT_MAX_SLOTS)
        return KCBS_EVS_E_ARG;
    for (i = 0; i < count; ++i)
        if (bfi_in[i] > 1 || (!bfi_in[i] && !frames))
            return KCBS_EVS_E_ARG;

    rc = decoder_create(16000, &h);
    if (rc < 0)
        return rc;
    for (i = 0; i < count; ++i) {
        const uint8_t *frame = bfi_in[i] ? NULL :
            frames + i * KCBS_EVS_FRAME_BYTES;
        uint8_t flag;
        rc = decoder_step(h, frame, discarded, &flag);
        if (rc < 0)
            break;
        flags[i] = (uint8_t)(!bfi_in[i] && flag);
        total += flags[i];
    }
    release_rc = decoder_release(h);
    if (rc < 0)
        return rc;
    if (release_rc < 0)
        return release_rc;
    /* Publish only after every slot and the final release succeeded. */
    if (flags_out)
        memcpy(flags_out, flags, count);
    return total;
}
#endif
