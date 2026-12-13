/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <stdlib.h>

#include "kcbs_keys_internal.h"

static const uint8_t k_idle_prefix[27] = {
    0x68u, 0xf0u,
    0x54u, 0x65u, 0x78u, 0x74u, 0x4du, 0x65u, 0x73u, 0x73u,
    0x61u, 0x67u, 0x65u, 0x20u, 0x69u, 0x73u, 0x20u, 0x73u,
    0x65u, 0x6eu, 0x64u, 0x69u, 0x6eu, 0x67u, 0x2eu, 0x2eu,
    0x2eu
};

int kcbs_keys_idle_key(const uint8_t tails[3][KCBS_TAIL_BYTES],
                       uint8_t ks_out[KCBS_KEY_BYTES])
{
    uint8_t cand_k[KCBS_KEY_BYTES];
    uint8_t msg[32];
    uint16_t crc;
    size_t i;

    if (tails == NULL || ks_out == NULL) {
        return KCBS_E_ARG;
    }

    for (i = 0u; i < KCBS_KEY_BYTES; i++) {
        cand_k[i] = (uint8_t)(tails[0][i] ^ 0xFFu);
    }
    for (i = 0u; i < KCBS_TAIL_BYTES; i++) {
        msg[i] = (uint8_t)(tails[1][i] ^ cand_k[i]);
        msg[16u + i] = (uint8_t)(tails[2][i] ^ cand_k[i]);
    }
    if (memcmp(msg, k_idle_prefix, sizeof(k_idle_prefix)) != 0) {
        return 0;
    }
    crc = kcbs_crc16(msg, sizeof(k_idle_prefix));
    if (msg[27] != (uint8_t)(crc >> 8) || msg[28] != (uint8_t)(crc & 0xFFu)) {
        return 0;
    }
    memcpy(ks_out, cand_k, KCBS_KEY_BYTES);
    return 1;
}

int kcbs_keys_scratch_init(kcbs_keys_solve_scratch *sc, uint32_t beam_cap)
{
    size_t b = (size_t)beam_cap;
    size_t bb;

    memset(sc, 0, sizeof(*sc));
    if (beam_cap < KCBS_KEYS_MIN_BEAM || beam_cap > KCBS_KEYS_MAX_BEAM) {
        return KCBS_E_ARG;
    }
    bb = b * b;
    sc->beam_cap = beam_cap;
    sc->col_scores = (float *)malloc(65536u * sizeof(float));
    sc->cand = (uint16_t *)malloc(8u * b * sizeof(uint16_t));
    sc->emis = (double *)malloc(8u * b * sizeof(double));
    sc->trans = (double *)malloc(7u * bb * sizeof(double));
    sc->cross = (double *)malloc(bb * sizeof(double));
    sc->bwd = (double *)malloc(b * sizeof(double));
    sc->new_bwd = (double *)malloc(b * sizeof(double));
    sc->chain0 = (double *)malloc(b * sizeof(double));
    sc->order = (uint32_t *)malloc(b * sizeof(uint32_t));
    sc->fwd = (double *)malloc(8u * b * sizeof(double));
    sc->bw = (double *)malloc(8u * b * sizeof(double));
    sc->arg = (uint16_t *)malloc(7u * b * sizeof(uint16_t));
    sc->maxmarg = (double *)malloc(8u * b * sizeof(double));

    if (sc->col_scores == NULL || sc->cand == NULL || sc->emis == NULL ||
        sc->trans == NULL || sc->cross == NULL || sc->bwd == NULL ||
        sc->new_bwd == NULL || sc->chain0 == NULL || sc->order == NULL ||
        sc->fwd == NULL || sc->bw == NULL || sc->arg == NULL ||
        sc->maxmarg == NULL) {
        kcbs_keys_scratch_free(sc);
        return KCBS_E_NOMEM;
    }
    return KCBS_OK;
}

void kcbs_keys_scratch_free(kcbs_keys_solve_scratch *sc)
{
    if (sc == NULL) {
        return;
    }
    free(sc->col_scores);
    free(sc->cand);
    free(sc->emis);
    free(sc->trans);
    free(sc->cross);
    free(sc->bwd);
    free(sc->new_bwd);
    free(sc->chain0);
    free(sc->order);
    free(sc->fwd);
    free(sc->bw);
    free(sc->arg);
    free(sc->maxmarg);
    memset(sc, 0, sizeof(*sc));
}

static inline int key_better(const float *scores, uint16_t a, uint16_t b)
{
    float sa = scores[a];
    float sb = scores[b];
    return (sa > sb) || (sa == sb && a < b);
}

static void minheap_sift_down(uint16_t *heap, uint32_t n, uint32_t idx, const float *scores)
{
    uint16_t item = heap[idx];

    for (;;) {
        uint32_t left = 2u * idx + 1u;
        uint32_t right = left + 1u;
        uint32_t worst = idx;
        uint16_t wkey = item;

        if (left < n && key_better(scores, wkey, heap[left])) {
            worst = left;
            wkey = heap[left];
        }
        if (right < n && key_better(scores, wkey, heap[right])) {
            worst = right;
        }
        if (worst == idx) {
            break;
        }
        heap[idx] = heap[worst];
        idx = worst;
    }
    heap[idx] = item;
}

static inline int chain0_better(const double *chain0, uint32_t a, uint32_t b)
{
    double ca = chain0[a];
    double cb = chain0[b];
    return (ca > cb) || (ca == cb && a < b);
}

void kcbs_keys_solve_with_scratch(const kcbs_keys_model *model,
                                  const uint8_t tails[3][KCBS_TAIL_BYTES],
                                  uint8_t present_mask,
                                  uint32_t beam,
                                  uint32_t cycle_beam,
                                  uint8_t has_prev_unit,
                                  uint16_t prev_unit,
                                  uint8_t has_next_unit,
                                  uint16_t next_unit,
                                  kcbs_keys_solve_scratch *sc,
                                  kcbs_key_result *out)
{
    uint16_t tails_unit[3][KCBS_TAIL_UNITS];
    uint32_t phases[3];
    uint32_t n_phases = 0u;
    uint32_t p;
    uint32_t u;
    uint32_t i;
    uint32_t j;
    uint32_t s;
    uint32_t best_idx[KCBS_TAIL_UNITS];
    double best_total;
    int have_best = 0;
    double neg_inf = kcbs_f64_neg_inf();

    if (present_mask == 0x7u && kcbs_keys_idle_key(tails, out->ks) == 1) {
        float pos_inf_f = kcbs_f32_pos_inf();
        out->provenance = KCBS_KEY_PROV_IDLE;
        out->prev_unit_used = 0u;
        out->margin5 = pos_inf_f;
        out->margin8 = pos_inf_f;
        for (u = 0u; u < KCBS_TAIL_UNITS; u++) {
            out->column_margin[u] = pos_inf_f;
        }
        out->score = kcbs_f64_pos_inf();
        return;
    }

    for (p = 0u; p < 3u; p++) {
        if ((present_mask >> p) & 1u) {
            phases[n_phases++] = p;
        }
        for (u = 0u; u < KCBS_TAIL_UNITS; u++) {
            tails_unit[p][u] = kcbs_read_le16(tails[p] + (size_t)(2u * u));
        }
    }

    /* Step 2: column emissions (float32) and top-beam selection. */
    for (u = 0u; u < KCBS_TAIL_UNITS; u++) {
        const float *lp = (u == 0u) ? model->lp_unit0 : model->lp_unit;
        int do_prev = (u == 0u && has_prev_unit != 0u && (present_mask & 0x1u) != 0u);
        int do_next = (u == 7u && has_next_unit != 0u && (present_mask & 0x4u) != 0u);
        uint16_t vi_prev = do_prev ? model->vocab_index[prev_unit] : 0u;
        uint16_t vi_next = do_next ? model->vocab_index[next_unit] : 0u;
        uint16_t tu_p0 = tails_unit[0][0];
        uint16_t tu_p2 = tails_unit[2][7];
        uint16_t *cand_u = sc->cand + (size_t)u * beam;
        double *emis_u = sc->emis + (size_t)u * beam;
        uint32_t k;

        for (k = 0u; k < 65536u; k++) {
            float acc = 0.0f;
            uint32_t pi;

            for (pi = 0u; pi < n_phases; pi++) {
                uint32_t ph = phases[pi];
                acc = (float)(acc + lp[(uint16_t)(k ^ tails_unit[ph][u])]);
            }
            if (do_prev) {
                uint16_t vi_cur = model->vocab_index[(uint16_t)(k ^ tu_p0)];
                acc = (float)(acc + kcbs_keys_cross_pmi_at(model, vi_prev, vi_cur));
            }
            if (do_next) {
                uint16_t vi_cur = model->vocab_index[(uint16_t)(k ^ tu_p2)];
                acc = (float)(acc + kcbs_keys_cross_pmi_at(model, vi_cur, vi_next));
            }
            sc->col_scores[k] = acc;
        }

        for (i = 0u; i < beam; i++) {
            cand_u[i] = (uint16_t)i;
        }
        for (i = beam / 2u; i > 0u; i--) {
            minheap_sift_down(cand_u, beam, i - 1u, sc->col_scores);
        }
        for (k = beam; k < 65536u; k++) {
            if (key_better(sc->col_scores, (uint16_t)k, cand_u[0])) {
                cand_u[0] = (uint16_t)k;
                minheap_sift_down(cand_u, beam, 0u, sc->col_scores);
            }
        }
        for (i = beam; i > 1u; i--) {
            uint16_t worst = cand_u[0];
            cand_u[0] = cand_u[i - 1u];
            cand_u[i - 1u] = worst;
            minheap_sift_down(cand_u, i - 1u, 0u, sc->col_scores);
        }

        for (i = 0u; i < beam; i++) {
            emis_u[i] = (double)sc->col_scores[cand_u[i]];
        }
    }

    /* Step 3: within-block transitions and cross-phase transitions (double). */
    for (u = 1u; u < KCBS_TAIL_UNITS; u++) {
        double *tr = sc->trans + (size_t)(u - 1u) * beam * beam;
        const uint16_t *cand_prev = sc->cand + (size_t)(u - 1u) * beam;
        const uint16_t *cand_cur = sc->cand + (size_t)u * beam;

        for (i = 0u; i < beam; i++) {
            uint16_t k_prev = cand_prev[i];
            for (j = 0u; j < beam; j++) {
                uint16_t k_cur = cand_cur[j];
                double acc = 0.0;
                uint32_t pi;

                for (pi = 0u; pi < n_phases; pi++) {
                    uint32_t ph = phases[pi];
                    uint16_t r_vi = model->vocab_index[(uint16_t)(tails_unit[ph][u - 1u] ^ k_prev)];
                    uint16_t c_vi = model->vocab_index[(uint16_t)(tails_unit[ph][u] ^ k_cur)];
                    acc += (double)kcbs_keys_pmi_at(model, r_vi, c_vi);
                }
                tr[(size_t)i * beam + j] = acc;
            }
        }
    }

    memset(sc->cross, 0, (size_t)beam * beam * sizeof(double));
    for (p = 0u; p <= 1u; p++) {
        if (((present_mask >> p) & 1u) != 0u && ((present_mask >> (p + 1u)) & 1u) != 0u) {
            const uint16_t *cand_7 = sc->cand + (size_t)7u * beam;
            const uint16_t *cand_0 = sc->cand;

            for (i = 0u; i < beam; i++) {
                uint16_t r_vi = model->vocab_index[(uint16_t)(tails_unit[p][7] ^ cand_7[i])];
                for (j = 0u; j < beam; j++) {
                    uint16_t c_vi = model->vocab_index[(uint16_t)(tails_unit[p + 1u][0] ^ cand_0[j])];
                    sc->cross[(size_t)i * beam + j] += (double)kcbs_keys_cross_pmi_at(model, r_vi, c_vi);
                }
            }
        }
    }

    /* Step 4: cycle-start selection via chain max-marginals. */
    for (i = 0u; i < beam; i++) {
        sc->bwd[i] = 0.0;
    }
    for (u = 7u; u >= 1u; u--) {
        const double *tr = sc->trans + (size_t)(u - 1u) * beam * beam;
        const double *emis_u = sc->emis + (size_t)u * beam;

        for (i = 0u; i < beam; i++) {
            const double *tr_row = tr + (size_t)i * beam;
            double mx = tr_row[0] + emis_u[0] + sc->bwd[0];

            for (j = 1u; j < beam; j++) {
                double v = tr_row[j] + emis_u[j] + sc->bwd[j];
                if (v > mx) {
                    mx = v;
                }
            }
            sc->new_bwd[i] = mx;
        }
        memcpy(sc->bwd, sc->new_bwd, (size_t)beam * sizeof(double));
    }

    for (j = 0u; j < beam; j++) {
        double max_c = sc->cross[j];
        for (i = 1u; i < beam; i++) {
            double v = sc->cross[(size_t)i * beam + j];
            if (v > max_c) {
                max_c = v;
            }
        }
        sc->chain0[j] = sc->emis[j] + sc->bwd[j] + max_c;
        sc->order[j] = j;
    }

    /* Select top cycle_beam starts via partial selection sort (tie-break smaller index). */
    for (s = 0u; s < cycle_beam; s++) {
        uint32_t best_pos = s;
        uint32_t tmp;
        for (j = s + 1u; j < beam; j++) {
            if (chain0_better(sc->chain0, sc->order[j], sc->order[best_pos])) {
                best_pos = j;
            }
        }
        tmp = sc->order[s];
        sc->order[s] = sc->order[best_pos];
        sc->order[best_pos] = tmp;
    }

    /* Step 5: exact cycle Viterbi and DP max-marginals. */
    for (i = 0u; i < 8u * beam; i++) {
        sc->maxmarg[i] = neg_inf;
    }

    best_total = neg_inf;
    memset(best_idx, 0, sizeof(best_idx));

    for (s = 0u; s < cycle_beam; s++) {
        uint32_t i0 = sc->order[s];
        uint32_t best_end = 0u;
        double best_last;

        for (i = 0u; i < beam; i++) {
            sc->fwd[i] = (i == i0) ? sc->emis[i0] : neg_inf;
        }
        for (u = 1u; u < KCBS_TAIL_UNITS; u++) {
            const double *fwd_prev = sc->fwd + (size_t)(u - 1u) * beam;
            double *fwd_cur = sc->fwd + (size_t)u * beam;
            const double *tr = sc->trans + (size_t)(u - 1u) * beam * beam;
            const double *emis_u = sc->emis + (size_t)u * beam;
            uint16_t *arg_u = sc->arg + (size_t)(u - 1u) * beam;

            for (j = 0u; j < beam; j++) {
                uint32_t bi = 0u;
                double bv = fwd_prev[0] + tr[j];

                for (i = 1u; i < beam; i++) {
                    double v = fwd_prev[i] + tr[(size_t)i * beam + j];
                    if (v > bv) {
                        bv = v;
                        bi = i;
                    }
                }
                fwd_cur[j] = bv + emis_u[j];
                arg_u[j] = (uint16_t)bi;
            }
        }

        {
            double *bw7 = sc->bw + (size_t)7u * beam;
            for (i = 0u; i < beam; i++) {
                bw7[i] = sc->cross[(size_t)i * beam + i0];
            }
        }
        for (u = 7u; u >= 1u; u--) {
            uint32_t col = u - 1u;
            double *bw_cur = sc->bw + (size_t)col * beam;
            const double *bw_next = sc->bw + (size_t)(col + 1u) * beam;
            const double *tr = sc->trans + (size_t)col * beam * beam;
            const double *emis_next = sc->emis + (size_t)(col + 1u) * beam;

            for (i = 0u; i < beam; i++) {
                const double *tr_row = tr + (size_t)i * beam;
                double mx = tr_row[0] + emis_next[0] + bw_next[0];

                for (j = 1u; j < beam; j++) {
                    double v = tr_row[j] + emis_next[j] + bw_next[j];
                    if (v > mx) {
                        mx = v;
                    }
                }
                bw_cur[i] = mx;
            }
        }

        for (i = 0u; i < 8u * beam; i++) {
            double v = sc->fwd[i] + sc->bw[i];
            if (v > sc->maxmarg[i]) {
                sc->maxmarg[i] = v;
            }
        }

        {
            const double *fwd7 = sc->fwd + (size_t)7u * beam;
            best_end = 0u;
            best_last = fwd7[0] + sc->cross[i0];
            for (i = 1u; i < beam; i++) {
                double v = fwd7[i] + sc->cross[(size_t)i * beam + i0];
                if (v > best_last) {
                    best_last = v;
                    best_end = i;
                }
            }
        }

        if (!have_best || best_last > best_total) {
            uint32_t cur = best_end;
            have_best = 1;
            best_total = best_last;
            best_idx[7] = cur;
            for (u = 7u; u >= 1u; u--) {
                cur = sc->arg[(size_t)(u - 1u) * beam + cur];
                best_idx[u - 1u] = cur;
            }
        }
    }

    /* Step 6: margins and key bytes. */
    out->provenance = KCBS_KEY_PROV_TEXT;
    out->prev_unit_used = (has_prev_unit != 0u && (present_mask & 0x1u) != 0u) ? 1u : 0u;
    out->score = best_total;

    for (u = 0u; u < KCBS_TAIL_UNITS; u++) {
        uint32_t bi = best_idx[u];
        uint16_t k = sc->cand[(size_t)u * beam + bi];
        const double *mm = sc->maxmarg + (size_t)u * beam;
        double second = neg_inf;
        int have_second = 0;

        out->ks[2u * u] = (uint8_t)(k & 0xFFu);
        out->ks[2u * u + 1u] = (uint8_t)(k >> 8);

        for (j = 0u; j < beam; j++) {
            if (j != bi && (!have_second || mm[j] > second)) {
                second = mm[j];
                have_second = 1;
            }
        }
        out->column_margin[u] = (float)(mm[bi] - second);
    }

    {
        float m5 = out->column_margin[0];
        float m8;
        for (u = 1u; u < 6u; u++) {
            if (out->column_margin[u] < m5) {
                m5 = out->column_margin[u];
            }
        }
        m8 = m5;
        for (u = 6u; u < KCBS_TAIL_UNITS; u++) {
            if (out->column_margin[u] < m8) {
                m8 = out->column_margin[u];
            }
        }
        out->margin5 = m5;
        out->margin8 = m8;
    }
}

int kcbs_keys_solve_group(const kcbs_keys_model *model,
                          const uint8_t tails[3][KCBS_TAIL_BYTES],
                          uint8_t present_mask,
                          const kcbs_key_solve_opts *opts,
                          kcbs_key_result *out)
{
    uint32_t beam = KCBS_KEYS_DEFAULT_BEAM;
    uint32_t cycle_beam = KCBS_KEYS_DEFAULT_CYCLE_BEAM;
    uint8_t has_prev = 0u;
    uint16_t prev_u = 0u;
    uint8_t has_next = 0u;
    uint16_t next_u = 0u;
    uint32_t saved_size;
    uint8_t idle_ks[KCBS_KEY_BYTES];
    kcbs_keys_solve_scratch sc;
    int rc;

    if (model == NULL || tails == NULL || out == NULL ||
        out->struct_size < sizeof(*out)) {
        return KCBS_E_ARG;
    }
    if (opts != NULL && opts->struct_size < sizeof(*opts)) {
        return KCBS_E_ARG;
    }
    if (present_mask == 0u || present_mask > 7u) {
        return KCBS_E_ARG;
    }
    if (opts != NULL) {
        if (opts->reserved0 != 0u ||
            opts->reserved[0] != 0u ||
            opts->reserved[1] != 0u ||
            opts->reserved[2] != 0u) {
            return KCBS_E_ARG;
        }
        beam = (opts->beam == 0u) ? KCBS_KEYS_DEFAULT_BEAM : opts->beam;
        cycle_beam = (opts->cycle_beam == 0u) ? KCBS_KEYS_DEFAULT_CYCLE_BEAM : opts->cycle_beam;
        if (beam < KCBS_KEYS_MIN_BEAM || beam > KCBS_KEYS_MAX_BEAM) {
            return KCBS_E_ARG;
        }
        if (cycle_beam < KCBS_KEYS_MIN_CYCLE_BEAM || cycle_beam > beam) {
            return KCBS_E_ARG;
        }
        has_prev = opts->has_prev_unit;
        prev_u = opts->prev_unit;
        has_next = opts->has_next_unit;
        next_u = opts->next_unit;
    }

    saved_size = out->struct_size;

    if (present_mask == 0x7u && kcbs_keys_idle_key(tails, idle_ks) == 1) {
        float pos_inf_f = kcbs_f32_pos_inf();
        size_t u;
        memset(out, 0, sizeof(*out));
        out->struct_size = saved_size;
        out->counter = 0u;
        out->present_mask = present_mask;
        out->provenance = KCBS_KEY_PROV_IDLE;
        out->decision = KCBS_KEY_DEC_NO_AUDIT;
        out->accepted = 0u;
        out->m8_usable = 0u;
        out->needs_audit = 1u;
        out->prev_unit_used = 0u;
        out->audit_flags = -1;
        memcpy(out->ks, idle_ks, KCBS_KEY_BYTES);
        out->margin5 = pos_inf_f;
        out->margin8 = pos_inf_f;
        for (u = 0u; u < KCBS_TAIL_UNITS; u++) {
            out->column_margin[u] = pos_inf_f;
        }
        out->score = kcbs_f64_pos_inf();
        return KCBS_OK;
    }

    rc = kcbs_keys_scratch_init(&sc, beam);
    if (rc != KCBS_OK) {
        return rc;
    }

    memset(out, 0, sizeof(*out));
    out->struct_size = saved_size;
    kcbs_keys_solve_with_scratch(model, tails, present_mask,
                                 beam, cycle_beam,
                                 has_prev, prev_u,
                                 has_next, next_u,
                                 &sc, out);
    kcbs_keys_scratch_free(&sc);

    out->counter = 0u;
    out->present_mask = present_mask;
    out->needs_audit = (present_mask == 0x7u) ? 1u : 0u;
    out->decision = (present_mask == 0x7u) ? KCBS_KEY_DEC_NO_AUDIT : KCBS_KEY_DEC_INCOMPLETE;
    out->accepted = 0u;
    out->m8_usable = 0u;
    out->audit_flags = -1;
    out->reserved0 = 0u;
    return KCBS_OK;
}
