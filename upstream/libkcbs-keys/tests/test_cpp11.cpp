/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <cassert>
#include <cstring>

#include "kcbs.h"
#include "kcbs_keys.h"

int main(void)
{
    kcbs_keys_config cfg;
    uint8_t tails[3][KCBS_TAIL_BYTES];
    uint8_t ks[KCBS_KEY_BYTES];
    uint8_t dec = 0u;
    uint8_t acc = 0u;
    uint8_t m8u = 0u;
    size_t found = 99u;

    assert(kcbs_version() != NULL);
    assert(kcbs_keys_version() != NULL);
    assert(std::strcmp(kcbs_keys_version(), "libkcbs-keys 1.0.0") == 0);
    assert(kcbs_keys_strerror(KCBS_E_FORMAT) != NULL);

    kcbs_keys_config_default(&cfg);
    assert(cfg.struct_size == sizeof(cfg));
    assert(cfg.abi == KCBS_KEYS_ABI_VERSION);
    assert(cfg.beam == KCBS_KEYS_DEFAULT_BEAM);
    assert(cfg.cycle_beam == KCBS_KEYS_DEFAULT_CYCLE_BEAM);

    std::memset(tails, 0, sizeof(tails));
    assert(kcbs_keys_idle_key(tails, ks) == 0);

    assert(kcbs_keys_evaluate_accept(0x7u, KCBS_KEY_PROV_TEXT,
                                     5.0f, 5.0f, KCBS_ACCEPT_MARGIN_F, 0,
                                     &dec, &acc, &m8u) == KCBS_OK);
    assert(dec == KCBS_KEY_DEC_ACCEPTED);
    assert(acc == 1u);
    assert(m8u == 1u);

    assert(kcbs_text_parse_buffer(NULL, NULL, 0u, 0u, NULL, 0u, &found) == KCBS_OK);
    assert(found == 0u);

    kcbs_keys_close(NULL);
    kcbs_keys_model_close(NULL);
    return 0;
}
