#include <stdio.h>
#include <stdint.h>
#include "prot.h"
int main(void)
{
    for(int s=0; s<2; s++) for(unsigned i=0; i<22016; i++) {
        unsigned mem[1+KMAX_NON_DIRECT+1];
        short v[16];
        int8_t sample[16];
        PvqEntry e=get_size_mpvq_calc_offset(16,4,mem);
        if(e.size!=22016) return 1;
        e.index=i; e.lead_sign_ind=s;
        mpvq_decode_vec(&e,mem,v);
        for(int j=0;j<16;j++) sample[j]=(int8_t)v[j];
        if(fwrite(sample,sizeof(sample),1,stdout)!=1) return 2;
    }
    return 0;
}
