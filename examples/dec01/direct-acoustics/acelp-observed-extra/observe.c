#include <string.h>
#include "prot.h"

static int frame = -1;
short __real_read_indices(Decoder_State *, FILE *, short);

short __wrap_read_indices(Decoder_State *st, FILE *stream, short rewind_flag)
{
    short ok = __real_read_indices(st, stream, rewind_flag);
    if (ok && !rewind_flag) ++frame;
    return ok;
}

void __real_lp_filt_exc_dec(Decoder_State *, short, long, short, short,
                            short, short, short, short, float *);

void __wrap_lp_filt_exc_dec(Decoder_State *st, short mode, long rate, short amr,
                            short type, short offset, short size, short length,
                            short flag, float *exc)
{
    if (mode != MODE1 || rate != ACELP_11k60 || amr ||
        (type != GENERIC && type != VOICED) || size != L_SUBFR || length != L_FRAME)
    {
        __real_lp_filt_exc_dec(st, mode, rate, amr, type, offset, size, length, flag, exc);
        return;
    }
    int start = st->next_bit_pos;
    int selector = get_indice(st, start, 1);
    float original[L_SUBFR+2], expected[L_SUBFR];
    memcpy(original, exc+offset-1, sizeof(original));
    for (int i=0; i<size; ++i)
    {
        expected[i] = selector == LOW_PASS ?
            0.18f*original[i] + 0.64f*original[i+1] + 0.18f*original[i+2] : original[i+1];
    }
    __real_lp_filt_exc_dec(st, mode, rate, amr, type, offset, size, length, flag, exc);
    int mismatch = 0, changed = 0;
    for (int i=0; i<size; ++i)
    {
        mismatch += expected[i] != exc[offset+i];
        changed += original[i+1] != exc[offset+i];
    }
    fprintf(stderr, "ACF %d %d %d %d %d %d %d\n", frame, offset/size, start,
            st->next_bit_pos-start, selector, mismatch, changed);
}
