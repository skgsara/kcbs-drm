#include <stdio.h>
#include <stdint.h>
#include "prot.h"

/* Verify both range symbols in stock bit allocation and emit its exact shape tables. */
int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    int checks = 0;
    for (short noise = 8; noise <= 15; noise++) {
        for (short pitch = 0; pitch <= 10; pitch++) {
            for (short flag = 0; flag <= (pitch == 0); flag++) {
                for (short selected = 0; selected < 4; selected++) {
                    float energies[16];
                    short physical[16], budgets[16], sorted[16], order[16], count, length;
                    short used = pitch ? 71 : 47, bits = used;
                    for (int i = 0; i < 16; i++) energies[i] = -1.f;
                    if (selected) energies[7+selected] = 1.f;
                    bands_and_bit_alloc(flag, noise, ACELP_11k60, pitch ? 1 : 0, used,
                        &bits, energies, physical, budgets, &count, NULL, NULL, &length, INACTIVE, SWB, 0);
                    srt_vec_ind(budgets, sorted, order, count);
                    if (count != 8 || order[0] != 7 || order[1] != 6 || physical[6] != 6) return 2;
                    short adj, left, pool, kval, poolpart, pulses = 0;
                    short available = (bits - RC_BITS_RESERVED)*8;
                    bandBitsAdjustment(0, 0xffffffffu, available, 8, 8, 16, sorted[0], 0, &adj, &left, &pool);
                    conservativeL1Norm(16, adj, 1, left, 0, 0, &kval, &left, &poolpart, &pulses);
                    if (kval != 1 || adj >= 268) return 3;
                    bandBitsAdjustment(1, 268435455u, available, 8, 7, 16, sorted[1], pool, &adj, &left, &pool);
                    conservativeL1Norm(16, adj, 1, left, 0, 0, &kval, &left, &poolpart, &pulses);
                    if (kval != (pitch ? 2 : 3) || adj >= 268) return 4;
                    checks++;
                }
            }
        }
    }
    FILE *table = fopen(argv[1], "wb");
    if (!table) return 5;
    for (int pulses = 2; pulses <= 3; pulses++) {
        for (int sign = 0; sign < 2; sign++) {
            unsigned size = pulses == 2 ? 256u : 2736u;
            for (unsigned rank = 0; rank < size; rank++) {
                unsigned int memory[1+KMAX_NON_DIRECT+1];
                PvqEntry entry = get_size_mpvq_calc_offset(16, pulses, memory);
                if (entry.size != size) return 6;
                short vec[16];
                int8_t values[16];
                entry.index = rank;
                entry.lead_sign_ind = sign;
                mpvq_decode_vec(&entry, memory, vec);
                for (int i = 0; i < 16; i++) values[i] = (int8_t)vec[i];
                if (fwrite(values, sizeof(values), 1, table) != 1) return 7;
            }
        }
    }
    if (fclose(table)) return 8;
    printf("%d stock allocations and 5984 signed stock vectors\n", checks);
    return 0;
}
