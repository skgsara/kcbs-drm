#include "prot.h"

/* Keep the native input frame number while leaving the stock reader intact. */
int gsc_frame = -1;

short __real_read_indices(Decoder_State *, FILE *, short);
short __wrap_read_indices(Decoder_State *st, FILE *stream, short rewind_flag)
{
    short good = __real_read_indices(st, stream, rewind_flag);
    if (good && !rewind_flag) ++gsc_frame;
    return good;
}
