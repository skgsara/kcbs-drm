// libstdc++ reference outputs: std::mt19937_64(seed) raw outputs and uniform_int_distribution<int>(0,255) bytes.
#include <cstdio>
#include <cstdlib>
#include <random>
int main(int argc, char **argv) {
    for (int a = 1; a < argc; a++) {
        unsigned long long s = strtoull(argv[a], 0, 10);
        std::mt19937_64 g(s);
        printf("seed %llu raw", s);
        for (int i = 0; i < 8; i++) printf(" %llu", (unsigned long long)g());
        std::mt19937_64 h(s); std::uniform_int_distribution<int> d(0, 255);
        printf(" uid256");
        for (int i = 0; i < 16; i++) printf(" %d", d(h));
        printf("\n");
    }
}
