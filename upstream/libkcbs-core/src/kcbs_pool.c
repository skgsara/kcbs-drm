/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "kcbs_internal.h"

#include <stdlib.h>
#include <string.h>

static uint32_t hash32(uint32_t x)
{
    x *= UINT32_C(0x9e3779b1);
    x ^= x >> 16;
    return x;
}

static size_t next_pow2(size_t v)
{
    size_t p = 1u;
    while (p < v) {
        if (p > (SIZE_MAX >> 1)) {
            return 0u;
        }
        p <<= 1;
    }
    return p;
}

/* ---- Red-Black Tree keyed by uint32_t counter ---- */

static void rb_rotate_left(kcbs_ctx *ctx, kcbs_group *x)
{
    kcbs_group *y = x->right;

    x->right = y->left;
    if (y->left) {
        y->left->parent = x;
    }
    y->parent = x->parent;
    if (!x->parent) {
        ctx->held_root = y;
    } else if (x == x->parent->left) {
        x->parent->left = y;
    } else {
        x->parent->right = y;
    }
    y->left = x;
    x->parent = y;
}

static void rb_rotate_right(kcbs_ctx *ctx, kcbs_group *y)
{
    kcbs_group *x = y->left;

    y->left = x->right;
    if (x->right) {
        x->right->parent = y;
    }
    x->parent = y->parent;
    if (!y->parent) {
        ctx->held_root = x;
    } else if (y == y->parent->right) {
        y->parent->right = x;
    } else {
        y->parent->left = x;
    }
    x->right = y;
    y->parent = x;
}

static void rb_transplant(kcbs_ctx *ctx, kcbs_group *u, kcbs_group *v)
{
    if (!u->parent) {
        ctx->held_root = v;
    } else if (u == u->parent->left) {
        u->parent->left = v;
    } else {
        u->parent->right = v;
    }
    if (v) {
        v->parent = u->parent;
    }
}

kcbs_group *kcbs_rb_find(const kcbs_ctx *ctx, uint32_t counter)
{
    kcbs_group *n = ctx->held_root;

    while (n) {
        if (counter < n->counter) {
            n = n->left;
        } else if (counter > n->counter) {
            n = n->right;
        } else {
            return n;
        }
    }
    return NULL;
}

kcbs_group *kcbs_rb_min(kcbs_group *n)
{
    if (!n) {
        return NULL;
    }
    while (n->left) {
        n = n->left;
    }
    return n;
}

kcbs_group *kcbs_rb_next(const kcbs_group *n)
{
    kcbs_group *p;

    if (!n) {
        return NULL;
    }
    if (n->right) {
        return kcbs_rb_min(n->right);
    }
    p = n->parent;
    while (p && n == p->right) {
        n = p;
        p = p->parent;
    }
    return p;
}

kcbs_group *kcbs_rb_lower_bound(const kcbs_ctx *ctx, uint32_t key)
{
    kcbs_group *n = ctx->held_root;
    kcbs_group *ans = NULL;

    while (n) {
        if (n->counter >= key) {
            ans = n;
            n = n->left;
        } else {
            n = n->right;
        }
    }
    return ans;
}

void kcbs_rb_insert(kcbs_ctx *ctx, kcbs_group *z)
{
    kcbs_group *y = NULL;
    kcbs_group *x = ctx->held_root;

    while (x) {
        y = x;
        if (z->counter < x->counter) {
            x = x->left;
        } else {
            x = x->right;
        }
    }

    z->parent = y;
    z->left = NULL;
    z->right = NULL;
    z->color = KCBS_RB_RED;

    if (!y) {
        ctx->held_root = z;
    } else if (z->counter < y->counter) {
        y->left = z;
    } else {
        y->right = z;
    }

    ctx->held_count++;
    ctx->stats.groups_held = (uint64_t)ctx->held_count;

    while (z != ctx->held_root && z->parent->color == KCBS_RB_RED) {
        kcbs_group *gp = z->parent->parent;
        if (z->parent == gp->left) {
            kcbs_group *u = gp->right;
            if (u && u->color == KCBS_RB_RED) {
                z->parent->color = KCBS_RB_BLACK;
                u->color = KCBS_RB_BLACK;
                gp->color = KCBS_RB_RED;
                z = gp;
            } else {
                if (z == z->parent->right) {
                    z = z->parent;
                    rb_rotate_left(ctx, z);
                    gp = z->parent->parent;
                }
                z->parent->color = KCBS_RB_BLACK;
                gp->color = KCBS_RB_RED;
                rb_rotate_right(ctx, gp);
            }
        } else {
            kcbs_group *u = gp->left;
            if (u && u->color == KCBS_RB_RED) {
                z->parent->color = KCBS_RB_BLACK;
                u->color = KCBS_RB_BLACK;
                gp->color = KCBS_RB_RED;
                z = gp;
            } else {
                if (z == z->parent->left) {
                    z = z->parent;
                    rb_rotate_right(ctx, z);
                    gp = z->parent->parent;
                }
                z->parent->color = KCBS_RB_BLACK;
                gp->color = KCBS_RB_RED;
                rb_rotate_left(ctx, gp);
            }
        }
    }
    ctx->held_root->color = KCBS_RB_BLACK;
}

static void rb_delete_fixup(kcbs_ctx *ctx, kcbs_group *x, kcbs_group *x_parent)
{
    while (x != ctx->held_root && (!x || x->color == KCBS_RB_BLACK)) {
        if (x == x_parent->left) {
            kcbs_group *w = x_parent->right;
            if (w->color == KCBS_RB_RED) {
                w->color = KCBS_RB_BLACK;
                x_parent->color = KCBS_RB_RED;
                rb_rotate_left(ctx, x_parent);
                w = x_parent->right;
            }
            if ((!w->left || w->left->color == KCBS_RB_BLACK) &&
                (!w->right || w->right->color == KCBS_RB_BLACK)) {
                w->color = KCBS_RB_RED;
                x = x_parent;
                x_parent = x->parent;
            } else {
                if (!w->right || w->right->color == KCBS_RB_BLACK) {
                    if (w->left) {
                        w->left->color = KCBS_RB_BLACK;
                    }
                    w->color = KCBS_RB_RED;
                    rb_rotate_right(ctx, w);
                    w = x_parent->right;
                }
                w->color = x_parent->color;
                x_parent->color = KCBS_RB_BLACK;
                if (w->right) {
                    w->right->color = KCBS_RB_BLACK;
                }
                rb_rotate_left(ctx, x_parent);
                x = ctx->held_root;
                break;
            }
        } else {
            kcbs_group *w = x_parent->left;
            if (w->color == KCBS_RB_RED) {
                w->color = KCBS_RB_BLACK;
                x_parent->color = KCBS_RB_RED;
                rb_rotate_right(ctx, x_parent);
                w = x_parent->left;
            }
            if ((!w->right || w->right->color == KCBS_RB_BLACK) &&
                (!w->left || w->left->color == KCBS_RB_BLACK)) {
                w->color = KCBS_RB_RED;
                x = x_parent;
                x_parent = x->parent;
            } else {
                if (!w->left || w->left->color == KCBS_RB_BLACK) {
                    if (w->right) {
                        w->right->color = KCBS_RB_BLACK;
                    }
                    w->color = KCBS_RB_RED;
                    rb_rotate_left(ctx, w);
                    w = x_parent->left;
                }
                w->color = x_parent->color;
                x_parent->color = KCBS_RB_BLACK;
                if (w->left) {
                    w->left->color = KCBS_RB_BLACK;
                }
                rb_rotate_right(ctx, x_parent);
                x = ctx->held_root;
                break;
            }
        }
    }
    if (x) {
        x->color = KCBS_RB_BLACK;
    }
}

void kcbs_rb_remove(kcbs_ctx *ctx, kcbs_group *z)
{
    kcbs_group *y = z;
    kcbs_group *x = NULL;
    kcbs_group *x_parent = NULL;
    uint8_t y_orig_color = y->color;

    if (!z->left) {
        x = z->right;
        x_parent = z->parent;
        rb_transplant(ctx, z, z->right);
    } else if (!z->right) {
        x = z->left;
        x_parent = z->parent;
        rb_transplant(ctx, z, z->left);
    } else {
        y = kcbs_rb_min(z->right);
        y_orig_color = y->color;
        x = y->right;
        if (y->parent == z) {
            x_parent = y;
        } else {
            x_parent = y->parent;
            rb_transplant(ctx, y, y->right);
            y->right = z->right;
            y->right->parent = y;
        }
        rb_transplant(ctx, z, y);
        y->left = z->left;
        y->left->parent = y;
        y->color = z->color;
    }

    z->left = NULL;
    z->right = NULL;
    z->parent = NULL;
    ctx->held_count--;
    ctx->stats.groups_held = (uint64_t)ctx->held_count;

    if (y_orig_color == KCBS_RB_BLACK) {
        rb_delete_fixup(ctx, x, x_parent);
    }
}

/* ---- Group allocation / pool ---- */

static void group_reset(kcbs_group *g, uint32_t counter, uint32_t contrib_words)
{
    size_t p;

    g->counter = counter;
    g->baseline = 0u;
    g->color = KCBS_RB_RED;
    g->next_step = 0u;
    g->pad = 0u;
    g->left = NULL;
    g->right = NULL;
    g->parent = NULL;
    g->free_next = NULL;
    for (p = 0u; p < 3u; ++p) {
        g->p[p].ok_mask = 0u;
        g->p[p].quarantined = 0u;
        g->p[p].rules = 0u;
        g->p[p].outcome = KCBS_OUTCOME_NONE;
        g->p[p].departed_sources = 0u;
        memset(g->p[p].contrib_bits, 0,
               (size_t)contrib_words * sizeof(uint64_t));
        memset(g->p[p].bodies, 0, sizeof(g->p[p].bodies));
    }
}

kcbs_group *kcbs_group_acquire(kcbs_ctx *ctx, uint32_t counter)
{
    kcbs_group *g;

    if (ctx->cfg.max_held_groups > 0u) {
        g = ctx->free_head;
        ctx->free_head = g->free_next;
    } else {
        g = ctx->spare_head;
        ctx->spare_head = g->free_next;
        ctx->spare_count--;
    }
    group_reset(g, counter, ctx->contrib_words);
    return g;
}

void kcbs_group_release(kcbs_ctx *ctx, kcbs_group *g)
{
    if (!g) {
        return;
    }
    if (ctx->cfg.max_held_groups > 0u) {
        g->free_next = ctx->free_head;
        ctx->free_head = g;
    } else {
        free(g);
    }
}

/* ---- Tombstones ---- */

static void tomb_ht_insert(kcbs_ctx *ctx, uint32_t counter, int32_t ring_idx)
{
    size_t mask = ctx->tomb_ht_cap - 1u;
    size_t pos = (size_t)hash32(counter) & mask;

    while (ctx->tomb_ht[pos] >= 0) {
        pos = (pos + 1u) & mask;
    }
    ctx->tomb_ht[pos] = ring_idx;
}

static void tomb_ht_delete(kcbs_ctx *ctx, uint32_t counter)
{
    size_t mask = ctx->tomb_ht_cap - 1u;
    size_t pos = (size_t)hash32(counter) & mask;
    size_t hole;

    while (ctx->tomb_ht[pos] >= 0) {
        int32_t idx = ctx->tomb_ht[pos];
        if (ctx->tomb_ring[idx].counter == counter) {
            goto found;
        }
        pos = (pos + 1u) & mask;
    }
    return;

found:
    hole = pos;
    pos = (pos + 1u) & mask;
    while (ctx->tomb_ht[pos] >= 0) {
        int32_t nidx = ctx->tomb_ht[pos];
        size_t natural = (size_t)hash32(ctx->tomb_ring[nidx].counter) & mask;
        if (((pos - natural) & mask) >= ((pos - hole) & mask)) {
            ctx->tomb_ht[hole] = nidx;
            hole = pos;
        }
        pos = (pos + 1u) & mask;
    }
    ctx->tomb_ht[hole] = -1;
}

const kcbs_tombstone *kcbs_tomb_find(const kcbs_ctx *ctx, uint32_t counter)
{
    size_t mask;
    size_t pos;

    if (ctx->tomb_count == 0u || ctx->tomb_ht_cap == 0u) {
        return NULL;
    }
    mask = ctx->tomb_ht_cap - 1u;
    pos = (size_t)hash32(counter) & mask;
    while (ctx->tomb_ht[pos] >= 0) {
        int32_t idx = ctx->tomb_ht[pos];
        if (ctx->tomb_ring[idx].counter == counter) {
            return &ctx->tomb_ring[idx];
        }
        pos = (pos + 1u) & mask;
    }
    return NULL;
}

void kcbs_tomb_record(kcbs_ctx *ctx, const kcbs_group *g)
{
    size_t tail_idx;
    kcbs_tombstone *ts;
    size_t p;

    if (ctx->cfg.finality != KCBS_FINAL_HORIZON ||
        ctx->cfg.tombstone_groups == 0u ||
        ctx->tomb_cap == 0u) {
        return;
    }
    if (ctx->tomb_count == ctx->cfg.tombstone_groups) {
        tomb_ht_delete(ctx, ctx->tomb_ring[ctx->tomb_head].counter);
        ctx->tomb_head = (ctx->tomb_head + 1u) % ctx->tomb_cap;
        ctx->tomb_count--;
    }

    tail_idx = (ctx->tomb_head + ctx->tomb_count) % ctx->tomb_cap;
    ts = &ctx->tomb_ring[tail_idx];
    memset(ts, 0, sizeof(*ts));
    ts->counter = g->counter;
    ts->seq = ++ctx->tomb_seq_counter;
    for (p = 0u; p < 3u; ++p) {
        size_t k;
        if (g->p[p].quarantined) {
            ts->quarantined_mask = (uint8_t)(ts->quarantined_mask | (1u << p));
        }
        ts->present_mask[p] = g->p[p].ok_mask;
        for (k = 0u; k < 4u; ++k) {
            if ((g->p[p].ok_mask & (1u << k)) != 0u) {
                ts->digests[p][k] = kcbs_fnv1a_64(g->p[p].bodies[k], KCBS_BODY_BYTES);
            }
        }
    }
    ctx->tomb_count++;
    tomb_ht_insert(ctx, g->counter, (int32_t)tail_idx);
}

void kcbs_tomb_epoch_filter(kcbs_ctx *ctx, uint32_t c_new, uint32_t h_old)
{
    size_t i;
    size_t kept = 0u;
    uint32_t w = ctx->cfg.horizon_groups;

    if (ctx->tomb_count == 0u) {
        return;
    }
    for (i = 0u; i < ctx->tomb_count; ++i) {
        size_t idx = (ctx->tomb_head + i) % ctx->tomb_cap;
        kcbs_tombstone *ts = &ctx->tomb_ring[idx];
        uint32_t x = ts->counter;
        uint32_t back = (uint32_t)(c_new - x);
        uint32_t ahead = (uint32_t)(x - h_old);

        tomb_ht_delete(ctx, x);
        if (back >= 1u && back < w &&
            ahead >= 1u && ahead <= UINT32_C(0x7FFFFFFF)) {
            ctx->epoch_keep_buf[kept++] = *ts;
        }
    }
    if (kept > 0u) {
        memcpy(ctx->tomb_ring, ctx->epoch_keep_buf, kept * sizeof(kcbs_tombstone));
    }
    ctx->tomb_head = 0u;
    ctx->tomb_count = kept;
    for (i = 0u; i < kept; ++i) {
        tomb_ht_insert(ctx, ctx->tomb_ring[i].counter, (int32_t)i);
    }
}

/* ---- Closed counters / old band ---- */

int kcbs_in_old_band(const kcbs_ctx *ctx, uint32_t x)
{
    uint32_t l;
    uint32_t p;
    uint32_t back;

    if (!ctx->band_active) {
        return 0;
    }
    back = (uint32_t)(ctx->horizon - x);
    if (back >= 1u && back < ctx->cfg.horizon_groups) {
        return 0;
    }
    l = ctx->cfg.epoch_backward / 2u;
    p = (uint32_t)(ctx->horizon - ctx->band_c);
    if (p >= 2u * l) {
        return 0;
    }
    return ((uint32_t)(x - (ctx->band_base + p)) < (2u * l - p)) ? 1 : 0;
}

int kcbs_counter_is_closed(const kcbs_ctx *ctx, uint32_t c)
{
    if (ctx->cfg.finality != KCBS_FINAL_HORIZON) {
        return 0;
    }
    if (ctx->horizon_set) {
        uint32_t back = (uint32_t)(ctx->horizon - c);
        if (back >= ctx->cfg.horizon_groups && back <= UINT32_C(0x80000000)) {
            return 1;
        }
    }
    if (ctx->has_F) {
        uint32_t b = ctx->horizon_set ? (ctx->horizon - UINT32_C(0x80000000)) : 0u;
        if ((uint32_t)(c - b) <= (uint32_t)(ctx->F - b)) {
            return 1;
        }
    }
    if (kcbs_tomb_find(ctx, c) != NULL) {
        return 1;
    }
    if (kcbs_in_old_band(ctx, c)) {
        return 1;
    }
    return 0;
}

/* ---- Sorting and finalizing groups ---- */

static void sift_down(kcbs_group **arr, size_t start, size_t end, uint32_t base)
{
    size_t root = start;

    while (root * 2u + 1u <= end) {
        size_t child = root * 2u + 1u;
        size_t swap_idx = root;

        if ((uint32_t)(arr[swap_idx]->counter - base) < (uint32_t)(arr[child]->counter - base)) {
            swap_idx = child;
        }
        if (child + 1u <= end &&
            (uint32_t)(arr[swap_idx]->counter - base) < (uint32_t)(arr[child + 1u]->counter - base)) {
            swap_idx = child + 1u;
        }
        if (swap_idx == root) {
            return;
        }
        {
            kcbs_group *tmp = arr[root];
            arr[root] = arr[swap_idx];
            arr[swap_idx] = tmp;
        }
        root = swap_idx;
    }
}

void kcbs_sort_groups_by_base(kcbs_group **arr, size_t n, uint32_t base)
{
    size_t i;

    if (n <= 1u) {
        return;
    }
    i = n / 2u;
    while (i > 0u) {
        i--;
        sift_down(arr, i, n - 1u, base);
    }
    i = n - 1u;
    while (i > 0u) {
        kcbs_group *tmp = arr[0];
        arr[0] = arr[i];
        arr[i] = tmp;
        i--;
        sift_down(arr, 0u, i, base);
    }
}

int kcbs_queue_push(kcbs_ctx *ctx, const kcbs_qitem *item)
{
    size_t idx = (ctx->ev_head + ctx->ev_count) % ctx->ev_cap;
    ctx->ev_queue[idx] = *item;
    ctx->ev_count++;
    return 0;
}

void kcbs_finalize_group_now(kcbs_ctx *ctx, kcbs_group *g, int to_tmp)
{
    kcbs_rb_remove(ctx, g);
    kcbs_tomb_record(ctx, g);
    ctx->stats.groups_final++;
    g->next_step = 0u;
    if (to_tmp) {
        ctx->tmp_groups[ctx->tmp_groups_len++] = g;
    } else {
        kcbs_qitem item;
        memset(&item, 0, sizeof(item));
        item.kind = KCBS_Q_GROUP;
        item.counter = g->counter;
        item.group = g;
        kcbs_queue_push(ctx, &item);
    }
}

static void clear_bit_on_coord(kcbs_coord *c, uint32_t word_idx, uint64_t bit_mask)
{
    if ((c->contrib_bits[word_idx] & bit_mask) != 0u) {
        c->contrib_bits[word_idx] &= ~bit_mask;
        c->departed_sources++;
    }
}

void kcbs_clear_slot_contrib(kcbs_ctx *ctx, uint32_t slot_idx)
{
    uint32_t word_idx = slot_idx / 64u;
    uint64_t bit_mask = UINT64_C(1) << (slot_idx % 64u);
    kcbs_group *g;
    size_t i;

    for (g = kcbs_rb_min(ctx->held_root); g != NULL; g = kcbs_rb_next(g)) {
        size_t p;
        for (p = 0u; p < 3u; ++p) {
            clear_bit_on_coord(&g->p[p], word_idx, bit_mask);
        }
    }

    for (i = 0u; i < ctx->ev_count; ++i) {
        size_t qidx = (ctx->ev_head + i) % ctx->ev_cap;
        kcbs_qitem *it = &ctx->ev_queue[qidx];
        if (it->kind == KCBS_Q_GROUP && it->group) {
            uint8_t p;
            for (p = it->group->next_step; p < 3u; ++p) {
                clear_bit_on_coord(&it->group->p[p], word_idx, bit_mask);
            }
        }
    }
}

/* ---- Dynamic capacity reservation (max_held_groups == 0) ---- */

static int reserve_tmp_groups(kcbs_ctx *ctx, size_t need)
{
    kcbs_group **nb;

    if (ctx->tmp_groups_cap >= need) {
        return 0;
    }
    if (need > SIZE_MAX / sizeof(kcbs_group *)) {
        return -1;
    }
    nb = (kcbs_group **)realloc(ctx->tmp_groups, need * sizeof(kcbs_group *));
    if (!nb) {
        return -1;
    }
    ctx->tmp_groups = nb;
    ctx->tmp_groups_cap = need;
    return 0;
}

static int reserve_ev_queue(kcbs_ctx *ctx, size_t add_need)
{
    size_t need;
    size_t new_cap;
    kcbs_qitem *nq;
    size_t i;

    if (add_need > SIZE_MAX - ctx->ev_count) {
        return -1;
    }
    need = ctx->ev_count + add_need;
    if (ctx->ev_cap >= need) {
        return 0;
    }
    new_cap = (ctx->ev_cap == 0u) ? 64u : ctx->ev_cap;
    while (new_cap < need) {
        if (new_cap > SIZE_MAX / 2u) {
            new_cap = need;
            break;
        }
        new_cap *= 2u;
    }
    if (new_cap > SIZE_MAX / sizeof(kcbs_qitem)) {
        return -1;
    }
    nq = (kcbs_qitem *)malloc(new_cap * sizeof(kcbs_qitem));
    if (!nq) {
        return -1;
    }
    for (i = 0u; i < ctx->ev_count; ++i) {
        size_t old_idx = (ctx->ev_head + i) % ctx->ev_cap;
        nq[i] = ctx->ev_queue[old_idx];
    }
    free(ctx->ev_queue);
    ctx->ev_queue = nq;
    ctx->ev_head = 0u;
    ctx->ev_cap = new_cap;
    return 0;
}

static int reserve_tombstones(kcbs_ctx *ctx, size_t add_need)
{
    size_t t_max = (size_t)ctx->cfg.tombstone_groups;
    size_t target;
    size_t new_cap;
    size_t new_ht_cap;
    kcbs_tombstone *nr;
    int32_t *nht;
    size_t i;

    if (ctx->cfg.finality != KCBS_FINAL_HORIZON || t_max == 0u) {
        return 0;
    }

    if (ctx->cfg.horizon_groups > 1u && !ctx->epoch_keep_buf) {
        size_t kcap = (size_t)(ctx->cfg.horizon_groups - 1u);
        if (kcap > t_max) {
            kcap = t_max;
        }
        ctx->epoch_keep_buf = (kcbs_tombstone *)malloc(kcap * sizeof(kcbs_tombstone));
        if (!ctx->epoch_keep_buf) {
            return -1;
        }
        ctx->epoch_keep_cap = kcap;
    }

    if (add_need > t_max || ctx->tomb_count >= t_max) {
        target = t_max;
    } else if (ctx->tomb_count + add_need > t_max) {
        target = t_max;
    } else {
        target = ctx->tomb_count + add_need;
    }

    if (ctx->tomb_cap >= target) {
        return 0;
    }

    new_cap = (ctx->tomb_cap == 0u) ? 64u : ctx->tomb_cap;
    while (new_cap < target) {
        if (new_cap >= t_max) {
            new_cap = t_max;
            break;
        }
        new_cap *= 2u;
    }
    if (new_cap > t_max) {
        new_cap = t_max;
    }

    new_ht_cap = next_pow2(new_cap * 2u);
    if (new_ht_cap == 0u ||
        new_cap > SIZE_MAX / sizeof(kcbs_tombstone) ||
        new_ht_cap > SIZE_MAX / sizeof(int32_t)) {
        return -1;
    }

    nr = (kcbs_tombstone *)malloc(new_cap * sizeof(kcbs_tombstone));
    if (!nr) {
        return -1;
    }
    nht = (int32_t *)malloc(new_ht_cap * sizeof(int32_t));
    if (!nht) {
        free(nr);
        return -1;
    }
    for (i = 0u; i < new_ht_cap; ++i) {
        nht[i] = -1;
    }
    for (i = 0u; i < ctx->tomb_count; ++i) {
        size_t old_idx = (ctx->tomb_head + i) % ctx->tomb_cap;
        nr[i] = ctx->tomb_ring[old_idx];
    }

    free(ctx->tomb_ring);
    free(ctx->tomb_ht);
    ctx->tomb_ring = nr;
    ctx->tomb_head = 0u;
    ctx->tomb_cap = new_cap;
    ctx->tomb_ht = nht;
    ctx->tomb_ht_cap = new_ht_cap;

    for (i = 0u; i < ctx->tomb_count; ++i) {
        tomb_ht_insert(ctx, ctx->tomb_ring[i].counter, (int32_t)i);
    }
    return 0;
}

static int reserve_spares(kcbs_ctx *ctx, size_t need_spares)
{
    size_t hdr_bytes = ((sizeof(kcbs_group) + sizeof(uint64_t) - 1u) /
                        sizeof(uint64_t)) * sizeof(uint64_t);
    size_t bits_bytes = (size_t)3u * (size_t)ctx->contrib_words * sizeof(uint64_t);

    while (ctx->spare_count < need_spares) {
        kcbs_group *g;
        uint64_t *bits;
        size_t p;

        if (bits_bytes > SIZE_MAX - hdr_bytes) {
            return -1;
        }
        g = (kcbs_group *)calloc(1u, hdr_bytes + bits_bytes);
        if (!g) {
            return -1;
        }
        bits = (uint64_t *)((void *)((uint8_t *)g + hdr_bytes));
        for (p = 0u; p < 3u; ++p) {
            g->p[p].contrib_bits = bits + p * (size_t)ctx->contrib_words;
        }
        g->free_next = ctx->spare_head;
        ctx->spare_head = g;
        ctx->spare_count++;
    }
    return 0;
}

int kcbs_reserve_for_push(kcbs_ctx *ctx)
{
    if (ctx->cfg.max_held_groups > 0u) {
        return 0;
    }
    if (reserve_spares(ctx, 2u) != 0) {
        return -1;
    }
    if (reserve_tmp_groups(ctx, ctx->held_count + 2u) != 0) {
        return -1;
    }
    if (reserve_ev_queue(ctx, ctx->held_count + 15u) != 0) {
        return -1;
    }
    if (reserve_tombstones(ctx, ctx->held_count + 2u) != 0) {
        return -1;
    }
    return 0;
}

int kcbs_reserve_for_finalize(kcbs_ctx *ctx)
{
    if (ctx->cfg.max_held_groups > 0u) {
        return 0;
    }
    if (reserve_tmp_groups(ctx, ctx->held_count) != 0) {
        return -1;
    }
    if (reserve_ev_queue(ctx, ctx->held_count) != 0) {
        return -1;
    }
    if (reserve_tombstones(ctx, ctx->held_count) != 0) {
        return -1;
    }
    return 0;
}
