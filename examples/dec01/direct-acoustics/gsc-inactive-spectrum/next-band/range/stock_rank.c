/* Independent rank observation from the project's unmodified TS 26.443 decoder. */
#include <stdio.h>
#include <stdlib.h>
#include "prot.h"

static Decoder_State state;
static unsigned observed;
void __real_mpvq_decode_vec(const PvqEntry *, unsigned int *, short *);

void __wrap_mpvq_decode_vec(const PvqEntry *entry, unsigned int *offset, short *shape)
{
    observed = entry->index;
    __real_mpvq_decode_vec(entry, offset, shape);
}

int main(int argc, char **argv)
{
    unsigned char control[6], rank_bytes[2];
    short shape[16];
    float unit[16];
    int start = argc == 2 ? atoi(argv[1]) : 0;
    if (start != 74 && start != 98) return 1;
    state.total_brate = 13200;
    size_t n;
    while ((n = fread(control, 1, sizeof(control), stdin)) == sizeof(control)) {
        /* Four initial range bytes, raw trailer octet 28, next unaligned range byte. */
        for (int j = 0; j < 32; j++)
            state.bit_stream[start+j] = (control[j/8] >> (7-j%8)) & 1;
        for (int j = 0; j < 8; j++) {
            state.bit_stream[224+j] = (control[4] >> (7-j)) & 1;
            state.bit_stream[start+32+j] = (control[5] >> (7-j)) & 1;
        }
        state.bit_stream[232] = control[5] & 1;
        state.next_bit_pos = start;
        state.BER_detect = state.ber_occured_in_pvq = 0;
        rc_dec_init(&state, 233-start);
        pvq_decode(&state, unit, shape, 1, 16, 1.0f);
        pvq_decode(&state, unit, shape, start == 74 ? 3 : 2, 16, 1.0f);
        rank_bytes[0] = observed >> 8;
        rank_bytes[1] = observed & 255;
        if (fwrite(rank_bytes, 1, 2, stdout) != 2) return 2;
    }
    return n == 0 && feof(stdin) ? 0 : 3;
}
