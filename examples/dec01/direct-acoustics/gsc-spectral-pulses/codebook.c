#include <stdio.h>
#include "prot.h"

/* Enumerate the stock 16-dimensional, two-pulse codebook for both native leading-sign states. */
int main(void) {
    for (short sign = 0; sign < 2; sign++) {
      for (unsigned int i = 0; i < 256; i++) {
        unsigned int memory[1+KMAX_NON_DIRECT+1];
        short vec[16];
        PvqEntry entry = get_size_mpvq_calc_offset(16, 2, memory);
        if (entry.size != 256) return 1;
        entry.index = i;
        entry.lead_sign_ind = sign;
        mpvq_decode_vec(&entry, memory, vec);
        for (int j=0; j<16; j++) {
            signed char pulse = (signed char)vec[j];
            if (fwrite(&pulse,1,1,stdout) != 1) return 2;
        }
      }
    }
    return 0;
}
