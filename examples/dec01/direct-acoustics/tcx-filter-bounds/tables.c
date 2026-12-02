/* Emit public TCX AUDIO mode 11 acoustic vectors (13.2 kb/s, 12.8 kHz core).
 * Reads no stream or receiver data. Rows index a single public 8-D subvector. */
#include <stdint.h>
#include <stdlib.h>
#include "prot.h"
#include "rom_com.h"

static Decoder_State state;

static void put(const void *value, size_t size, size_t n)
{
    if (fwrite(value, size, n, stdout) != n) exit(2);
}

int main(void)
{
    init_lvq(state.offset_scale1, state.offset_scale2, state.offset_scale1_p,
             state.offset_scale2_p, state.no_scales, state.no_scales_p);
    short mean, pred;
    if (find_pred_mode(AUDIO, WB, INT_FS_12k8, &mean, &pred, 13200) != 2 ||
        mean != 11 || pred != 11) return 3;
    put(ModeMeans[mean], sizeof(float), M);
    put(Predictors[pred], sizeof(float), M);
    put(Quantizers[CB_lsf[mean]], sizeof(float), 16*M);
    for (int safe = 0; safe < 2; ++safe) {
        int width = safe ? 26 : 30;
        int row = safe ? offset_lvq_modes_SN[mean] + offset_in_lvq_mode_SN[mean][width-min_lat_bits_SN[mean]]
                       : offset_lvq_modes_pred[pred] + offset_in_lvq_mode_pred[pred][width-min_lat_bits_pred[pred]];
        unsigned *first = safe ? &state.offset_scale1[0][0] : &state.offset_scale1_p[0][0];
        unsigned *second = safe ? &state.offset_scale2[0][0] : &state.offset_scale2_p[0][0];
        short *counts = safe ? &state.no_scales[0][0] : &state.no_scales_p[0][0];
        uint32_t nfirst = first[row*(MAX_NO_SCALES+1)+counts[2*row]];
        uint32_t nsecond = second[row*(MAX_NO_SCALES+1)+counts[2*row+1]];
        uint32_t header[] = {safe,width,nfirst,nsecond};
        put(header, sizeof(uint32_t), 4);
        for (int half = 0; half < 2; ++half) {
            uint32_t n = half ? nsecond : nfirst;
            for (uint32_t i = 0; i < n; ++i) {
                uint32_t rank = half ? i : i*nsecond;
                short limbs[] = {rank & 32767, (rank>>15) & 32767, 0};
                float vector[M];
                if (deindex_lvq(limbs, vector, mean, safe, width, first, second, counts)) return 4;
                put(vector+half*8, sizeof(float), 8);
            }
        }
    }
}
