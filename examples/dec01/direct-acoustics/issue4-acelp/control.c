/* Apply the issue #4 speech treatment only where a locally constructed frame
 * map identifies a partial word. Read that map once per simulated frame. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "prot.h"

static int partial;
static int adjust;
static FILE *map;
extern long frame;

void control_frame(void)
{
    if (!map) {
        map = fopen(getenv("ISSUE4_MAP"), "rb");
        if (!map) { perror("frame map"); exit(1); }
        adjust = getenv("ISSUE4_ADJUST") != NULL;
    }
    partial = fgetc(map);
    if (partial != 0 && partial != 1) { fprintf(stderr, "invalid map\n"); exit(1); }
}

static int eligible(Decoder_State *st)
{
    if (!partial || st->bfi || st->total_brate != 13200 || st->bwidth != SWB || st->L_frame != 256)
        return 0;
    int family = get_indice(st, 0, 8) & 0xfc;
    return family == 0x50 || family == 0x58;
}

void control_gains(Decoder_State *st, int subframe, float *pitch, float *fixed, float *normalized)
{
    if (!eligible(st)) return;
    float before_pitch = *pitch, before_fixed = *fixed;
    if (adjust) {
        if (*pitch > .90f) *pitch = .90f;
        *fixed *= .85f;
        *normalized *= .85f;
    }
    fprintf(stderr, "GAIN %ld %d %.9g %.9g %.9g %.9g\n", frame, subframe/64,
            before_pitch, *pitch, before_fixed, *fixed);
}

void control_highband(Decoder_State *st, float *signal, int samples)
{
    if (!eligible(st)) return;
    float peak = 0.f;
    for (int i=0; i<samples; i++) {
        if (fabsf(signal[i]) > peak) peak = fabsf(signal[i]);
        if (adjust) signal[i] = 0.f;
    }
    fprintf(stderr, "HIGH %ld %d %.9g %d\n", frame, samples, peak, adjust);
}
