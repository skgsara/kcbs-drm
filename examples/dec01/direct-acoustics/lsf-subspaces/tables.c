/* Public TS 26.443 optimum-lattice codebooks. No frame or bitstream input. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include "prot.h"
#include "rom_com.h"

static Decoder_State state;

static void out(const void *p, size_t n) {
    if (fwrite(p, 1, n, stdout) != n) exit(1);
}

int main(void) {
    init_lvq(state.offset_scale1, state.offset_scale2, state.offset_scale1_p,
             state.offset_scale2_p, state.no_scales, state.no_scales_p);
    for (int k = 0; k < 3; ++k) {
        int safe = k == 0, type = k == 2 ? INACTIVE : AUDIO;
        short sm, pm, ss, ps, sl[16] = {0}, pl[16] = {0}, sb[16] = {0}, pb[16] = {0};
        short prediction = find_pred_mode(type, SWB, INT_FS_12k8, &sm, &pm, 13200);
        int total = LSF_bits_tbl[LSF_BIT_ALLOC_IDX(ACELP_11k60, type)];
        lsf_allocate(total-(prediction>>1), sm, pm, &ss, &ps, sl, pl, sb, pb);
        int stages=safe ? ss : ps, mode=safe ? sm : pm;
        short *bits=safe ? sb : pb;
        int width=bits[stages-1];
        if (total!=31 || stages<1 || stages>2 || prediction!=(k==2?1:2)) return 2;
        int index=safe ? offset_lvq_modes_SN[mode]+offset_in_lvq_mode_SN[mode][width-min_lat_bits_SN[mode]]
                       : offset_lvq_modes_pred[mode]+offset_in_lvq_mode_pred[mode][width-min_lat_bits_pred[mode]];
        unsigned *a=safe ? &state.offset_scale1[0][0] : &state.offset_scale1_p[0][0];
        unsigned *b=safe ? &state.offset_scale2[0][0] : &state.offset_scale2_p[0][0];
        short *s=safe ? &state.no_scales[0][0] : &state.no_scales_p[0][0];
        uint32_t nq=a[index*(MAX_NO_SCALES+1)+s[2*index]], nr=b[index*(MAX_NO_SCALES+1)+s[2*index+1]];
        uint32_t levels=stages==1 ? 1 : 1u<<bits[0];
        uint32_t meta[]={k, prediction, sm, pm, total, levels, width, nq, nr};
        out(meta, sizeof(meta));
        out(ModeMeans[sm], M*sizeof(float));
        if (stages==1) {
            float zero[M]={0};
            out(zero,sizeof(zero));
        } else {
            int code=safe ? CB_lsf[mode] : CB_p_lsf[mode];
            out(safe ? Quantizers[code] : Quantizers_p[code], levels*M*sizeof(float));
        }
        for (uint32_t q=0; q<nq; ++q) {
            const uint32_t ord=q*nr;
            short limbs[]={ord&32767,(ord>>15)&32767,ord>>30};
            float vec[M];
            if (deindex_lvq(limbs,vec,mode,safe,width,a,b,s)) return 3;
            out(vec,8*sizeof(float));
        }
    }
    return 0;
}
