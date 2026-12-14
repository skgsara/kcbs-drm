/* SPDX-License-Identifier: MIT */
#include "kcbs_evs.h"

#include <assert.h>
#include <dlfcn.h>
#include <string.h>

/* The loader returns an object pointer. Copy its representation on Linux
 * to avoid a non-standard function pointer cast. */
#define LOOKUP(dest, symbol) do {                       \
    void *address = dlsym(lib, (symbol));               \
    assert(address && sizeof(dest) == sizeof address);  \
    memcpy(&(dest), &address, sizeof(dest));            \
} while (0)

int main(int argc, char **argv)
{
    void *lib;
    kcbs_evs *h;
    kcbs_evs_abi_fn version;
    kcbs_evs_open_fn create;
    kcbs_evs_close_fn release;
    kcbs_evs_frame_fn decode;
    kcbs_evs_audit_fn audit;
    int16_t samples[160];
    uint8_t erased = 1;

    assert(argc == 3);
    lib = dlopen(argv[1], RTLD_LOCAL | RTLD_NOW);
    assert(lib);
    LOOKUP(version, KCBS_EVS_SYM_ABI);
    LOOKUP(create, KCBS_EVS_SYM_OPEN);
    LOOKUP(decode, KCBS_EVS_SYM_FRAME);
    LOOKUP(release, KCBS_EVS_SYM_CLOSE);
    assert(version() == 1);
    assert(create(8000, &h) == KCBS_EVS_OK);
    assert(decode(h, NULL, 0, 1, samples, 160) == 160);
    if (argv[2][0] == '1') {
        LOOKUP(audit, KCBS_EVS_SYM_AUDIT);
        assert(audit(NULL, &erased, 1, NULL) == 0);
    } else {
        assert(!dlsym(lib, KCBS_EVS_SYM_AUDIT));
    }
    release(h);
    assert(dlclose(lib) == 0);
    return 0;
}
