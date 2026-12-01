/* EXPLORATORY helper for the roles 2-3 design note (not registered).
 *
 * Exact LSF LVQ index-range check of the EVS float reference decoder, for TCX20 at 13.2 kbps SWB
 * (coder type AUDIO, bwidth WB+, 12.8 kHz core).  It calls the reference functions unchanged:
 * init_lvq(), find_pred_mode(), lsf_allocate() and deindex_lvq() (lib_com/mslvq_com.c, lsf_tools.c),
 * linked from the TCX20 probe's lib_com object files (work/a3h/tcx20/probe/obj, compiled from
 * work/ref/evs/src/c-code/lib_com without changes).  deindex_lvq() returns the flag that lsf_end_dec()
 * ORs into st->BER_detect (lib_dec/lsf_dec.c:454-466).
 *
 *   lvq_range_harness info              -> one line of JSON: allocation and the LVQ offset totals N1, N2
 *   lvq_range_harness check IN OUT      IN: int16 triples (sf_flag, idx0, idx1) as read from the bitstream
 *                                        (idx0 = the first-read 15-bit short, idx1 = the second-read short);
 *                                        OUT: one uint8 per triple, deindex_lvq's ber_flag
 *
 * Built by explore_lsf_lvq_range.py into a temporary directory and deleted after use.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "options.h"
#include "cnst.h"
#include "prot.h"
#include "rom_com.h"

static unsigned int os1[MAX_NO_MODES+1][MAX_NO_SCALES+1], os2[MAX_NO_MODES+1][MAX_NO_SCALES+1];
static unsigned int os1p[MAX_NO_MODES_p+1][MAX_NO_SCALES+1], os2p[MAX_NO_MODES_p+1][MAX_NO_SCALES+1];
static short nsc[MAX_NO_MODES][2], nscp[MAX_NO_MODES_p][2];
static short mode_lvq, mode_lvq_p, predmode, stages0, stages1;
static short levels0[MAX_VQ_STAGES], levels1[MAX_VQ_STAGES], bits0[MAX_VQ_STAGES], bits1[MAX_VQ_STAGES];

static void setup(void)
{
    init_lvq(os1, os2, os1p, os2p, nsc, nscp);                         /* as init_decoder() does */
    predmode = find_pred_mode(AUDIO, 1, INT_FS_12k8, &mode_lvq, &mode_lvq_p, 13200);   /* TCX20, SWB 13.2k */
    lsf_allocate(ENDLSF_NBITS - (predmode >> 1), mode_lvq, mode_lvq_p, &stages0, &stages1, levels0, levels1,
                 bits0, bits1);
}

int main(int argc, char **argv)
{
    setup();
    if (argc >= 2 && !strcmp(argv[1], "info")) {
        short nb0 = levels0[stages0 - 1], nb1 = levels1[stages1 - 1];
        short g0 = offset_lvq_modes_SN[mode_lvq] + offset_in_lvq_mode_SN[mode_lvq][nb0 - min_lat_bits_SN[mode_lvq]];
        short g1 = offset_lvq_modes_pred[mode_lvq_p] +
                   offset_in_lvq_mode_pred[mode_lvq_p][nb1 - min_lat_bits_pred[mode_lvq_p]];
        int i;
        printf("{\"predmode\": %d, \"mode_lvq\": %d, \"mode_lvq_p\": %d, \"stages0\": %d, \"stages1\": %d, ",
               predmode, mode_lvq, mode_lvq_p, stages0, stages1);
        printf("\"bits0\": [");
        for (i = 0; i < stages0; i++) printf("%s%d", i ? ", " : "", bits0[i]);
        printf("], \"bits1\": [");
        for (i = 0; i < stages1; i++) printf("%s%d", i ? ", " : "", bits1[i]);
        printf("], \"lvq_bits_sn\": %d, \"lvq_bits_ar\": %d, \"mode_glb_sn\": %d, \"mode_glb_ar\": %d, ", nb0, nb1, g0, g1);
        printf("\"N1_sn\": %u, \"N2_sn\": %u, \"N1_ar\": %u, \"N2_ar\": %u}\n",
               os1[g0][nsc[g0][0]], os2[g0][nsc[g0][1]], os1p[g1][nscp[g1][0]], os2p[g1][nscp[g1][1]]);
        return 0;
    }
    if (argc >= 4 && !strcmp(argv[1], "check")) {
        FILE *fi = fopen(argv[2], "rb"), *fo = fopen(argv[3], "wb");
        short t[3];
        float x[2 * LATTICE_DIM];
        if (!fi || !fo) { fprintf(stderr, "cannot open files\n"); return 2; }
        while (fread(t, sizeof(short), 3, fi) == 3) {
            short idx[3];
            unsigned char ber;
            idx[0] = t[1]; idx[1] = t[2]; idx[2] = 0;
            if (t[0] == 1)
                ber = (unsigned char)deindex_lvq(idx, x, mode_lvq, 1, levels0[stages0 - 1], &os1[0][0], &os2[0][0],
                                                 &nsc[0][0]);
            else
                ber = (unsigned char)deindex_lvq(idx, x, mode_lvq_p, 0, levels1[stages1 - 1], &os1p[0][0],
                                                 &os2p[0][0], &nscp[0][0]);
            fwrite(&ber, 1, 1, fo);
        }
        fclose(fi);
        fclose(fo);
        return 0;
    }
    fprintf(stderr, "usage: %s info | check IN OUT\n", argv[0]);
    return 2;
}
