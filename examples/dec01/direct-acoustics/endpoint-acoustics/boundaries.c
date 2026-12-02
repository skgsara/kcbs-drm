/* Emit the public low-eight-dimensional lattice codebook partition. No audio input. */
#include "prot.h"
#include "rom_com.h"

int main(void)
{
    static Decoder_State s;
    init_lvq(s.offset_scale1, s.offset_scale2, s.offset_scale1_p, s.offset_scale2_p,
             s.no_scales, s.no_scales_p);
    const int modes[] = {18,8,8}, widths[] = {32,28,30};
    for (int layout=0; layout<3; ++layout)
    {
        int mode=modes[layout], bits=widths[layout], safe=layout==1;
        int row=safe ? offset_lvq_modes_SN[mode] + offset_in_lvq_mode_SN[mode][bits-min_lat_bits_SN[mode]]
                     : offset_lvq_modes_pred[mode] + offset_in_lvq_mode_pred[mode][bits-min_lat_bits_pred[mode]];
        short *counts=safe ? s.no_scales[row] : s.no_scales_p[row];
        unsigned *offset=safe ? s.offset_scale1[row] : s.offset_scale1_p[row];
        unsigned divisor=safe ? s.offset_scale2[row][counts[1]] : s.offset_scale2_p[row][counts[1]];
        printf("MODE %d %d %u %u\n",layout,bits,divisor,offset[counts[0]]);
        for (int stage=0; stage<counts[0]; ++stage)
        {
            float gain=safe ? scales[row][stage] : scales_p[row][stage];
            int leaders=safe ? no_lead[row][stage] : no_lead_p[row][stage];
            for (int leader=0; leader<leaders; ++leader)
            {
                double norm=0;
                int all_nonzero=1;
                for (int i=0; i<no_vals[leader]; ++i)
                {
                    norm += no_vals_ind[leader][i] * (double)vals[leader][i]*vals[leader][i]*gain*gain;
                    if (vals[leader][i]==0) all_nonzero=0;
                }
                printf("INTERVAL %u %u %d %d %.9g %.12g %d %d %d %d\n",offset[stage]+table_no_cv[leader],
                       offset[stage]+table_no_cv[leader+1],stage,leader,gain,norm,no_vals[leader],
                       all_nonzero,pi0[leader],pl_par[leader]);
            }
        }
    }
}
