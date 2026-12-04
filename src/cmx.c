/* cmx.c - integer context mixing with a shared model and small per-entity states (the successor of ctxmix.c for
 * streams of many accounts, customers or devices).
 *
 * Every number in prediction, learning and coding is an integer, and every shift of a value that may be negative
 * goes through asr() (floor division by a power of two), so the same model, entity states and symbols give the
 * same bits on any compiler and CPU that has 32- and 64-bit integers; files are little-endian whatever the CPU.
 * Nothing grows with the stream: the model is a fixed set of tables, an entity state is a fixed number of bytes.
 *
 * A symbol of nbits bits is coded bit by bit, most significant first, along a binary tree (node 1 .. 2^nbits - 1).
 * Every input to the mixer is a 16-bit probability from a table of adaptive counters (probability, visits):
 *   shared   g0 order 0, g1-g3 the entity's last 1-3 symbols, g4 the caller's context for this symbol (aux),
 *            g5 aux with the last symbol; one table per model, indexed by a hash of context and node
 *   entity   l0 order 0, l1 and l2 the entity's last 1-2 symbols, in the entity's own small table (what this
 *            entity does, kept between its events the way a recurrent network keeps a state)
 * The mixer is one logistic regression on the stretched probabilities (Q8) with integer weights (Q16), one weight
 * set per (bit depth, how many events the entity has had: 0, 1-3, 4-15, 16+); then the result goes through an
 * adaptive probability map keyed by the last symbol's order-0 counter. Learning: mode bits 1 = shared tables,
 * 2 = mixer and map, 4 = entity tables. Scoring with a frozen model (mode 4) leaves the model unchanged, so
 * entities can be scored in any order or in parallel and give the same costs.
 *
 * Build: gcc -O2 -shared -fPIC -o libcmx.so cmx.c   (no -lm: no floating point)
 * WebAssembly: clang --target=wasm32 -O2 -nostdlib -DCMX_FREESTANDING -Wl,--no-entry -Wl,--export-all -o cmx.wasm cmx.c
 */
#include <stddef.h>
#include <stdint.h>
#ifndef CMX_FREESTANDING
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#else
/* WebAssembly without a C library (clang --target=wasm32 -nostdlib -DCMX_FREESTANDING): memory from a bump
 * allocator that grows the module's memory and never gives it back, and the two copies the code needs */
extern unsigned char __heap_base;
static size_t heap_top;
void *malloc(size_t n) {
    if (!heap_top) heap_top = (size_t)&__heap_base;
    size_t p = (heap_top + 63) & ~(size_t)63, end = p + n;
    size_t have = __builtin_wasm_memory_size(0) * 65536;
    if (end > have && __builtin_wasm_memory_grow(0, (end - have + 65535) / 65536) == (size_t)-1) return NULL;
    heap_top = end;
    return (void *)p;
}
void free(void *p) { (void)p; }
void *calloc(size_t n, size_t s) { unsigned char *p = (unsigned char *)malloc(n * s); if (p) for (size_t i = 0; i < n * s; i++) p[i] = 0; return p; }
void *aligned_alloc(size_t a, size_t n) { (void)a; return malloc(n); }
void *memset(void *d, int v, size_t n) { unsigned char *q = (unsigned char *)d; while (n--) *q++ = (unsigned char)v; return d; }
void *memcpy(void *d, const void *s, size_t n) { unsigned char *q = (unsigned char *)d; const unsigned char *r = (const unsigned char *)s; while (n--) *q++ = *r++; return d; }
#endif

#define NG 6                      /* shared models */
#define NL 3                      /* entity models */
#define NBASE 1                   /* tree-marginalized external base-probability residual input */
#define NIN (NG + NL + NBASE + 1) /* + bias */
#define HIST 4                    /* symbols an entity remembers */
#define MAGIC 0x31584D43u         /* "CMX1" */
#define VERSION 2u                /* v2: adds residual base-model weight slot + true read-only mode 0 */

typedef struct { uint16_t p, n; } Ctr;

typedef struct {
    int nbits, hbits, lbits, limit_g, limit_l, lr;
    Ctr *g[NG];
    int32_t *w;                   /* [nsets][NIN] */
    int nsets;
    uint16_t *apm;                /* [65536 contexts? no: 1024 rows][33] */
} CMX;

/* an entity state, serialised little-endian into cmx_ent_size() bytes */
typedef struct {
    uint32_t n;                   /* events seen (saturates) */
    int32_t hist[HIST];           /* last symbols, hist[0] the latest; -1 none */
    Ctr *loc;                     /* 2^lbits counters */
} Ent;

/* ------------------------------------------------------------------------------------------ integer helpers */
static inline int64_t asr(int64_t x, int s) { return x >= 0 ? x >> s : -((-x + ((int64_t)1 << s) - 1) >> s); }
static const int SQ[33] = {1, 2, 4, 6, 10, 17, 27, 45, 74, 120, 194, 311, 488, 747, 1102, 1546, 2048, 2550, 2994, 3349,
                           3608, 3785, 3902, 3976, 4022, 4051, 4069, 4079, 4086, 4090, 4092, 4094, 4095};
/* 4096 / (1 + e^(-d/256)) for d in [-2047, 2047], interpolated between the 33 points d = -2048 + 128 i */
static int squash(int d) {
    if (d > 2047) d = 2047;
    if (d < -2047) d = -2047;
    int e = d + 2048, i = e >> 7, w = e & 127;
    return (SQ[i] * (128 - w) + SQ[i + 1] * w + 64) >> 7;
}
static int16_t STR[4096];
static int tables_ready;
static uint32_t RATE[1024];
static void init_tables(void) {
    if (tables_ready) return;
    int pi = 0;
    for (int x = -2047; x <= 2047; x++) {             /* stretch = the inverse of squash */
        int v = squash(x);
        for (int i = pi; i <= v; i++) STR[i] = (int16_t)x;
        pi = v + 1;
    }
    for (int i = pi; i < 4096; i++) STR[i] = 2047;
    for (int n = 0; n < 1024; n++) RATE[n] = (uint32_t)(131072u / (2u * (uint32_t)n + 3u));   /* 65536 / (n + 1.5) */
    tables_ready = 1;
}
static inline int stretch16(uint32_t p16) { return STR[p16 >> 4]; }
static inline uint64_t mix64(uint64_t z) {
    z ^= z >> 30; z *= 0xbf58476d1ce4e5b9ULL; z ^= z >> 27; z *= 0x94d049bb133111ebULL; z ^= z >> 31; return z;
}
static inline void ctr_update(Ctr *c, int bit, int limit) {
    int64_t t = ((int64_t)bit << 16) - (int64_t)c->p;
    int64_t p = (int64_t)c->p + asr(t * (int64_t)RATE[c->n], 16);
    if (p < 32) p = 32;
    if (p > 65504) p = 65504;
    c->p = (uint16_t)p;
    if (c->n < limit) c->n++;
}
/* log2(x) in Q16 for x >= 1, by repeated squaring of the mantissa (integers only) */
static int64_t log2_q16(uint32_t x) {
    int e = 0; while ((x >> e) > 1) e++;
    uint64_t m = ((uint64_t)x << 30) >> e;             /* [2^30, 2^31): the mantissa in Q30 */
    int64_t r = (int64_t)e << 16;
    for (int i = 15; i >= 0; i--) {
        m = (m * m) >> 30;
        if (m >= ((uint64_t)2 << 30)) { m >>= 1; r |= (int64_t)1 << i; }
    }
    return r;
}

/* ------------------------------------------------------------------------------------------ model */
void cmx_free(void *h) {
    CMX *c = (CMX *)h;
    if (!c) return;
    for (int i = 0; i < NG; i++) free(c->g[i]);
    free(c->w); free(c->apm); free(c);
}
static void ctr_fill(Ctr *t, size_t n) { for (size_t i = 0; i < n; i++) { t[i].p = 32768; t[i].n = 0; } }
void *cmx_new(int nbits, int hbits, int lbits, int limit_g, int limit_l, int lr) {
    init_tables();
    if (nbits < 1 || nbits > 16 || hbits < 8 || hbits > 28 || lbits < 4 || lbits > 20) return NULL;
    CMX *c = (CMX *)calloc(1, sizeof(CMX));
    if (!c) return NULL;
    c->nbits = nbits; c->hbits = hbits; c->lbits = lbits; c->lr = lr;
    c->limit_g = limit_g > 1023 ? 1023 : limit_g; c->limit_l = limit_l > 1023 ? 1023 : limit_l;
    for (int i = 0; i < NG; i++) {
        c->g[i] = (Ctr *)malloc(((size_t)1 << hbits) * sizeof(Ctr));
        if (!c->g[i]) { cmx_free(c); return NULL; }
        ctr_fill(c->g[i], (size_t)1 << hbits);
    }
    c->nsets = nbits * 4;
    c->w = (int32_t *)malloc((size_t)c->nsets * NIN * sizeof(int32_t));
    c->apm = (uint16_t *)malloc((size_t)1024 * 33 * sizeof(uint16_t));
    if (!c->w || !c->apm) { cmx_free(c); return NULL; }
    for (int s = 0; s < c->nsets; s++) {
        for (int i = 0; i < NG + NL; i++) c->w[s * NIN + i] = 65536 / 4;
        c->w[s * NIN + NG + NL] = 65536;    /* residual base weight starts at 1.0 in Q16 */
        c->w[s * NIN + NIN - 1] = 0;        /* bias starts at 0 */
    }
    for (int r = 0; r < 1024; r++) for (int j = 0; j < 33; j++) c->apm[r * 33 + j] = (uint16_t)(squash((j - 16) * 128) * 16);
    return c;
}

int cmx_ent_size(void *h) { CMX *c = (CMX *)h; return 4 + 4 * HIST + 4 * (1 << c->lbits); }
int cmx_nbits(void *h) { return ((CMX *)h)->nbits; }
static void ent_init(CMX *c, Ent *e) {
    e->n = 0;
    for (int i = 0; i < HIST; i++) e->hist[i] = -1;
    ctr_fill(e->loc, (size_t)1 << c->lbits);
}
static void put32(uint8_t *b, uint32_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); b[2] = (uint8_t)(v >> 16); b[3] = (uint8_t)(v >> 24); }
static uint32_t get32(const uint8_t *b) { return (uint32_t)b[0] | (uint32_t)b[1] << 8 | (uint32_t)b[2] << 16 | (uint32_t)b[3] << 24; }
static void ent_read(CMX *c, Ent *e, const uint8_t *b) {
    e->n = get32(b);
    for (int i = 0; i < HIST; i++) e->hist[i] = (int32_t)get32(b + 4 + 4 * i);
    const uint8_t *q = b + 4 + 4 * HIST;
    for (int i = 0; i < (1 << c->lbits); i++) { uint32_t v = get32(q + 4 * i); e->loc[i].p = (uint16_t)v; e->loc[i].n = (uint16_t)(v >> 16); }
}
static void ent_write(CMX *c, const Ent *e, uint8_t *b) {
    put32(b, e->n);
    for (int i = 0; i < HIST; i++) put32(b + 4 + 4 * i, (uint32_t)e->hist[i]);
    uint8_t *q = b + 4 + 4 * HIST;
    for (int i = 0; i < (1 << c->lbits); i++) put32(q + 4 * i, (uint32_t)e->loc[i].p | (uint32_t)e->loc[i].n << 16);
}
/* a new entity's state into buf (cmx_ent_size bytes) */
void cmx_ent_new(void *h, uint8_t *buf) {
    CMX *c = (CMX *)h; Ent e; e.loc = (Ctr *)malloc(((size_t)1 << c->lbits) * sizeof(Ctr));
    if (!e.loc) return;
    ent_init(c, &e); ent_write(c, &e, buf); free(e.loc);
}

/* ------------------------------------------------------------------------------------------ one symbol */
typedef struct {
    uint64_t gctx[NG], lctx[NL];
    Ctr *gc[NG], *lc[NL];
    int st[NIN], set, apm_row, apm_j, apm_w, pmix, p;
} Step;

static void contexts(CMX *c, const Ent *e, int64_t aux, uint64_t *g, uint64_t *l) {
    uint64_t h1 = (uint64_t)(uint32_t)e->hist[0], h2 = (uint64_t)(uint32_t)e->hist[1], h3 = (uint64_t)(uint32_t)e->hist[2];
    g[0] = mix64(1);
    g[1] = mix64(2 ^ (h1 << 8));
    g[2] = mix64(3 ^ (h1 << 8) ^ (h2 << 32));
    g[3] = mix64(4 ^ mix64(h1 << 8 ^ h2 << 32) ^ h3);
    g[4] = mix64(5 ^ ((uint64_t)aux << 8));
    g[5] = mix64(6 ^ mix64((uint64_t)aux << 8) ^ h1);
    l[0] = mix64(11); l[1] = mix64(12 ^ (h1 << 8)); l[2] = mix64(13 ^ (h1 << 8) ^ (h2 << 32));
    (void)c;
}
static inline size_t slot(uint64_t ctx, int node, int bits) { return (size_t)(mix64(ctx + (uint64_t)node * 0x9E3779B97F4A7C15ULL) >> (64 - bits)); }

/* Marginalize a V-way non-negative integer base distribution down the binary tree: tree[V + s] = base_p[s],
 * tree[node] = tree[2 * node] + tree[2 * node + 1], giving exact conditional bit probability tree[2*node+1] / tree[node]. */
static void build_base_tree(const uint32_t *base_p, int V, uint64_t *tree) {
    for (int s = 0; s < V; s++) tree[V + s] = (uint64_t)base_p[s];
    for (int node = V - 1; node >= 1; node--) tree[node] = tree[2 * node] + tree[2 * node + 1];
}
static inline uint32_t base_node_p16(const uint64_t *tree, int node) {
    uint64_t tot = tree[node];
    if (tot == 0) return 32768;
    uint64_t num = tree[2 * node + 1];
    uint64_t p;
    if (tot <= ((uint64_t)1 << 47)) {
        p = (num * 65536ULL + (tot >> 1)) / tot;
    } else {
        uint64_t denom = tot >> 16;
        p = (num + (denom >> 1)) / (denom ? denom : 1ULL);
    }
    if (p < 32) p = 32;
    if (p > 65504) p = 65504;
    return (uint32_t)p;
}

/* P(bit = 1) in 12 bits, 1..4095, for the node */
static int predict(CMX *c, Ent *e, Step *s, int node, int depth, const uint64_t *base_tree) {
    for (int i = 0; i < NG; i++) { s->gc[i] = &c->g[i][slot(s->gctx[i], node, c->hbits)]; s->st[i] = stretch16(s->gc[i]->p); }
    for (int i = 0; i < NL; i++) { s->lc[i] = &e->loc[slot(s->lctx[i], node, c->lbits)]; s->st[NG + i] = stretch16(s->lc[i]->p); }
    s->st[NG + NL] = base_tree ? stretch16(base_node_p16(base_tree, node)) : 0;
    s->st[NIN - 1] = 256;
    int nb = e->n == 0 ? 0 : e->n < 4 ? 1 : e->n < 16 ? 2 : 3;
    s->set = depth * 4 + nb;
    const int32_t *w = c->w + s->set * NIN;
    int64_t dot = 0;
    for (int i = 0; i < NIN; i++) dot += (int64_t)w[i] * s->st[i];
    int d = (int)asr(dot, 16);
    s->pmix = squash(d);
    /* the map: row = (depth, order-0 entity counter's bucket), interpolated over the stretched mixer output */
    int dd = d > 2047 ? 2047 : d < -2047 ? -2047 : d;
    int e2 = dd + 2048;
    s->apm_row = (depth * 64 + (s->lc[0]->p >> 10)) & 1023;
    s->apm_j = e2 >> 7; s->apm_w = e2 & 127;
    const uint16_t *a = c->apm + s->apm_row * 33;
    int pa = (a[s->apm_j] * (128 - s->apm_w) + a[s->apm_j + 1] * s->apm_w) >> 11;     /* 16 bits -> 12 bits */
    int p = (s->pmix + 3 * pa + 2) >> 2;
    if (p < 1) p = 1;
    if (p > 4095) p = 4095;
    s->p = p;
    return p;
}
static void learn(CMX *c, Ent *e, Step *s, int bit, int mode) {
    (void)e;
    if (mode & 1) for (int i = 0; i < NG; i++) ctr_update(s->gc[i], bit, c->limit_g);
    if (mode & 4) for (int i = 0; i < NL; i++) ctr_update(s->lc[i], bit, c->limit_l);
    if (mode & 2) {
        int err = ((bit << 12) - s->pmix) * c->lr;                 /* Q12 times the step */
        int32_t *w = c->w + s->set * NIN;
        for (int i = 0; i < NIN; i++) {
            int64_t nw = (int64_t)w[i] + asr((int64_t)s->st[i] * err, 14);
            if (nw > 0x7fffffff / 2) nw = 0x7fffffff / 2;
            if (nw < -0x7fffffff / 2) nw = -0x7fffffff / 2;
            w[i] = (int32_t)nw;
        }
        uint16_t *a = c->apm + s->apm_row * 33;
        int tgt = bit ? 65535 : 0;
        a[s->apm_j] = (uint16_t)(a[s->apm_j] + asr((int64_t)(tgt - a[s->apm_j]) * (128 - s->apm_w), 13));
        a[s->apm_j + 1] = (uint16_t)(a[s->apm_j + 1] + asr((int64_t)(tgt - a[s->apm_j + 1]) * s->apm_w, 13));
    }
}
static void end_symbol(Ent *e, int32_t sym) {
    for (int i = HIST - 1; i > 0; i--) e->hist[i] = e->hist[i - 1];
    e->hist[0] = sym;
    if (e->n < 0xffffffffu) e->n++;
}

/* ------------------------------------------------------------------------------------------ the coder */
typedef struct { uint32_t x1, x2, x; uint8_t *buf; int64_t pos, cap; int overflow; } AC;
static inline void ac_put(AC *a, uint32_t b) { if (a->pos < a->cap) a->buf[a->pos++] = (uint8_t)b; else a->overflow = 1; }
static inline uint32_t ac_get(AC *a) { return a->pos < a->cap ? a->buf[a->pos++] : 0; }
static inline uint32_t ac_mid(const AC *a, int p12) { return a->x1 + (uint32_t)(((uint64_t)(a->x2 - a->x1) * (uint32_t)p12) >> 12); }
static void ac_encode(AC *a, int bit, int p12) {
    uint32_t m = ac_mid(a, p12);
    if (bit) a->x2 = m; else a->x1 = m + 1;
    while (((a->x1 ^ a->x2) & 0xff000000u) == 0) { ac_put(a, a->x2 >> 24); a->x1 <<= 8; a->x2 = (a->x2 << 8) | 255; }
}
static int ac_decode(AC *a, int p12) {
    uint32_t m = ac_mid(a, p12);
    int bit = a->x <= m;
    if (bit) a->x2 = m; else a->x1 = m + 1;
    while (((a->x1 ^ a->x2) & 0xff000000u) == 0) { a->x1 <<= 8; a->x2 = (a->x2 << 8) | 255; a->x = (a->x << 8) | ac_get(a); }
    return bit;
}

/* the work on n symbols of one entity. op 0: costs (Q16 bits per symbol into cost; NULL allowed); 1: encode into
 * ac; 2: decode from ac into sym.
 * Mode bitmask (no longer forces | 4 unconditionally):
 *   0: strictly read-only (does not mutate shared tables, mixer, entity tables, entity history, or ebuf)
 *   1: learn shared tables; 2: learn mixer & apm; 4: learn entity local tables; 8: advance entity history only.
 * Any non-zero mode advances entity history and writes back ebuf. */
static int run(CMX *c, uint8_t *ebuf, int32_t *sym, const int64_t *aux, const uint32_t *base_p, int64_t n, int mode, int op, AC *ac, int64_t *cost) {
    int V = 1 << c->nbits;
    if (op != 2) {
        for (int64_t t = 0; t < n; t++) if (sym[t] < 0 || sym[t] >= V) return -2;
    }
    Ent e; e.loc = (Ctr *)malloc(((size_t)1 << c->lbits) * sizeof(Ctr));
    uint64_t *base_tree = base_p ? (uint64_t *)malloc((size_t)(2 * V) * sizeof(uint64_t)) : NULL;
    if (!e.loc || (base_p && !base_tree)) { free(e.loc); free(base_tree); return -1; }
    ent_read(c, &e, ebuf);
    Step s;
    for (int64_t t = 0; t < n; t++) {
        contexts(c, &e, aux ? aux[t] : 0, s.gctx, s.lctx);
        if (base_p) build_base_tree(base_p + (size_t)t * (size_t)V, V, base_tree);
        int node = 1, x = 0;
        int64_t cs = 0;
        for (int d = 0; d < c->nbits; d++) {
            int p = predict(c, &e, &s, node, d, base_tree);
            int bit;
            if (op == 2) bit = ac_decode(ac, p);
            else {
                bit = (sym[t] >> (c->nbits - 1 - d)) & 1;
                if (op == 1) ac_encode(ac, bit, p);
                if (cost) cs += ((int64_t)12 << 16) - log2_q16((uint32_t)(bit ? p : 4096 - p));
            }
            if (mode & 7) learn(c, &e, &s, bit, mode);
            node = node * 2 + bit; x = x * 2 + bit;
        }
        if (op == 2) sym[t] = x;
        if (cost) cost[t] = cs;
        if (mode != 0) end_symbol(&e, x);
    }
    if (mode != 0) ent_write(c, &e, ebuf);
    free(e.loc);
    free(base_tree);
    return 0;
}

/* costs: Q16 bits of each symbol given everything before it; mode 0 is strictly read-only */
int cmx_score(void *h, uint8_t *ebuf, const int32_t *sym, const int64_t *aux, int64_t n, int mode, int64_t *cost) {
    return run((CMX *)h, ebuf, (int32_t *)sym, aux, NULL, n, mode, 0, NULL, cost);
}
/* costs with optional tree-marginalized V-way base distribution (n * V uint32_t weights, or NULL) */
int cmx_score_base(void *h, uint8_t *ebuf, const int32_t *sym, const int64_t *aux, const uint32_t *base_p, int64_t n, int mode, int64_t *cost) {
    return run((CMX *)h, ebuf, (int32_t *)sym, aux, base_p, n, mode, 0, NULL, cost);
}
/* Gated anomaly-safe scoring: scores each symbol read-only first; commits learning (mode) and entity history
 * ONLY when cost < max_cost_q16, preventing flagged anomalies from poisoning entity local tables. */
int cmx_score_gated(void *h, uint8_t *ebuf, const int32_t *sym, const int64_t *aux, const uint32_t *base_p,
                    int64_t n, int mode, int64_t max_cost_q16, int64_t *cost, uint8_t *committed) {
    CMX *c = (CMX *)h;
    int V = 1 << c->nbits;
    for (int64_t t = 0; t < n; t++) if (sym[t] < 0 || sym[t] >= V) return -2;
    Ent e; e.loc = (Ctr *)malloc(((size_t)1 << c->lbits) * sizeof(Ctr));
    uint64_t *base_tree = base_p ? (uint64_t *)malloc((size_t)(2 * V) * sizeof(uint64_t)) : NULL;
    if (!e.loc || (base_p && !base_tree)) { free(e.loc); free(base_tree); return -1; }
    ent_read(c, &e, ebuf);
    Step s;
    int dirty = 0;
    for (int64_t t = 0; t < n; t++) {
        contexts(c, &e, aux ? aux[t] : 0, s.gctx, s.lctx);
        if (base_p) build_base_tree(base_p + (size_t)t * (size_t)V, V, base_tree);
        int node = 1;
        int64_t cs = 0;
        for (int d = 0; d < c->nbits; d++) {
            int p = predict(c, &e, &s, node, d, base_tree);
            int bit = (sym[t] >> (c->nbits - 1 - d)) & 1;
            cs += ((int64_t)12 << 16) - log2_q16((uint32_t)(bit ? p : 4096 - p));
            node = node * 2 + bit;
        }
        if (cost) cost[t] = cs;
        if (mode != 0 && cs < max_cost_q16) {
            if (mode & 7) {
                node = 1;
                for (int d = 0; d < c->nbits; d++) {
                    (void)predict(c, &e, &s, node, d, base_tree);
                    int bit = (sym[t] >> (c->nbits - 1 - d)) & 1;
                    learn(c, &e, &s, bit, mode);
                    node = node * 2 + bit;
                }
            }
            end_symbol(&e, sym[t]);
            dirty = 1;
            if (committed) committed[t] = 1;
        } else {
            if (committed) committed[t] = 0;
        }
    }
    if (dirty) ent_write(c, &e, ebuf);
    free(e.loc);
    free(base_tree);
    return 0;
}
/* Read-only full V-way predictive next-symbol distribution in Q48 (exact sum == 1ULL << 48). */
int cmx_next_dist(void *h, const uint8_t *ebuf, int64_t aux, const uint32_t *base_p, uint64_t *out_q48) {
    CMX *c = (CMX *)h;
    int V = 1 << c->nbits;
    Ent e; e.loc = (Ctr *)malloc(((size_t)1 << c->lbits) * sizeof(Ctr));
    uint64_t *mass = (uint64_t *)malloc((size_t)(2 * V) * sizeof(uint64_t));
    uint64_t *base_tree = base_p ? (uint64_t *)malloc((size_t)(2 * V) * sizeof(uint64_t)) : NULL;
    if (!e.loc || !mass || (base_p && !base_tree)) { free(e.loc); free(mass); free(base_tree); return -1; }
    ent_read(c, &e, ebuf);
    Step s;
    contexts(c, &e, aux, s.gctx, s.lctx);
    if (base_p) build_base_tree(base_p, V, base_tree);
    mass[1] = (uint64_t)1 << 48;
    for (int d = 0; d < c->nbits; d++) {
        int start = 1 << d, end = 2 << d;
        for (int node = start; node < end; node++) {
            uint64_t m = mass[node];
            int p = predict(c, &e, &s, node, d, base_tree);
            uint64_t r = (m * (uint64_t)p + 2048ULL) >> 12;
            if (r > m) r = m;
            mass[2 * node + 1] = r;
            mass[2 * node] = m - r;
        }
    }
    for (int sym = 0; sym < V; sym++) out_q48[sym] = mass[V + sym];
    free(e.loc); free(mass); free(base_tree);
    return 0;
}
/* compressed size in bytes, or -1 if cap is too small; mode as in cmx_score (the decoder must use the same) */
int64_t cmx_compress(void *h, uint8_t *ebuf, const int32_t *sym, const int64_t *aux, int64_t n, int mode, uint8_t *out, int64_t cap) {
    AC a = {0, 0xffffffffu, 0, out, 0, cap, 0};
    if (run((CMX *)h, ebuf, (int32_t *)sym, aux, NULL, n, mode, 1, &a, NULL)) return -2;
    for (int i = 0; i < 4; i++) { ac_put(&a, a.x1 >> 24); a.x1 <<= 8; }
    return a.overflow ? -1 : a.pos;
}
int cmx_decompress(void *h, uint8_t *ebuf, const uint8_t *in, int64_t len, const int64_t *aux, int64_t n, int mode, int32_t *sym) {
    AC a = {0, 0xffffffffu, 0, (uint8_t *)in, 0, len, 0};
    for (int i = 0; i < 4; i++) a.x = (a.x << 8) | ac_get(&a);
    return run((CMX *)h, ebuf, sym, aux, NULL, n, mode, 2, &a, NULL);
}

/* ------------------------------------------------------------------------------------------ model as bytes */
/* the model as little-endian bytes: cmx_model_size(h) of them (for a file, a database or a WebAssembly host) */
int64_t cmx_model_size(void *h) {
    CMX *c = (CMX *)h;
    return 4 * (8 + (int64_t)NG * ((int64_t)1 << c->hbits) + (int64_t)c->nsets * NIN + 1024 * 33);
}
void cmx_save_buf(void *h, uint8_t *b) {
    CMX *c = (CMX *)h;
    uint32_t head[8] = {MAGIC, VERSION, (uint32_t)c->nbits, (uint32_t)c->hbits, (uint32_t)c->lbits, (uint32_t)c->limit_g, (uint32_t)c->limit_l, (uint32_t)c->lr};
    for (int i = 0; i < 8; i++, b += 4) put32(b, head[i]);
    for (int g = 0; g < NG; g++) for (size_t i = 0; i < ((size_t)1 << c->hbits); i++, b += 4) put32(b, (uint32_t)c->g[g][i].p | (uint32_t)c->g[g][i].n << 16);
    for (int i = 0; i < c->nsets * NIN; i++, b += 4) put32(b, (uint32_t)c->w[i]);
    for (int i = 0; i < 1024 * 33; i++, b += 4) put32(b, c->apm[i]);
}
void *cmx_load_buf(const uint8_t *b, int64_t len) {
    if (len < 32 || get32(b) != MAGIC || get32(b + 4) != VERSION) return NULL;
    CMX *c = (CMX *)cmx_new((int)get32(b + 8), (int)get32(b + 12), (int)get32(b + 16), (int)get32(b + 20), (int)get32(b + 24), (int)get32(b + 28));
    if (!c) return NULL;
    if (cmx_model_size(c) != len) { cmx_free(c); return NULL; }
    b += 32;
    for (int g = 0; g < NG; g++) for (size_t i = 0; i < ((size_t)1 << c->hbits); i++, b += 4) { uint32_t v = get32(b); c->g[g][i].p = (uint16_t)v; c->g[g][i].n = (uint16_t)(v >> 16); }
    for (int i = 0; i < c->nsets * NIN; i++, b += 4) c->w[i] = (int32_t)get32(b);
    for (int i = 0; i < 1024 * 33; i++, b += 4) c->apm[i] = (uint16_t)get32(b);
    return c;
}

#ifndef CMX_FREESTANDING
/* ------------------------------------------------------------------------------------------ files */
static int wr32(FILE *f, uint32_t v) { uint8_t b[4]; put32(b, v); return fwrite(b, 1, 4, f) == 4 ? 0 : -1; }
static int rd32(FILE *f, uint32_t *v) { uint8_t b[4]; if (fread(b, 1, 4, f) != 4) return -1; *v = get32(b); return 0; }
int cmx_save(void *h, const char *path) {
    CMX *c = (CMX *)h;
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    int bad = 0;
    uint32_t head[8] = {MAGIC, VERSION, (uint32_t)c->nbits, (uint32_t)c->hbits, (uint32_t)c->lbits, (uint32_t)c->limit_g, (uint32_t)c->limit_l, (uint32_t)c->lr};
    for (int i = 0; i < 8; i++) bad |= wr32(f, head[i]);
    for (int g = 0; g < NG; g++) for (size_t i = 0; i < ((size_t)1 << c->hbits); i++) bad |= wr32(f, (uint32_t)c->g[g][i].p | (uint32_t)c->g[g][i].n << 16);
    for (int i = 0; i < c->nsets * NIN; i++) bad |= wr32(f, (uint32_t)c->w[i]);
    for (int i = 0; i < 1024 * 33; i++) bad |= wr32(f, c->apm[i]);
    bad |= fclose(f);
    return bad ? -1 : 0;
}
void *cmx_load(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    uint32_t head[8];
    for (int i = 0; i < 8; i++) if (rd32(f, &head[i])) { fclose(f); return NULL; }
    if (head[0] != MAGIC || head[1] != VERSION) { fclose(f); return NULL; }
    CMX *c = (CMX *)cmx_new((int)head[2], (int)head[3], (int)head[4], (int)head[5], (int)head[6], (int)head[7]);
    if (!c) { fclose(f); return NULL; }
    uint32_t v; int bad = 0;
    for (int g = 0; g < NG && !bad; g++) for (size_t i = 0; i < ((size_t)1 << c->hbits) && !bad; i++) { bad = rd32(f, &v); c->g[g][i].p = (uint16_t)v; c->g[g][i].n = (uint16_t)(v >> 16); }
    for (int i = 0; i < c->nsets * NIN && !bad; i++) { bad = rd32(f, &v); c->w[i] = (int32_t)v; }
    for (int i = 0; i < 1024 * 33 && !bad; i++) { bad = rd32(f, &v); c->apm[i] = (uint16_t)v; }
    fclose(f);
    if (bad) { cmx_free(c); return NULL; }
    return c;
}
#endif

/* a 64-bit fingerprint of the model's state (for tests) */
uint64_t cmx_fingerprint(void *h) {
    CMX *c = (CMX *)h; uint64_t z = 0;
    for (int g = 0; g < NG; g++) for (size_t i = 0; i < ((size_t)1 << c->hbits); i++) z = mix64(z ^ ((uint64_t)c->g[g][i].p | (uint64_t)c->g[g][i].n << 16));
    for (int i = 0; i < c->nsets * NIN; i++) z = mix64(z ^ (uint32_t)c->w[i]);
    for (int i = 0; i < 1024 * 33; i++) z = mix64(z ^ c->apm[i]);
    return z;
}
