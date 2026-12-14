/* SPDX-License-Identifier: MIT */
#ifndef KCBS_PLUGIN_DECODER_H
#define KCBS_PLUGIN_DECODER_H

#include "kcbs_evs.h"

/* Internal operations return KCBS_EVS_OK or a negative ABI error. A failed
 * create releases all its allocations. Release consumes the handle even on
 * error. A null input means an erasure. */
int decoder_create(uint32_t hz, kcbs_evs **out);
size_t decoder_samples(const kcbs_evs *h);
int decoder_step(kcbs_evs *h, const uint8_t *input, int16_t *pcm,
                 uint8_t *flag);
int decoder_release(kcbs_evs *h);

#endif
