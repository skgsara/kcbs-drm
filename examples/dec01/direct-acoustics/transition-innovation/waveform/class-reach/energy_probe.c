#include "prot.h"

static int frame = -1;
static int position, mode;
short __real_read_indices(Decoder_State *, FILE *, short);
unsigned short __real_get_next_indice(Decoder_State *, short);
void __real_Es_pred_dec(float *, int, short, short);
int __real_IGFDecReadLevel(const IGF_DEC_INSTANCE_HANDLE, Decoder_State *, const int, const int);

short __wrap_read_indices(Decoder_State *state, FILE *stream, short rewind_flag)
{
    short good = __real_read_indices(state, stream, rewind_flag);
    if (good && !rewind_flag) {
        ++frame;
        mode = get_indice(state, 0, 8);
    }
    return good;
}

int __wrap_IGFDecReadLevel(const IGF_DEC_INSTANCE_HANDLE instance, Decoder_State *state,
                          const int grid, const int independent)
{
    int zero = __real_IGFDecReadLevel(instance, state, grid, independent);
    if (mode >= 0xfc && mode <= 0xff && independent) {
        int band = instance->igfData.igfInfo.grid[grid].startSfb;
        fprintf(stderr, "TCX_FIRST_IGF %d %d %d\n", frame, mode, instance->igfData.igf_curr[band]);
    }
    return zero;
}

unsigned short __wrap_get_next_indice(Decoder_State *state, short width)
{
    position = state->next_bit_pos;
    return __real_get_next_indice(state, width);
}

void __wrap_Es_pred_dec(float *value, int index, short width, short no_ltp)
{
    __real_Es_pred_dec(value, index, width, no_ltp);
    if (mode >= 0x60 && mode <= 0x63)
        fprintf(stderr, "TRANSITION_ENERGY %d %d %d %d %d %.9g\n",
                frame, mode, position, width, index, *value);
}
