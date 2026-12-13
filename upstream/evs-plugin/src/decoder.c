/* SPDX-License-Identifier: MIT */
/* Compile this unit with the local decoder declarations in scope. This
 * checks the signatures below and gives C the actual state type and size. */
#include "decoder.h"

#include <stdlib.h>
#include <string.h>

/* Require the external header to declare all five functions before checking
 * their types with the declarations below. */
enum {
    declared_functions = sizeof &init_decoder + sizeof &destroy_decoder +
        sizeof &read_indices_from_djb + sizeof &evs_dec + sizeof &syn_output
};

extern void init_decoder(Decoder_State *);
extern void destroy_decoder(Decoder_State *);
extern void read_indices_from_djb(Decoder_State *, const unsigned char *,
                                  unsigned short, short, short);
extern void evs_dec(Decoder_State *, float *, frameMode);
extern void syn_output(const float *, short, short *);

struct kcbs_evs {
    Decoder_State state;
    size_t samples;
};

int decoder_create(uint32_t hz, kcbs_evs **out)
{
    kcbs_evs *h = calloc(1, sizeof *h);
    if (!h)
        return KCBS_EVS_E_NOMEM;
    h->samples = hz / KCBS_EVS_FRAMES_PER_SECOND;
    h->state.output_Fs = (int)hz;
    init_decoder(&h->state);
    if (h->state.output_Fs != (int)hz) {
        decoder_release(h);
        return KCBS_EVS_E_UNSUPPORTED;
    }
    *out = h;
    return KCBS_EVS_OK;
}

size_t decoder_samples(const kcbs_evs *h)
{
    return h->samples;
}

int decoder_step(kcbs_evs *h, const uint8_t *input, int16_t *pcm,
                 uint8_t *flag)
{
    Decoder_State *state = &h->state;
    unsigned char bytes[KCBS_EVS_FRAME_BYTES + 1] = {0};
    float signal[48000 / KCBS_EVS_FRAMES_PER_SECOND];

    /* The packet reader takes packed bytes, most significant bit first.
     * A zero bit count represents a lost packet. */
    if (input)
        memcpy(bytes, input, KCBS_EVS_FRAME_BYTES);
    state->bfi = !input;
    state->BER_detect = 0;
    read_indices_from_djb(state, bytes, input ? 8 * KCBS_EVS_FRAME_BYTES : 0,
                          0, 0);
    evs_dec(state, signal, state->bfi ? FRAMEMODE_MISSING : FRAMEMODE_NORMAL);
    *flag = (uint8_t)(state->bfi != 0 || state->BER_detect != 0);
    syn_output(signal, (short)h->samples, pcm);
    if (state->ini_frame < MAX_FRAME_COUNTER)
        ++state->ini_frame;
    return KCBS_EVS_OK;
}

int decoder_release(kcbs_evs *h)
{
    destroy_decoder(&h->state);
    free(h);
    return KCBS_EVS_OK;
}
