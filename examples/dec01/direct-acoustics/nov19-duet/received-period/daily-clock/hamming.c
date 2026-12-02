#include <stdint.h>
#include <stddef.h>

/* Exact total Hamming distance at each possible aligned Chromaprint word. */
void scan(const uint32_t *daily, size_t n, const uint32_t *query, size_t m, uint32_t *out) {
    if (m == 0 || m > n) return;
    for (size_t i = 0; i <= n - m; ++i) {
        unsigned int errors = 0;
        for (size_t t = 0; t < m; ++t)
            errors += __builtin_popcount(daily[i + t] ^ query[t]);
        out[i] = errors;
    }
}
