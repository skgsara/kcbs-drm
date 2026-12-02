#include "prot.h"

static int source_frame = -1;

short __real_read_indices(Decoder_State *, FILE *, short);
short __wrap_read_indices(Decoder_State *st, FILE *stream, short rewind_flag)
{
    short good = __real_read_indices(st, stream, rewind_flag);
    if (good && !rewind_flag) ++source_frame;
    return good;
}

/* Called after tc_dec constructs the clipped prototype and before pred_lt4_tc. */
void observe_glottal(int start, int tc, int subframe, int shape, int position,
                     int sign, int gain, const float *excitation)
{
    fprintf(stderr, "GLOTTAL %d %d %d %d %d %d %d %d", source_frame, start,
            tc, subframe, shape, position, sign, gain);
    for (int i=0; i<L_SUBFR; i++) fprintf(stderr, " %a", (double)excitation[i]);
    fputc('\n', stderr);
}
