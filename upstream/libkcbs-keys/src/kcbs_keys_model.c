/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <stdlib.h>

#include "kcbs_keys_internal.h"

int kcbs_keys_model_open(const uint8_t *kmtk_bytes, size_t kmtk_len,
                         kcbs_keys_model **out)
{
    uint16_t version;
    uint16_t flags;
    uint16_t vocab_size;
    uint16_t fill_idx;
    uint16_t pad_idx;
    uint16_t reserved0;
    uint32_t nnz;
    uint32_t reserved1;
    uint32_t hdr_crc32;
    uint32_t reserved2;
    uint64_t expected_len;
    uint64_t off_lp_unit;
    uint64_t off_lp_unit0;
    uint64_t off_vocab;
    uint64_t off_row_def;
    uint64_t off_row_ptr;
    uint64_t off_col_idx;
    uint64_t off_vals;
    uint32_t crc;
    static const uint8_t zero4[4] = {0u, 0u, 0u, 0u};
    uint32_t i;
    uint32_t r;
    uint32_t prev_rp;
    kcbs_keys_model *m;

    if (out != NULL) {
        *out = NULL;
    }
    if (kmtk_bytes == NULL || out == NULL) {
        return KCBS_E_ARG;
    }
    if (kmtk_len < KCBS_KMTK_HEADER_BYTES) {
        return KCBS_E_FORMAT;
    }

    if (kmtk_bytes[0] != KCBS_KMTK_MAGIC0 ||
        kmtk_bytes[1] != KCBS_KMTK_MAGIC1 ||
        kmtk_bytes[2] != KCBS_KMTK_MAGIC2 ||
        kmtk_bytes[3] != KCBS_KMTK_MAGIC3) {
        return KCBS_E_FORMAT;
    }

    version = kcbs_read_le16(kmtk_bytes + 4u);
    flags = kcbs_read_le16(kmtk_bytes + 6u);
    vocab_size = kcbs_read_le16(kmtk_bytes + 8u);
    fill_idx = kcbs_read_le16(kmtk_bytes + 10u);
    pad_idx = kcbs_read_le16(kmtk_bytes + 12u);
    reserved0 = kcbs_read_le16(kmtk_bytes + 14u);
    nnz = kcbs_read_le32(kmtk_bytes + 16u);
    reserved1 = kcbs_read_le32(kmtk_bytes + 20u);
    hdr_crc32 = kcbs_read_le32(kmtk_bytes + 56u);
    reserved2 = kcbs_read_le32(kmtk_bytes + 60u);

    if (version != KCBS_KMTK_VERSION || flags != 0u) {
        return KCBS_E_FORMAT;
    }
    if (vocab_size < 3u) {
        return KCBS_E_FORMAT;
    }
    if (fill_idx < 1u || fill_idx >= vocab_size) {
        return KCBS_E_FORMAT;
    }
    if (pad_idx < 1u || pad_idx >= vocab_size || pad_idx == fill_idx) {
        return KCBS_E_FORMAT;
    }
    if (reserved0 != 0u || reserved1 != 0u || reserved2 != 0u) {
        return KCBS_E_FORMAT;
    }
    if ((uint64_t)nnz > (uint64_t)vocab_size * (uint64_t)vocab_size) {
        return KCBS_E_FORMAT;
    }

    expected_len = UINT64_C(655428)
        + UINT64_C(8) * (uint64_t)vocab_size
        + UINT64_C(6) * (uint64_t)nnz;
    if ((uint64_t)kmtk_len != expected_len) {
        return KCBS_E_FORMAT;
    }

    crc = kcbs_keys_crc32_init();
    crc = kcbs_keys_crc32_update(crc, kmtk_bytes, 56u);
    crc = kcbs_keys_crc32_update(crc, zero4, 4u);
    crc = kcbs_keys_crc32_update(crc, kmtk_bytes + 60u, kmtk_len - 60u);
    crc = kcbs_keys_crc32_final(crc);
    if (crc != hdr_crc32) {
        return KCBS_E_FORMAT;
    }

    off_lp_unit = UINT64_C(64);
    off_lp_unit0 = off_lp_unit + UINT64_C(65536) * UINT64_C(4);
    off_vocab = off_lp_unit0 + UINT64_C(65536) * UINT64_C(4);
    off_row_def = off_vocab + UINT64_C(65536) * UINT64_C(2);
    off_row_ptr = off_row_def + UINT64_C(4) * (uint64_t)vocab_size;
    off_col_idx = off_row_ptr + UINT64_C(4) * ((uint64_t)vocab_size + UINT64_C(1));
    off_vals = off_col_idx + UINT64_C(2) * (uint64_t)nnz;

    for (i = 0u; i < 65536u; i++) {
        uint32_t b0 = kcbs_read_le32(kmtk_bytes + (size_t)(off_lp_unit + (uint64_t)i * UINT64_C(4)));
        uint32_t b1 = kcbs_read_le32(kmtk_bytes + (size_t)(off_lp_unit0 + (uint64_t)i * UINT64_C(4)));
        uint16_t vi = kcbs_read_le16(kmtk_bytes + (size_t)(off_vocab + (uint64_t)i * UINT64_C(2)));

        if ((b0 & UINT32_C(0x7F800000)) == UINT32_C(0x7F800000) ||
            (b1 & UINT32_C(0x7F800000)) == UINT32_C(0x7F800000)) {
            return KCBS_E_FORMAT;
        }
        if (vi >= vocab_size) {
            return KCBS_E_FORMAT;
        }
    }

    if (kcbs_read_le16(kmtk_bytes + (size_t)(off_vocab + UINT64_C(0xBBBB) * UINT64_C(2))) != fill_idx ||
        kcbs_read_le16(kmtk_bytes + (size_t)off_vocab) != pad_idx) {
        return KCBS_E_FORMAT;
    }

    for (r = 0u; r < (uint32_t)vocab_size; r++) {
        uint32_t bd = kcbs_read_le32(kmtk_bytes + (size_t)(off_row_def + (uint64_t)r * UINT64_C(4)));
        if ((bd & UINT32_C(0x7F800000)) == UINT32_C(0x7F800000)) {
            return KCBS_E_FORMAT;
        }
    }

    prev_rp = kcbs_read_le32(kmtk_bytes + (size_t)off_row_ptr);
    if (prev_rp != 0u) {
        return KCBS_E_FORMAT;
    }
    for (r = 0u; r < (uint32_t)vocab_size; r++) {
        uint32_t next_rp = kcbs_read_le32(
            kmtk_bytes + (size_t)(off_row_ptr + (uint64_t)(r + 1u) * UINT64_C(4)));
        uint32_t k;
        uint16_t prev_col = 0u;

        if (next_rp < prev_rp || next_rp > nnz) {
            return KCBS_E_FORMAT;
        }
        for (k = prev_rp; k < next_rp; k++) {
            uint16_t c = kcbs_read_le16(
                kmtk_bytes + (size_t)(off_col_idx + (uint64_t)k * UINT64_C(2)));
            if (c >= vocab_size) {
                return KCBS_E_FORMAT;
            }
            if (k > prev_rp && c <= prev_col) {
                return KCBS_E_FORMAT;
            }
            prev_col = c;
        }
        prev_rp = next_rp;
    }
    if (prev_rp != nnz) {
        return KCBS_E_FORMAT;
    }

    for (i = 0u; i < nnz; i++) {
        uint32_t bv = kcbs_read_le32(kmtk_bytes + (size_t)(off_vals + (uint64_t)i * UINT64_C(4)));
        if ((bv & UINT32_C(0x7F800000)) == UINT32_C(0x7F800000)) {
            return KCBS_E_FORMAT;
        }
    }

    m = (kcbs_keys_model *)calloc(1u, sizeof(*m));
    if (m == NULL) {
        return KCBS_E_NOMEM;
    }

    m->lp_unit = (float *)malloc(65536u * sizeof(float));
    m->lp_unit0 = (float *)malloc(65536u * sizeof(float));
    m->vocab_index = (uint16_t *)malloc(65536u * sizeof(uint16_t));
    m->row_default = (float *)malloc((size_t)vocab_size * sizeof(float));
    m->row_ptr = (uint32_t *)malloc(((size_t)vocab_size + 1u) * sizeof(uint32_t));
    if (nnz > 0u) {
        m->col_idx = (uint16_t *)malloc((size_t)nnz * sizeof(uint16_t));
        m->vals = (float *)malloc((size_t)nnz * sizeof(float));
    }

    if (m->lp_unit == NULL || m->lp_unit0 == NULL || m->vocab_index == NULL ||
        m->row_default == NULL || m->row_ptr == NULL ||
        (nnz > 0u && (m->col_idx == NULL || m->vals == NULL))) {
        kcbs_keys_model_close(m);
        return KCBS_E_NOMEM;
    }

    m->version = version;
    m->vocab_size = vocab_size;
    m->fill_idx = fill_idx;
    m->pad_idx = pad_idx;
    m->nnz = nnz;
    memcpy(m->pmi_sha256, kmtk_bytes + 24u, 32u);
    kcbs_keys_sha256(kmtk_bytes, kmtk_len, m->kmtk_sha256);

    for (i = 0u; i < 65536u; i++) {
        m->lp_unit[i] = kcbs_read_f32_le(kmtk_bytes + (size_t)(off_lp_unit + (uint64_t)i * UINT64_C(4)));
        m->lp_unit0[i] = kcbs_read_f32_le(kmtk_bytes + (size_t)(off_lp_unit0 + (uint64_t)i * UINT64_C(4)));
        m->vocab_index[i] = kcbs_read_le16(kmtk_bytes + (size_t)(off_vocab + (uint64_t)i * UINT64_C(2)));
    }
    for (r = 0u; r < (uint32_t)vocab_size; r++) {
        m->row_default[r] = kcbs_read_f32_le(kmtk_bytes + (size_t)(off_row_def + (uint64_t)r * UINT64_C(4)));
    }
    for (r = 0u; r <= (uint32_t)vocab_size; r++) {
        m->row_ptr[r] = kcbs_read_le32(kmtk_bytes + (size_t)(off_row_ptr + (uint64_t)r * UINT64_C(4)));
    }
    for (i = 0u; i < nnz; i++) {
        m->col_idx[i] = kcbs_read_le16(kmtk_bytes + (size_t)(off_col_idx + (uint64_t)i * UINT64_C(2)));
        m->vals[i] = kcbs_read_f32_le(kmtk_bytes + (size_t)(off_vals + (uint64_t)i * UINT64_C(4)));
    }

    *out = m;
    return KCBS_OK;
}

void kcbs_keys_model_close(kcbs_keys_model *model)
{
    if (model == NULL) {
        return;
    }
    free(model->lp_unit);
    free(model->lp_unit0);
    free(model->vocab_index);
    free(model->row_default);
    free(model->row_ptr);
    free(model->col_idx);
    free(model->vals);
    free(model);
}

int kcbs_keys_model_get_info(const kcbs_keys_model *model,
                             kcbs_keys_model_info *info)
{
    uint32_t saved_size;

    if (model == NULL || info == NULL || info->struct_size < sizeof(*info)) {
        return KCBS_E_ARG;
    }
    saved_size = info->struct_size;
    memset(info, 0, sizeof(*info));
    info->struct_size = saved_size;
    info->version = model->version;
    info->vocab_size = model->vocab_size;
    info->fill_idx = model->fill_idx;
    info->pad_idx = model->pad_idx;
    info->nnz = model->nnz;
    memcpy(info->pmi_sha256, model->pmi_sha256, 32u);
    memcpy(info->kmtk_sha256, model->kmtk_sha256, 32u);
    return KCBS_OK;
}

float kcbs_keys_pmi_at(const kcbs_keys_model *model, uint16_t r, uint16_t c)
{
    uint32_t lo = model->row_ptr[r];
    uint32_t hi = model->row_ptr[(uint32_t)r + 1u];

    while (lo < hi) {
        uint32_t mid = lo + ((hi - lo) >> 1);
        uint16_t col = model->col_idx[mid];
        if (col < c) {
            lo = mid + 1u;
        } else if (col > c) {
            hi = mid;
        } else {
            return model->vals[mid];
        }
    }
    return model->row_default[r];
}

float kcbs_keys_cross_pmi_at(const kcbs_keys_model *model, uint16_t r, uint16_t c)
{
    if (r == model->fill_idx || r == model->pad_idx ||
        c == model->fill_idx || c == model->pad_idx) {
        return 0.0f;
    }
    return kcbs_keys_pmi_at(model, r, c);
}
