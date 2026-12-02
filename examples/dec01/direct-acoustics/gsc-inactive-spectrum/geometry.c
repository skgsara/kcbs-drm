#include <stdio.h>
#include "prot.h"

/* Check the public allocation without a radio frame or private syntax input. */
int main(void)
{
    short checks = 0;
    for (short noise = 8; noise <= 15; noise++) {
        for (short pitch = 0; pitch <= 10; pitch++) {
            for (short flag = 0; flag <= (pitch==0); flag++) {
                for (short selected = 0; selected < 4; selected++) {
                    float energies[16];
                    short physical[16], budgets[16], count, length;
                    short used = pitch ? 71 : 47;
                    short bits = used;
                    for (int i=0; i<16; i++) energies[i] = -1.f;
                    if (selected) energies[7+selected] = 1.f;
                    bands_and_bit_alloc(flag, noise, ACELP_11k60, pitch ? 1 : 0, used, &bits,
                        energies, physical, budgets, &count, NULL, NULL, &length, INACTIVE, SWB, 0);
                    if (count!=8 || bits!=(pitch ? 135 : 159) || budgets[7]!=48) return 1;
                    for (int i=0; i<7; i++) if (budgets[i]<=48 || physical[i]!=i) return 2;
                    short adj, left, pool, kval, poolpart, pulses=0;
                    bandBitsAdjustment(0,0xffffffffu,(bits-RC_BITS_RESERVED)*8,8,8,16,budgets[7],0,&adj,&left,&pool);
                    conservativeL1Norm(16,adj,1,left,0,0,&kval,&left,&poolpart,&pulses);
                    if(kval!=1 || adj>=268 || pulses!=1) return 3;
                    short expected= (selected && selected<=(noise<=9 ? 4 : 2)) ? 6+selected : 0;
                    if(physical[7]!=expected) return 4;
                    checks++;
                }
            }
        }
    }
    printf("%d allocations passed\n",checks);
    return 0;
}
