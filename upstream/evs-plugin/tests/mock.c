/* SPDX-License-Identifier: MIT */
#include "mock.h"

#include <assert.h>

void init_decoder(Decoder_State *s)
{
    assert(s->marker == 0 && s->steps == 0);
    assert(s->output_Fs == 8000 || s->output_Fs == 16000 ||
           s->output_Fs == 32000 || s->output_Fs == 48000);
    s->marker = 99;
}

void destroy_decoder(Decoder_State *s)
{
    assert(s->marker == 99);
    s->marker = 0;
}

void read_indices_from_djb(Decoder_State *s, const unsigned char *data,
                           unsigned short bits, short partial, short next)
{
    unsigned i;
    assert(s->marker == 99 && !partial && !next);
    assert(bits == 0 || bits == 264);
    assert(s->bfi == (bits == 0) && s->BER_detect == 0);
    for (i = 0; i < bits; ++i)
        s->bits[i] = (data[i / 8] >> (7 - i % 8)) & 1;
}

void evs_dec(Decoder_State *s, float *audio, frameMode mode)
{
    int i;
    int missing = mode == FRAMEMODE_MISSING;
    assert(s->bfi == missing);
    assert(s->ini_frame == (int)(s->steps > MAX_FRAME_COUNTER ?
                                 MAX_FRAME_COUNTER : s->steps));
    for (i = 0; i < s->output_Fs / 50; ++i)
        audio[i] = (float)(4 * s->steps + (missing ? 2 : s->bits[i % 264]));
    /* Bits 0 and 1 trigger independent flags. Bit 2 checks that three
     * intervening erasures were processed before the next present slot. */
    if (missing || s->bits[0])
        s->bfi = -2;
    if (missing || s->bits[1] || (s->bits[2] && s->steps % 4 != 0))
        s->BER_detect = 7;
    ++s->steps;
}

void syn_output(const float *input, short samples, short *output)
{
    int i;
    for (i = 0; i < samples; ++i)
        output[i] = (short)input[i];
}
