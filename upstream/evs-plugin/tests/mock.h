/* SPDX-License-Identifier: MIT */
#ifndef MOCK_H
#define MOCK_H

/* A test protocol, with no speech codec. */
#define MAX_FRAME_COUNTER 100
typedef enum { FRAMEMODE_NORMAL, FRAMEMODE_MISSING } frameMode;
typedef struct {
    int marker, output_Fs, bfi, BER_detect, ini_frame;
    unsigned steps;
    unsigned char bits[264];
} Decoder_State;

void init_decoder(Decoder_State *s);
void destroy_decoder(Decoder_State *s);
void read_indices_from_djb(Decoder_State *s, const unsigned char *data,
                           unsigned short bits, short partial, short next);
void evs_dec(Decoder_State *s, float *audio, frameMode mode);
void syn_output(const float *input, short samples, short *output);

#endif
