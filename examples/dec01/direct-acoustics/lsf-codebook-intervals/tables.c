/* Emit the three public SWB/TBE acoustic codebooks. No stream input. */
#include <stdint.h>
#include <stdlib.h>
#include "prot.h"
#include "rom_com.h"

static Decoder_State state;

static void write_floats(const float *a, size_t count)
{
    if (fwrite(a, sizeof(*a), count, stdout) != count) exit(2);
}

int main(void)
{
    init_lvq(state.offset_scale1, state.offset_scale2, state.offset_scale1_p,
             state.offset_scale2_p, state.no_scales, state.no_scales_p);
    for (int layout = 0; layout < 3; ++layout) {
        short mean_mode, pred_mode;
        int safe = layout == 1;
        int width = layout == 0 ? 32 : safe ? 28 : 30;
        find_pred_mode(layout == 0 ? GENERIC : VOICED, SWB, INT_FS_12k8,
                       &mean_mode, &pred_mode, 13200);
        short mode = safe ? mean_mode : pred_mode;
        int row = safe ? offset_lvq_modes_SN[mode] + offset_in_lvq_mode_SN[mode][width-min_lat_bits_SN[mode]]
                       : offset_lvq_modes_pred[mode] + offset_in_lvq_mode_pred[mode][width-min_lat_bits_pred[mode]];
        unsigned *first = safe ? &state.offset_scale1[0][0] : &state.offset_scale1_p[0][0];
        unsigned *second = safe ? &state.offset_scale2[0][0] : &state.offset_scale2_p[0][0];
        short *counts = safe ? &state.no_scales[0][0] : &state.no_scales_p[0][0];
        uint32_t first_count = first[row*(MAX_NO_SCALES+1) + counts[2*row]];
        uint32_t second_count = second[row*(MAX_NO_SCALES+1) + counts[2*row+1]];
        uint32_t count1 = layout == 0 ? 32 : safe ? 16 : 8;
        uint32_t count2 = layout == 0 ? 0 : count1;
        uint32_t header[] = {layout, width, first_count, second_count, count1, count2};
        if (fwrite(header, sizeof(header), 1, stdout) != 1) exit(2);
        write_floats(ModeMeans[mean_mode], M);
        int base = safe ? CB_lsf[mode] : CB_p_lsf[mode];
        write_floats(safe ? Quantizers[base] : Quantizers_p[base], count1*M);
        if (count2) write_floats(safe ? Quantizers[base+1] : Quantizers_p[base+1], count2*M);
        for (int half = 0; half < 2; ++half) {
            uint32_t count = half ? second_count : first_count;
            for (uint32_t j = 0; j < count; ++j) {
                uint32_t ordinal = half ? j : j * second_count;
                short limbs[] = {ordinal & 32767, (ordinal >> 15) & 32767, ordinal >> 30};
                float vector[M];
                if (deindex_lvq(limbs, vector, mode, safe, width, first, second, counts)) exit(3);
                write_floats(vector + half*LATTICE_DIM, LATTICE_DIM);
            }
        }
    }
}
