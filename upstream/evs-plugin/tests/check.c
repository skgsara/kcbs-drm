/* SPDX-License-Identifier: MIT */
#include "decoder.h"

#include <assert.h>
#include <stdlib.h>
#include <string.h>

/* Only the test executable links these fault injectors. */
static unsigned allocations, created, released, decoded;
static int no_memory, create_error, release_error;
static unsigned fail_on_step;

void *__real_calloc(size_t count, size_t size);
void *__wrap_calloc(size_t count, size_t size)
{
    ++allocations;
    return no_memory ? NULL : __real_calloc(count, size);
}

int __real_decoder_create(uint32_t hz, kcbs_evs **out);
int __wrap_decoder_create(uint32_t hz, kcbs_evs **out)
{
    int rc;
    if (create_error)
        return create_error;
    rc = __real_decoder_create(hz, out);
    if (!rc)
        ++created;
    return rc;
}

int __real_decoder_step(kcbs_evs *h, const uint8_t *input, int16_t *pcm,
                        uint8_t *flag);
int __wrap_decoder_step(kcbs_evs *h, const uint8_t *input, int16_t *pcm,
                        uint8_t *flag)
{
    if (++decoded == fail_on_step)
        return KCBS_EVS_E_DECODER;
    return __real_decoder_step(h, input, pcm, flag);
}

int __real_decoder_release(kcbs_evs *h);
int __wrap_decoder_release(kcbs_evs *h)
{
    ++released;
    assert(__real_decoder_release(h) == 0);
    return release_error;
}

static void check_playback(uint32_t rate)
{
    kcbs_evs *h;
    size_t i, n = rate / 50;
    uint8_t frame[33];
    int16_t pcm[961];
    unsigned before = decoded;

    for (i = 0; i < sizeof frame; ++i)
        frame[i] = (uint8_t)(i * 71 + 17);
    for (i = 0; i < 961; ++i)
        pcm[i] = -1;
    assert(kcbs_evs_open(rate, &h) == 0 && h);
    assert(kcbs_evs_abi() == 1);
    assert(kcbs_evs_frame(NULL, frame, 33, 0, pcm, n) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 33, 0, NULL, 0) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, NULL, 33, 0, pcm, n) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 32, 0, pcm, 0) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 34, 0, pcm, n) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 33, 2, pcm, n) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 33, -1, pcm, n) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_frame(h, frame, 33, 0, pcm, n - 1) == KCBS_EVS_E_SPACE);
    assert(kcbs_evs_frame(h, NULL, 0, 1, pcm, 0) == KCBS_EVS_E_SPACE);
    assert(decoded == before);
    for (i = 0; i < 961; ++i)
        assert(pcm[i] == -1);

    assert(kcbs_evs_frame(h, frame, 33, 0, pcm, 961) == (int)n);
    for (i = 0; i < n; ++i)
        assert(pcm[i] == ((frame[i / 8 % 33] >> (7 - i % 8)) & 1));
    assert(pcm[n] == -1);
    assert(kcbs_evs_frame(h, frame + 33, SIZE_MAX, 1, pcm, n) == (int)n);
    for (i = 0; i < n; ++i)
        assert(pcm[i] == 6);
    assert(pcm[n] == -1);
    fail_on_step = decoded + 1;
    assert(kcbs_evs_frame(h, frame, 33, 0, pcm, n) == KCBS_EVS_E_DECODER);
    fail_on_step = 0;
    assert(kcbs_evs_frame(h, NULL, 0, 1, pcm, n) == (int)n);
    assert(pcm[0] == 10);
    kcbs_evs_close(h);
}

static void check_validation(void)
{
    kcbs_evs *h, *sentinel;
    uint8_t input[66] = {0}, mask[2] = {1, 2}, flags[2] = {93, 93};
    unsigned before = allocations, steps = decoded;

    assert(kcbs_evs_open(8000, NULL) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_open(8000, &sentinel) == 0);
    h = sentinel;
    assert(kcbs_evs_open(44100, &h) == KCBS_EVS_E_ARG && !h);
    kcbs_evs_close(sentinel);
    no_memory = 1;
    assert(kcbs_evs_audit(input, NULL, 1, flags) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_audit(input, mask, 0, flags) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_audit(input, mask, 257, flags) == KCBS_EVS_E_ARG);
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_ARG);
    mask[1] = 0;
    assert(kcbs_evs_audit(NULL, mask, 2, flags) == KCBS_EVS_E_ARG);
    assert(allocations == before + 1 && decoded == steps);
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_NOMEM);
    assert(kcbs_evs_open(8000, &h) == KCBS_EVS_E_NOMEM && !h);
    no_memory = 0;
    create_error = KCBS_EVS_E_UNSUPPORTED;
    assert(kcbs_evs_open(16000, &h) == KCBS_EVS_E_UNSUPPORTED && !h);
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_UNSUPPORTED);
    create_error = KCBS_EVS_E_DECODER;
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_DECODER);
    create_error = 0;
    assert(decoded == steps && flags[0] == 93 && flags[1] == 93);
    fail_on_step = decoded + 2;
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_DECODER);
    assert(flags[0] == 93 && flags[1] == 93 && created == released);
    fail_on_step = 0;
    release_error = KCBS_EVS_E_DECODER;
    assert(kcbs_evs_audit(input, mask, 2, flags) == KCBS_EVS_E_DECODER);
    assert(flags[0] == 93 && flags[1] == 93 && created == released);
    release_error = 0;
}

static void check_audit(void)
{
    kcbs_evs *play;
    uint8_t frames[256 * 33] = {0}, mask[256], flags[257];
    int16_t pcm[320];
    size_t i;
    unsigned before = created;

    assert(kcbs_evs_open(16000, &play) == 0);
    assert(kcbs_evs_frame(play, frames, 33, 0, pcm, 320) == 320);
    memset(mask, 1, sizeof mask);
    memset(flags, 55, sizeof flags);
    assert(kcbs_evs_audit(NULL, mask, 256, flags) == 0);
    assert(flags[256] == 55);
    for (i = 0; i < 256; ++i)
        assert(!flags[i]);
    for (i = 0; i < 60; i += 4) {
        mask[i] = 0;
        frames[i * 33] = 0x20;
    }
    frames[4 * 33] |= 0x80;
    frames[8 * 33] |= 0x40;
    frames[12 * 33] |= 0xc0;
    /* The final erased slices do not exist. Reading one is out of bounds. */
    {
        uint8_t truncated[57 * 33];
        memcpy(truncated, frames, sizeof truncated);
        assert(kcbs_evs_audit(truncated, mask, 60, flags) == 3);
    }
    for (i = 0; i < 60; ++i)
        assert(flags[i] == (i == 4 || i == 8 || i == 12));
    assert(kcbs_evs_audit(frames, mask, 60, NULL) == 3);
    assert(kcbs_evs_audit(frames, mask, 1, NULL) == 0);
    assert(kcbs_evs_audit(frames, mask, 1, NULL) == 0);
    memset(mask, 0, sizeof mask);
    memset(frames, 0xff, sizeof frames);
    assert(kcbs_evs_audit(frames, mask, 256, flags) == 256);
    for (i = 0; i < 256; ++i)
        assert(flags[i] == 1);
    assert(created == before + 7 && created == released + 1);
    assert(kcbs_evs_frame(play, frames, 33, 0, pcm, 320) == 320);
    for (i = 0; i < 320; ++i)
        assert(pcm[i] == 5);
    kcbs_evs_close(play);
}

int main(void)
{
    assert(kcbs_evs_abi() == 1);
    kcbs_evs_close(NULL);
    check_validation();
    check_playback(8000);
    check_playback(16000);
    check_playback(32000);
    check_playback(48000);
    check_audit();
    assert(created == released);
    return 0;
}
