/* All-pole synthesis with chronological output history across 5-ms boundaries. */
#include <stddef.h>

void synthesize(size_t blocks, const double *exc, const double *lpc, double *output)
{
    double history[16] = {0};
    size_t head = 0;
    for (size_t b = 0; b < blocks; ++b) {
        const double *a = lpc + 17*b;
        for (size_t j = 0; j < 64; ++j) {
            size_t n = 64*b+j;
            double y = exc[n];
            for (int k = 1; k <= 16; ++k)
                y -= a[k]*history[(head+16-k)%16];
            output[n] = y;
            history[head] = y;
            head = (head+1)%16;
        }
    }
}
