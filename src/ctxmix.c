/* ctxmix.c: a small context-mixing sequence predictor in the style of the PAQ compressors (Mahoney), for
 * streams of symbols of nbits bits each. Study 18.
 *
 * A symbol is predicted bit by bit. Every "model" is a hash table of counts keyed by a context:
 *   kind 0  the last o symbols (order o)
 *   kind 1  text contexts: 0 current word, 1 previous word + current word, 2 symbol before last, 3 the two
 *           symbols before last, 4 symbol above (same column, previous line), 5 symbol above + last symbol,
 *           6 indentation of the previous line + position in the indentation, 7 the line so far
 *   kind 2  a context id supplied by the caller for each position
 * A model is global (counts learned from the training text, then frozen) or local (counts kept only within the
 * current stream, the way a recurrent network keeps a state; emptied at every stream boundary). Two match models follow the longest earlier
 * occurrence of the last few symbols (in the training text or earlier in the same stream) and predict what
 * came next there. Each model's count state (probability, number of visits) is mapped to a calibrated
 * probability by a small table, and the calibrated predictions are combined by ONE logistic regression whose
 * weight vector is selected by (longest order seen, match length, bit position), trained online (one pass,
 * constant step or Adagrad). Options: a second weight vector selected by the bits of the symbol decided so far
 * is added to the first (node_mix; still one linear layer), and the caller may supply numeric inputs for every
 * position (n_feat), which enter the same logistic regression next to the calibrated predictions. There is no hidden layer and
 * no backpropagation; the compression literature nevertheless calls this mixer a (single-layer) neural network.
 *
 * cm_run takes a mode: bit 0 = add the symbols to the global tables, bit 1 = train the calibration maps and the
 * mixer. Training with "delayed" tables (ctxmix.py) runs every training stream first with mode 2 and then again
 * with mode 1, so that the mixer is trained in the situation it is used in: the global tables know other streams
 * only, and what repeats inside the stream has to come from the local models.
 *
 * Build: gcc -O3 -march=native -shared -fPIC -o libctxmix.so ctxmix.c -lm
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXM 40
#define MAXF 8
#define NPB 33
#define NNB 14
#define NLB 24

typedef struct { uint16_t p, n; } Slot;
typedef struct { uint32_t chk; Slot s[15]; } Bucket;            /* 64 bytes: one group of up to 4 bits */

typedef struct {
    int kind, arg, local, hbits, limit;                         /* limit: counts stop growing there (small = follows recent events) */
    Bucket *tab;
    uint32_t *gen;                                              /* local tables: stream that owns each bucket */
    uint64_t ctx;
    Bucket *b;
    Slot *slot;
    int nb, j;
    float wj;
    float cal[NNB][NPB], caln[NNB][NPB];
} Model;

typedef struct {
    int nbits, V, n_models, n_in, limit_g, limit_l, use_apm, learn, learn_mix, nocreate, opt;
    double lr;
    uint64_t mask;
    Model m[MAXM];
    int32_t *hist; int64_t n_hist, cap_hist;
    int32_t recent[20];
    uint64_t stream_id; int64_t stream_start, train_end;
    uint64_t word, pword, line; int64_t line_start, pline_start; int indent, pindent, in_indent, first_ch;
    int mm_min[2]; int64_t *mm_g[2]; int mm_gbits; int64_t *mm_l[2]; uint64_t *mm_ls[2]; int mm_lbits;
    int64_t mm_ptr[2]; int mm_len[2], mm_pred[2], mm_ok[2], mm_eb[2], mm_lb[2];
    float mm_cal[2][NLB], mm_caln[2][NLB];
    int n_sets, max_ord; double *w, *g2;
    int node_mix, n_feat; double *wB, *g2B; const double *feat_row;   /* weights added per tree node; numeric inputs */
    float *apm; int apm_row, apm_j; float apm_w;
    int node, bitpos, gnode, order_seen, set;
    double x[MAXM + 4 + MAXF], p_mix, p;
    const int64_t *aux_row;
    uint64_t rng;
} CM;

void cm_rewind(void *h, int64_t n);

static float STR[4096];
static int NB[1024];
static uint32_t RATE[1024];
static int tables_ready = 0;

static inline uint64_t mix64(uint64_t z) {
    z ^= z >> 30; z *= 0xbf58476d1ce4e5b9ULL; z ^= z >> 27; z *= 0x94d049bb133111ebULL; z ^= z >> 31; return z;
}
static inline float str_p(float p) { int i = (int)(p * 4096.0f); if (i < 1) i = 1; if (i > 4095) i = 4095; return STR[i]; }
static inline float squashf(float x) { return 1.0f / (1.0f + expf(-x)); }

static void init_tables(void) {
    if (tables_ready) return;
    for (int i = 1; i < 4096; i++) STR[i] = (float)log((i / 4096.0) / (1.0 - i / 4096.0));
    STR[0] = STR[1];
    for (int n = 0; n < 1024; n++) {
        NB[n] = n <= 4 ? (n > 0 ? n - 1 : 0) : n <= 6 ? 4 : n <= 9 ? 5 : n <= 14 ? 6 : n <= 22 ? 7 : n <= 34 ? 8 : n <= 60 ? 9
              : n <= 120 ? 10 : n <= 250 ? 11 : n <= 600 ? 12 : 13;
        RATE[n] = (uint32_t)(65536.0 / (n + 1.5));
    }
    tables_ready = 1;
}

static Bucket *find_bucket(Model *m, uint64_t key, int create, uint32_t sid) {
    uint64_t idx = key >> (64 - m->hbits);
    uint32_t chk = (uint32_t)key | 1u;
    Bucket *a = &m->tab[idx], *b = &m->tab[idx ^ 1], *v;
    if (m->gen) {                                               /* local: buckets of earlier streams count as empty */
        int la = m->gen[idx] == sid, lb = m->gen[idx ^ 1] == sid;
        if (la && a->chk == chk) return a;
        if (lb && b->chk == chk) return b;
        if (!create) return NULL;
        uint64_t vi = !la ? idx : !lb ? (idx ^ 1) : (a->s[0].n <= b->s[0].n ? idx : (idx ^ 1));
        m->gen[vi] = sid; v = &m->tab[vi];
    } else {
        if (a->chk == chk) return a;
        if (b->chk == chk) return b;
        if (!create) return NULL;
        v = a->chk == 0 ? a : b->chk == 0 ? b : (a->s[0].n <= b->s[0].n ? a : b);   /* evict the less visited one */
    }
    v->chk = chk;
    for (int i = 0; i < 15; i++) { v->s[i].p = 32768; v->s[i].n = 0; }
    return v;
}

void cm_free(void *h);      /* declared before its use in cm_new: compilers from GCC 14 on refuse an undeclared call */

void *cm_new(int nbits, int n_models, const int *kind, const int *arg, const int *local, const int *hbits, const int *limit,
             int limit_g, int limit_l, double lr, int mm1, int mm2, int mm_gbits, int use_apm, int n_feat, int node_mix) {
    init_tables();
    if (n_models > MAXM || nbits < 1 || nbits > 16 || n_feat > MAXF) return NULL;
    CM *c = (CM *)calloc(1, sizeof(CM));
    c->nbits = nbits; c->V = 1 << nbits; c->n_models = n_models; c->n_in = n_models + 3 + n_feat;
    c->n_feat = n_feat; c->node_mix = node_mix;
    c->limit_g = limit_g > 1023 ? 1023 : limit_g; c->limit_l = limit_l > 1023 ? 1023 : limit_l;
    c->lr = lr; c->use_apm = use_apm; c->mask = ~0ULL;
    for (int i = 0; i < n_models; i++) {
        Model *m = &c->m[i];
        m->kind = kind[i]; m->arg = arg[i]; m->local = local[i]; m->hbits = hbits[i];
        m->limit = limit && limit[i] > 0 ? limit[i] : (m->local ? c->limit_l : c->limit_g);
        if (m->limit > 1023) m->limit = 1023;
        size_t nb = (size_t)1 << m->hbits;
        m->tab = (Bucket *)aligned_alloc(64, nb * sizeof(Bucket));
        if (!m->tab) goto fail;
        memset(m->tab, 0, nb * sizeof(Bucket));
        m->gen = m->local ? (uint32_t *)calloc(nb, sizeof(uint32_t)) : NULL;
        if (m->local && !m->gen) goto fail;
        for (int a = 0; a < NNB; a++) for (int j = 0; j < NPB; j++) { m->cal[a][j] = squashf(-8.0f + 0.5f * j); m->caln[a][j] = 8.0f; }
        if (m->kind == 0 && !m->local && m->arg > c->max_ord) c->max_ord = m->arg;
    }
    c->cap_hist = 1 << 20; c->hist = (int32_t *)malloc(c->cap_hist * sizeof(int32_t));
    if (!c->hist) goto fail;
    c->mm_min[0] = mm1; c->mm_min[1] = mm2; c->mm_gbits = mm_gbits; c->mm_lbits = 16;
    for (int k = 0; k < 2; k++) {
        c->mm_g[k] = (int64_t *)calloc((size_t)1 << c->mm_gbits, sizeof(int64_t));
        c->mm_l[k] = (int64_t *)calloc((size_t)1 << c->mm_lbits, sizeof(int64_t));
        c->mm_ls[k] = (uint64_t *)calloc((size_t)1 << c->mm_lbits, sizeof(uint64_t));
        if (!c->mm_g[k] || !c->mm_l[k] || !c->mm_ls[k]) goto fail;
        for (int j = 0; j < NLB; j++) { c->mm_cal[k][j] = 0.6f + 0.35f * j / NLB; c->mm_caln[k][j] = 4.0f; }
    }
    c->n_sets = (c->max_ord + 2) * 5 * nbits;
    c->w = (double *)malloc((size_t)c->n_sets * c->n_in * sizeof(double));
    c->g2 = (double *)calloc((size_t)c->n_sets * c->n_in, sizeof(double));
    if (!c->w || !c->g2) goto fail;
    for (long i = 0; i < (long)c->n_sets * c->n_in; i++) c->w[i] = ((i % c->n_in) >= n_models + 2) ? 0.0 : 0.3;
    c->wB = (double *)calloc((size_t)c->V * c->n_in, sizeof(double));
    c->g2B = (double *)calloc((size_t)c->V * c->n_in, sizeof(double));
    c->apm = (float *)malloc((size_t)65536 * NPB * sizeof(float));
    if (!c->wB || !c->g2B || !c->apm) goto fail;
    for (long r = 0; r < 65536; r++) for (int j = 0; j < NPB; j++) c->apm[r * NPB + j] = squashf(-8.0f + 0.5f * j);
    for (int i = 0; i < 20; i++) c->recent[i] = -1;
    c->pline_start = -1; c->in_indent = 1; c->stream_id = 1; c->rng = 88172645463325252ULL;
    return c;
fail:
    cm_free(c);
    return NULL;
}

void cm_free(void *h) {
    CM *c = (CM *)h;
    for (int i = 0; i < c->n_models; i++) { free(c->m[i].tab); free(c->m[i].gen); }
    for (int k = 0; k < 2; k++) { free(c->mm_g[k]); free(c->mm_l[k]); free(c->mm_ls[k]); }
    free(c->hist); free(c->w); free(c->g2); free(c->wB); free(c->g2B); free(c->apm); free(c);
}

void cm_set_mask(void *h, uint64_t mask) { ((CM *)h)->mask = mask; }
void cm_set_lr(void *h, double lr) { ((CM *)h)->lr = lr; }
void cm_set_opt(void *h, int opt) { ((CM *)h)->opt = opt; }   /* 0: constant step, 1: Adagrad */

static void push_hist(CM *c, int32_t s) {
    if (c->n_hist >= c->cap_hist) {
        int32_t *nh = (int32_t *)realloc(c->hist, 2 * c->cap_hist * sizeof(int32_t));
        if (!nh) { fprintf(stderr, "ctxmix.c: out of memory\n"); abort(); }
        c->hist = nh; c->cap_hist *= 2;
    }
    c->hist[c->n_hist++] = s;
}

static void bos(CM *c) {
    push_hist(c, -1);
    for (int i = 0; i < 20; i++) c->recent[i] = -1;
    c->word = c->pword = c->line = 0; c->line_start = c->n_hist; c->pline_start = -1;
    c->indent = c->pindent = 0; c->in_indent = 1; c->first_ch = 0;
    c->stream_id++; c->stream_start = c->n_hist; c->mm_len[0] = c->mm_len[1] = 0;
}

static void begin_group(CM *c) {
    c->gnode = 1;
    int seen = 0;
    uint64_t salt = (uint64_t)c->node * 0xD6E8FEB86659FD93ULL;
    for (int i = 0; i < c->n_models; i++) {
        Model *m = &c->m[i];
        if (!((c->mask >> i) & 1)) { m->b = NULL; continue; }
        m->b = find_bucket(m, mix64(m->ctx ^ salt), !c->nocreate && (m->local || c->learn), (uint32_t)c->stream_id);
        if (m->b && m->kind == 0 && !m->local && m->b->s[0].n > 0 && m->arg + 1 > seen) seen = m->arg + 1;
    }
    c->order_seen = seen;
}

static inline int is_word(int s) { return (s >= 'a' && s <= 'z') || (s >= 'A' && s <= 'Z') || (s >= '0' && s <= '9') || s == '_' || s >= 128; }

static void begin_symbol(CM *c, const int64_t *aux_row) {
    uint64_t H[20];
    H[0] = 0x1234567ULL;
    for (int o = 1; o < 20; o++) H[o] = mix64(H[o - 1] * 0x9E3779B97F4A7C15ULL + (uint64_t)(c->recent[o - 1] + 2));
    int64_t col = c->n_hist - c->line_start;
    int above = 300;
    if (c->pline_start >= 0 && col < c->line_start - 1 - c->pline_start) above = c->hist[c->pline_start + col];
    for (int i = 0; i < c->n_models; i++) {
        Model *m = &c->m[i];
        uint64_t h;
        if (m->kind == 0) h = H[m->arg];
        else if (m->kind == 1) {
            switch (m->arg) {
                case 0: h = c->word; break;
                case 1: h = c->word * 0x9E3779B97F4A7C15ULL + c->pword; break;
                case 2: h = (uint64_t)(c->recent[1] + 2); break;
                case 3: h = (uint64_t)(c->recent[1] + 2) * 70001ULL + (uint64_t)(c->recent[2] + 2); break;
                case 4: h = (uint64_t)above; break;
                case 5: h = (uint64_t)above * 70001ULL + (uint64_t)(c->recent[0] + 2); break;
                case 6: h = (uint64_t)c->pindent * 4096ULL + (uint64_t)(c->in_indent ? (col > 1000 ? 1000 : col) : 1001 + c->first_ch); break;
                default: h = c->line; break;
            }
        } else h = aux_row ? (uint64_t)aux_row[m->arg] : 0;
        m->ctx = mix64(h + (uint64_t)(i + 1) * 0xA24BAED4963EE407ULL);
    }
    c->node = 1; c->bitpos = 0;
    for (int k = 0; k < 2; k++) {
        c->mm_ok[k] = 0;
        if (c->mm_len[k] > 0) {
            int32_t pr = c->hist[c->mm_ptr[k]];
            if (pr < 0) c->mm_len[k] = 0; else { c->mm_pred[k] = pr; c->mm_ok[k] = 1; }
        }
    }
    begin_group(c);
}

static double predict_bit(CM *c) {
    for (int i = 0; i < c->n_models; i++) {
        Model *m = &c->m[i];
        double x = 0;
        m->slot = NULL; m->nb = -1;
        if (m->b) {
            Slot *s = &m->b->s[c->gnode - 1];
            m->slot = s;
            if (s->n) {
                float pos = (STR[s->p >> 4] + 8.0f) * 2.0f;
                if (pos < 0) pos = 0;
                if (pos > 31.999f) pos = 31.999f;
                int j = (int)pos; float wj = pos - j;
                m->nb = NB[s->n]; m->j = j; m->wj = wj;
                x = str_p((1 - wj) * m->cal[m->nb][j] + wj * m->cal[m->nb][j + 1]);
            }
        }
        c->x[i] = x;
    }
    int best = 0, nm = c->n_models;
    for (int k = 0; k < 2; k++) {
        double x = 0;
        if (c->mm_ok[k] && ((c->mask >> (nm + k)) & 1)) {       /* a masked match model must not steer the mixer either */
            int L = c->mm_len[k];
            int lb = L < 16 ? L : L < 24 ? 16 : L < 32 ? 17 : L < 48 ? 18 : L < 64 ? 19 : L < 128 ? 20 : L < 256 ? 21 : 22;
            int eb = (c->mm_pred[k] >> (c->nbits - 1 - c->bitpos)) & 1;
            c->mm_eb[k] = eb; c->mm_lb[k] = lb;
            x = str_p(c->mm_cal[k][lb]);
            if (!eb) x = -x;
            if (L > best) best = L;
        }
        c->x[nm + k] = x;
    }
    c->x[nm + 2] = 1.0;
    for (int f = 0; f < c->n_feat; f++) c->x[nm + 3 + f] = c->feat_row ? c->feat_row[f] : 0.0;
    int mb = best == 0 ? 0 : best < 8 ? 1 : best < 16 ? 2 : best < 32 ? 3 : 4;
    c->set = ((c->order_seen * 5 + mb) * c->nbits + c->bitpos);
    const double *w = c->w + (size_t)c->set * c->n_in;
    double dot = 0;
    for (int i = 0; i < c->n_in; i++) dot += w[i] * c->x[i];
    if (c->node_mix) {                                          /* a second weight vector, chosen by the bits of the symbol so far, is added */
        const double *wb = c->wB + (size_t)c->node * c->n_in;
        for (int i = 0; i < c->n_in; i++) dot += wb[i] * c->x[i];
    }
    if (dot > 20) dot = 20;
    if (dot < -20) dot = -20;
    double p = 1.0 / (1.0 + exp(-dot));
    c->p_mix = p;
    if (c->use_apm) {
        c->apm_row = (int)(mix64(((uint64_t)(c->recent[0] + 2) << 20) ^ (uint64_t)c->node) >> 48);
        float pos = ((float)dot + 8.0f) * 2.0f;
        if (pos < 0) pos = 0;
        if (pos > 31.999f) pos = 31.999f;
        c->apm_j = (int)pos; c->apm_w = pos - c->apm_j;
        const float *a = c->apm + (size_t)c->apm_row * NPB + c->apm_j;
        p = 0.5 * p + 0.5 * ((1 - c->apm_w) * a[0] + c->apm_w * a[1]);
    }
    if (p < 1.0 / 65536) p = 1.0 / 65536;
    if (p > 1 - 1.0 / 65536) p = 1 - 1.0 / 65536;
    c->p = p;
    return p;
}

static void update_bit(CM *c, int bit) {
    int learn = c->learn, lmix = c->learn_mix;
    if (lmix) {
        double err = bit - c->p_mix;
        double *w = c->w + (size_t)c->set * c->n_in;
        if (c->opt == 1) {                                      /* Adagrad: per-weight steps that shrink as evidence accumulates */
            double *G = c->g2 + (size_t)c->set * c->n_in;
            for (int i = 0; i < c->n_in; i++) {
                double g = err * c->x[i];
                if (g != 0) { G[i] += g * g; w[i] += c->lr * g / sqrt(1.0 + G[i]); }
            }
        } else {
            double g = c->lr * err;
            for (int i = 0; i < c->n_in; i++) w[i] += g * c->x[i];
        }
        if (c->node_mix) {
            double *wb = c->wB + (size_t)c->node * c->n_in, *Gb = c->g2B + (size_t)c->node * c->n_in;
            for (int i = 0; i < c->n_in; i++) {
                double g = err * c->x[i];
                if (g != 0) { Gb[i] += g * g; wb[i] += c->lr * g / (c->opt == 1 ? sqrt(1.0 + Gb[i]) : 1.0); }
            }
        }
        if (c->use_apm) {
            float *a = c->apm + (size_t)c->apm_row * NPB + c->apm_j;
            a[0] += (bit - a[0]) * 0.02f * (1 - c->apm_w);
            a[1] += (bit - a[1]) * 0.02f * c->apm_w;
        }
    }
    for (int i = 0; i < c->n_models; i++) {
        Model *m = &c->m[i];
        Slot *s = m->slot;
        if (!s) continue;
        if (lmix && m->nb >= 0) {
            float *cj = &m->cal[m->nb][m->j], *nj = &m->caln[m->nb][m->j];
            float w0 = 1 - m->wj, w1 = m->wj, r0 = w0 / (nj[0] + 1.5f), r1 = w1 / (nj[1] + 1.5f);
            if (r0 < 0.0005f * w0) r0 = 0.0005f * w0;
            if (r1 < 0.0005f * w1) r1 = 0.0005f * w1;
            cj[0] += (bit - cj[0]) * r0; cj[1] += (bit - cj[1]) * r1;
            nj[0] += w0; nj[1] += w1;
        }
        if (m->local || learn) {
            int n = s->n, lim = m->limit;
            int64_t target = bit ? 65535 : 0;
            s->p = (uint16_t)((int64_t)s->p + (((target - (int64_t)s->p) * (int64_t)RATE[n]) >> 16));
            if (n < lim) s->n = (uint16_t)(n + 1);
        }
    }
    for (int k = 0; k < 2; k++) {
        if (!c->mm_ok[k]) continue;
        int hit = (bit == c->mm_eb[k]);
        if (lmix) {
            float *q = &c->mm_cal[k][c->mm_lb[k]], *n = &c->mm_caln[k][c->mm_lb[k]];
            float r = 1.0f / (*n + 1.5f);
            if (r < 0.002f) r = 0.002f;
            *q += (hit - *q) * r; *n += 1;
        }
        if (!hit) c->mm_ok[k] = 0;
    }
    c->node = c->node * 2 + bit; c->gnode = c->gnode * 2 + bit; c->bitpos++;
    if (c->bitpos < c->nbits && (c->bitpos & 3) == 0) begin_group(c);
}

/* the same count updates as update_bit, without any prediction (a stream that is only added to the tables) */
static void touch_bit(CM *c, int bit) {
    for (int i = 0; i < c->n_models; i++) {
        Model *m = &c->m[i];
        if (!m->b || !(m->local || c->learn)) continue;
        Slot *s = &m->b->s[c->gnode - 1];
        int n = s->n;
        int64_t target = bit ? 65535 : 0;
        s->p = (uint16_t)((int64_t)s->p + (((target - (int64_t)s->p) * (int64_t)RATE[n]) >> 16));
        if (n < m->limit) s->n = (uint16_t)(n + 1);
    }
    c->node = c->node * 2 + bit; c->gnode = c->gnode * 2 + bit; c->bitpos++;
    if (c->bitpos < c->nbits && (c->bitpos & 3) == 0) begin_group(c);
}

static void end_symbol(CM *c, int32_t s) {
    push_hist(c, s);
    for (int i = 19; i > 0; i--) c->recent[i] = c->recent[i - 1];
    c->recent[0] = s;
    if (is_word(s)) c->word = mix64(c->word * 0x9E3779B97F4A7C15ULL + (uint64_t)(s + 1));
    else if (c->word) { c->pword = c->word; c->word = 0; }
    if (s == '\n') {
        c->pline_start = c->line_start; c->line_start = c->n_hist; c->pindent = c->indent; c->indent = 0; c->in_indent = 1; c->first_ch = 0; c->line = 0;
    } else {
        c->line = mix64(c->line * 0x9E3779B97F4A7C15ULL + (uint64_t)(s + 1));
        if (c->in_indent) { if (s == ' ' || s == '\t') c->indent++; else { c->in_indent = 0; c->first_ch = s; } }
    }
    for (int k = 0; k < 2; k++) {
        int mn = c->mm_min[k];
        if (mn <= 0) continue;
        if (c->mm_len[k] > 0) {
            if (c->hist[c->mm_ptr[k]] == s) { if (c->mm_len[k] < 65535) c->mm_len[k]++; c->mm_ptr[k]++; }
            else c->mm_len[k] = 0;
        }
        if (c->n_hist - c->stream_start < mn) continue;
        uint64_t h = 0;
        for (int j = 1; j <= mn; j++) h = mix64(h * 0x9E3779B97F4A7C15ULL + (uint64_t)(c->hist[c->n_hist - j] + 2));
        uint64_t li = h >> (64 - c->mm_lbits), gi = (h * 0xD6E8FEB86659FD93ULL) >> (64 - c->mm_gbits);
        if (c->mm_len[k] == 0) {
            int64_t cand = 0;
            if (c->mm_ls[k][li] == c->stream_id) cand = c->mm_l[k][li];
            if (cand <= 0) { cand = c->mm_g[k][gi]; if (!(cand > 0 && (cand < c->train_end || cand > c->stream_start))) cand = 0; }
            if (cand > 0 && cand < c->n_hist) {
                int len = 0;
                while (len < 400 && cand - 1 - len >= 0 && c->hist[cand - 1 - len] >= 0 && c->hist[cand - 1 - len] == c->hist[c->n_hist - 1 - len]) len++;
                if (len >= mn) { c->mm_ptr[k] = cand; c->mm_len[k] = len; }
            }
        }
        if (c->learn) c->mm_g[k][gi] = c->n_hist;
        else { c->mm_l[k][li] = c->n_hist; c->mm_ls[k][li] = c->stream_id; }
    }
    if (c->learn) c->train_end = c->n_hist;
}

/* sym[i] in [0, V) or -1 for a stream boundary; aux: n * n_aux context ids or NULL; out[i]: nats for symbol i.
 * mode: bit 0 add to the global tables, bit 1 train calibration and mixer, bit 2 no predictions wanted (only with
 * bit 1 off: the tables end up exactly as with predictions, several times faster; out is left untouched) */
void cm_run(void *h, const int32_t *sym, int64_t n, const int64_t *aux, int n_aux, const double *feat, int mode, double *out) {
    CM *c = (CM *)h;
    c->learn = mode & 1; c->learn_mix = (mode >> 1) & 1;
    int quiet = (mode & 4) && !c->learn_mix;
    for (int64_t i = 0; i < n; i++) {
        int32_t s = sym[i];
        if (s < 0) { bos(c); if (!quiet) out[i] = 0; continue; }
        c->feat_row = feat ? feat + i * c->n_feat : NULL;
        begin_symbol(c, aux ? aux + i * n_aux : NULL);
        if (quiet) {
            for (int b = c->nbits - 1; b >= 0; b--) touch_bit(c, (s >> b) & 1);
            end_symbol(c, s);
            continue;
        }
        double lp = 0;
        for (int b = c->nbits - 1; b >= 0; b--) {
            double p = predict_bit(c);
            int bit = (s >> b) & 1;
            lp += log(bit ? p : 1 - p);
            update_bit(c, bit);
        }
        end_symbol(c, s);
        out[i] = -lp;
    }
}

/* forget the last n positions of the history (a stream that was only scored and is now run again to be learned) */
void cm_rewind(void *h, int64_t n) {
    CM *c = (CM *)h;
    c->n_hist = n > c->n_hist ? 0 : c->n_hist - n;
    c->mm_len[0] = c->mm_len[1] = 0;
}

/* ------------------------------------------------------------------------------------------------------------
 * The predictor as a compressor (study 19). A 32-bit binary arithmetic coder with 16-bit probabilities codes every
 * bit with the probability the mixer gives it; the decoder runs the same model on what it has decoded so far, so
 * nothing but the coded bits and the number of symbols is needed. A stream ends after every occurrence of the
 * terminator string (both sides see it in the text itself). delayed = 0: tables, calibration and mixer learn
 * from every symbol as soon as it is coded. delayed = 1: a stream is coded with the global tables as they were
 * when it began and added to them when it ends (the training scheme of study 18, here running for ever). */
typedef struct { uint32_t x1, x2, x; uint8_t *buf; int64_t pos, cap; int overflow; int64_t step, *marks; } AC;

static inline void ac_put(AC *a, uint32_t b) { if (a->pos < a->cap) a->buf[a->pos++] = (uint8_t)b; else a->overflow = 1; }
static inline uint32_t ac_get(AC *a) { return a->pos < a->cap ? a->buf[a->pos++] : 0; }
static inline uint32_t ac_mid(const AC *a, uint32_t P) { return a->x1 + (uint32_t)(((uint64_t)(a->x2 - a->x1) * P) >> 16); }
static inline void ac_encode(AC *a, int bit, uint32_t P) {       /* P: probability of a one bit, 1..65535 of 65536 */
    uint32_t xm = ac_mid(a, P);
    if (bit) a->x2 = xm; else a->x1 = xm + 1;
    while (((a->x1 ^ a->x2) & 0xff000000u) == 0) { ac_put(a, a->x2 >> 24); a->x1 <<= 8; a->x2 = (a->x2 << 8) | 255; }
}
static inline int ac_decode(AC *a, uint32_t P) {
    uint32_t xm = ac_mid(a, P);
    int bit = a->x <= xm;
    if (bit) a->x2 = xm; else a->x1 = xm + 1;
    while (((a->x1 ^ a->x2) & 0xff000000u) == 0) { a->x1 <<= 8; a->x2 = (a->x2 << 8) | 255; a->x = (a->x << 8) | ac_get(a); }
    return bit;
}

static void learn_range(CM *c, const int32_t *sym, int64_t a, int64_t b) {   /* add sym[a..b) to the global tables */
    c->learn = 1; c->learn_mix = 0;
    bos(c);
    for (int64_t i = a; i < b; i++) {
        begin_symbol(c, NULL);
        for (int k = c->nbits - 1; k >= 0; k--) touch_bit(c, (sym[i] >> k) & 1);
        end_symbol(c, sym[i]);
    }
}

static void codec(CM *c, AC *a, int32_t *sym, int64_t n, const int32_t *term, int tlen, int delayed, int dec) {
    int64_t start = 0;
    c->feat_row = NULL;
    bos(c);
    for (int64_t i = 0; i < n; i++) {
        c->learn = !delayed; c->learn_mix = 1;
        begin_symbol(c, NULL);
        int32_t s = dec ? 0 : sym[i];
        for (int b = c->nbits - 1; b >= 0; b--) {
            double p = predict_bit(c);
            uint32_t P = (uint32_t)(p * 65536.0 + 0.5);
            if (P < 1) P = 1;
            if (P > 65535) P = 65535;
            int bit;
            if (dec) { bit = ac_decode(a, P); s = s * 2 + bit; } else { bit = (s >> b) & 1; ac_encode(a, bit, P); }
            update_bit(c, bit);
        }
        if (dec) sym[i] = s;
        end_symbol(c, s);
        if (a->marks && (i + 1) % a->step == 0) a->marks[(i + 1) / a->step - 1] = a->pos;    /* bytes used so far */
        int end = (i == n - 1);
        if (!end && tlen > 0 && i + 1 - start >= tlen) {
            end = 1;
            for (int j = 0; j < tlen; j++) if (sym[i - j] != term[tlen - 1 - j]) { end = 0; break; }
        }
        if (end) {
            if (delayed) { cm_rewind(c, i + 1 - start + 1); learn_range(c, sym, start, i + 1); }
            start = i + 1;
            if (i < n - 1) bos(c);
        }
    }
}

/* returns the number of bytes written to out, or -1 if cap bytes were not enough; marks[k] (if given) receives the
 * number of bytes written after (k + 1) * step symbols */
int64_t cm_compress(void *h, const int32_t *sym, int64_t n, const int32_t *term, int tlen, int delayed, uint8_t *out, int64_t cap,
                    int64_t step, int64_t *marks) {
    AC a = {0, 0xffffffffu, 0, out, 0, cap, 0, step, marks};
    codec((CM *)h, &a, (int32_t *)sym, n, term, tlen, delayed, 0);
    for (int k = 3; k >= 0; k--) ac_put(&a, a.x1 >> (8 * k));
    return a.overflow ? -1 : a.pos;
}

void cm_decompress(void *h, const uint8_t *in, int64_t len, int64_t n, const int32_t *term, int tlen, int delayed, int32_t *sym) {
    AC a = {0, 0xffffffffu, 0, (uint8_t *)in, 0, len, 0, 0, NULL};
    for (int k = 0; k < 4; k++) a.x = (a.x << 8) | ac_get(&a);
    codec((CM *)h, &a, sym, n, term, tlen, delayed, 1);
}

/* continue the current stream by m sampled symbols (tables frozen; local counts and matches keep running) */
void cm_generate(void *h, int64_t m, int32_t *out, double temperature, uint64_t seed) {
    CM *c = (CM *)h;
    c->learn = 0; c->learn_mix = 0; c->feat_row = NULL;
    if (seed) c->rng = seed;
    for (int64_t i = 0; i < m; i++) {
        begin_symbol(c, NULL);
        int32_t s = 0;
        for (int b = c->nbits - 1; b >= 0; b--) {
            double p = predict_bit(c);
            if (temperature != 1.0) { double a = pow(p, 1 / temperature), q = pow(1 - p, 1 / temperature); p = a / (a + q); }
            c->rng ^= c->rng << 13; c->rng ^= c->rng >> 7; c->rng ^= c->rng << 17;
            int bit = ((c->rng >> 11) * (1.0 / 9007199254740992.0)) < p;
            update_bit(c, bit);
            s = s * 2 + bit;
        }
        end_symbol(c, s);
        out[i] = s;
    }
}

static void dist_rec(CM *c, int bits_left, int32_t code, double prob, double *out) {
    if (bits_left == 0) { out[code] = prob; return; }
    double p1 = predict_bit(c);
    int node = c->node, gnode = c->gnode, bitpos = c->bitpos, seen = c->order_seen, ok[2] = {c->mm_ok[0], c->mm_ok[1]}, eb[2] = {c->mm_eb[0], c->mm_eb[1]};
    Bucket *bs[MAXM];
    for (int i = 0; i < c->n_models; i++) bs[i] = c->m[i].b;
    for (int bit = 0; bit < 2; bit++) {
        for (int k = 0; k < 2; k++) if (ok[k] && bit != eb[k]) c->mm_ok[k] = 0;
        c->node = node * 2 + bit; c->gnode = gnode * 2 + bit; c->bitpos = bitpos + 1;
        if (c->bitpos < c->nbits && (c->bitpos & 3) == 0) begin_group(c);
        dist_rec(c, bits_left - 1, code * 2 + bit, prob * (bit ? p1 : 1 - p1), out);
        c->node = node; c->gnode = gnode; c->bitpos = bitpos; c->order_seen = seen; c->mm_ok[0] = ok[0]; c->mm_ok[1] = ok[1];
        for (int i = 0; i < c->n_models; i++) c->m[i].b = bs[i];
    }
}

/* probability of every possible next symbol at the current position; changes nothing */
void cm_next_dist(void *h, const int64_t *aux_row, const double *feat_row, double *out) {
    CM *c = (CM *)h;
    int learn = c->learn, lmix = c->learn_mix;
    c->feat_row = feat_row;
    c->learn = 0; c->learn_mix = 0; c->nocreate = 1;
    begin_symbol(c, aux_row);
    dist_rec(c, c->nbits, 0, 1.0, out);
    c->nocreate = 0; c->learn = learn; c->learn_mix = lmix;
    c->feat_row = NULL;                                         /* the caller's arrays are not kept */
    c->aux_row = NULL;
}
