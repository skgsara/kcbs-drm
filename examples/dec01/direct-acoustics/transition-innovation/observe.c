#include "prot.h"

static int frame_number = -1;

short __real_read_indices(Decoder_State *, FILE *, short);
short __wrap_read_indices(Decoder_State *st, FILE *stream, short rewind_flag)
{
    short good = __real_read_indices(st, stream, rewind_flag);
    if (good && !rewind_flag) ++frame_number;
    return good;
}

/* After the algebraic index decoder has consumed all nBits, before cb_shape. */
void observe_fcb(int tc, int sf, int start, int width, const float *code)
{
    fprintf(stderr, "FCB %d %d %d %d %d", frame_number, tc, sf, start, width);
    for (int i=0; i<L_SUBFR; ++i) fprintf(stderr, " %d", (int)code[i]);
    fputc('\n', stderr);
}

/* After pred_lt4_tc: final adaptive prototype prior to any gain or innovation. */
void observe_impulse(int tc, int sf, int start, int lag, int frac, int shape,
                     int position, int sign, int gain, const float *exc)
{
    fprintf(stderr, "IMP %d %d %d %d %d %d %d %d %d %d", frame_number,
            tc, sf, start, lag, frac, shape, position, sign, gain);
    for (int i=0; i<L_SUBFR; ++i) fprintf(stderr, " %a", (double)exc[i]);
    fputc('\n', stderr);
}
