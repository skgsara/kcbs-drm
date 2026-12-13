/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs.h"

#include <cassert>
#include <cstring>

int main()
{
    kcbs_config cfg;
    kcbs_ctx *ctx = 0;

    kcbs_config_default(&cfg);
    assert(cfg.abi == KCBS_ABI_VERSION);
    assert(kcbs_open(&cfg, &ctx) == KCBS_OK);
    assert(ctx != 0);

    kcbs_stats st;
    std::memset(&st, 0, sizeof(st));
    st.struct_size = static_cast<uint32_t>(sizeof(st));
    assert(kcbs_get_stats(ctx, &st) == KCBS_OK);
    assert(std::strncmp(kcbs_version(), "libkcbs-core ", 13) == 0);

    kcbs_close(ctx);
    return 0;
}
