#include "prot.h"
#include <stdlib.h>

static int frame_number = -1;
static int current_class = -1;
static int first_bit = -1;
static FILE *records = NULL;

short __real_read_indices(Decoder_State *, FILE *, short);
short __wrap_read_indices(Decoder_State *st, FILE *stream, short rewind_flag)
{
    short good = __real_read_indices(st, stream, rewind_flag);
    if (good && !rewind_flag) {
        ++frame_number;
        current_class = -1;
        first_bit = -1;
    }
    return good;
}

void capture_transition(int tc)
{
    current_class = tc;
}

void capture_tbe_begin(int pos)
{
    first_bit = pos;
}

void capture_tbe_end(int pos, int shape, int frame_gain, const short *lsf,
                     int mirror, int grid, const float *final_lsf, const float *gains, float level)
{
    if (records == NULL) {
        records = fopen(getenv("KCBS_TBE_TSV"), "wx");
        if (records == NULL) exit(2);
        fprintf(records, "row\ttc\tbegin\tend\tshape\tframe\tq0\tq1\tq2\tq3\tq4\tmirror\tgrid");
        for (int i=0; i<LPC_SHB_ORDER; ++i) fprintf(records, "\tQ_lsf%d", i);
        fprintf(records, "\tframe_gain");
        for (int i=0; i<NUM_SHB_SUBFR; ++i) fprintf(records, "\tshape_gain%d", i);
        fputc('\n', records);
    }
    fprintf(records, "%d\t%d\t%d\t%d\t%d\t%d", frame_number, current_class, first_bit, pos, shape, frame_gain);
    for (int i=0; i<NUM_Q_LSF; ++i) fprintf(records, "\t%d", lsf[i]);
    fprintf(records, "\t%d\t%d", mirror, grid);
    for (int i=0; i<LPC_SHB_ORDER; ++i) fprintf(records, "\t%a", (double)final_lsf[i]);
    fprintf(records, "\t%a", (double)level);
    for (int i=0; i<NUM_SHB_SUBFR; ++i) fprintf(records, "\t%a", (double)gains[i]);
    fputc('\n', records);
}
