/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_evs.h"
#include <assert.h>
#include <string.h>

int main(void)
{
    kcbs_evs *h = NULL;
    int16_t pcm[960];
    unsigned i;
    uint8_t data[256*33] = {0};
    assert(kcbs_evs_abi() == 1);
    assert(kcbs_evs_open(8000, NULL) == -1);
    assert(kcbs_evs_open(44100, &h) == -1 && !h);
    assert(kcbs_evs_open(48000, &h) == 0 && h);
    assert(kcbs_evs_frame(NULL, data, 33, 0, pcm, 960) == -1);
    assert(kcbs_evs_frame(h, data, 33, 0, NULL, 960) == -1);
    assert(kcbs_evs_frame(h, NULL, 33, 0, pcm, 960) == -1);
    assert(kcbs_evs_frame(h, data, 32, 0, pcm, 960) == -1);
    assert(kcbs_evs_frame(h, data, 33, 0, pcm, 959) == -4);
    assert(kcbs_evs_frame(h, NULL, 0, 1, pcm, 960) == 960);
    for (i = 0; i < 960; ++i) assert(pcm[i] == 0);
#if WITH_AUDIT
    {
        uint8_t bfi[256] = {0}, flags[256] = {42};
        assert(kcbs_evs_audit(data, bfi, 0, flags) == -1);
        assert(kcbs_evs_audit(data, bfi, 257, flags) == -1);
        assert(kcbs_evs_audit(data, NULL, 1, flags) == -1);
        assert(kcbs_evs_audit(NULL, bfi, 1, flags) == -1);
        bfi[59] = 2;
        assert(kcbs_evs_audit(data, bfi, 60, flags) == -1);
        assert(flags[0] == 42);
        memset(bfi, 1, 256);
        assert(kcbs_evs_audit(NULL, bfi, 256, flags) == 0);
        bfi[0] = bfi[4] = 0;
        data[0] = data[33] = data[132] = 0xff;
        assert(kcbs_evs_audit(data, bfi, 60, flags) == 2);
        assert(flags[0] && !flags[1] && flags[4]);
        data[132] = 0xfe;
        assert(kcbs_evs_audit(data, bfi, 60, flags) == -5 && flags[0]);
        data[0] = data[132] = 0;
        assert(kcbs_evs_audit(data, bfi, 60, NULL) == 0);
    }
#endif
    assert(kcbs_evs_frame(h, data, 33, 0, pcm, 960) == 960);
    kcbs_evs_close(h);
    kcbs_evs_close(NULL);
    return 0;
}
