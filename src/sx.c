/* sx.c - study 30: bottom-up search over BUSTLE's string language (22 operations; strings, integers, booleans),
 * as in CrossBeam's baseline enumeration (google-research/crossbeam, crossbeam/algorithm/baseline_enumeration.py):
 * values of weight 1 are the task's constants and inputs; an operation of weight 1 applied to values of weights
 * w1..wk gives a value of weight 1 + w1 + .. + wk; weights are visited in increasing order, argument weights in the
 * order of CrossBeam's generate_partitions and argument values in itertools.product's order; a value is kept once
 * per behaviour on the examples, only if every example runs and passes BUSTLE's small-value filter (integers within
 * +-99, strings shorter than 100 characters). The operations follow crossbeam/dsl/bustle_operations.py.
 *
 * With a scorer (boosted trees on features of a value against the target), a new value is placed at its weight
 * plus a penalty min(PMAX, round(WPEN * (ZREF - z))) when positive, as in xe.c; pools are kept by that priority and a
 * bucket combines arguments whose priorities sum to the bucket minus 1. Without a scorer the priority is the weight
 * and the order is CrossBeam's.
 *
 * Strings are sequences of code points below 65536; case changes use tables made by Python's own str methods
 * (sx_set_case), so they agree with Python; a character whose case change is not one character is an error. */
#include <stddef.h>
#include <stdint.h>
#ifndef SX_FREESTANDING
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <setjmp.h>
#else
/* WebAssembly without a C library (clang --target=wasm32 -nostdlib -DSX_FREESTANDING): a bump allocator that
 * never gives memory back, the copies and compares the code needs, CPU time from the host (env.cpu_seconds), and
 * running out of memory traps instead of returning an error */
extern unsigned char __heap_base;
static size_t heap_top;
void *malloc(size_t n) {
    if (!heap_top) heap_top = (size_t)&__heap_base;
    size_t p = (heap_top + 15) & ~(size_t)15, end = p + 16 + n;
    size_t have = __builtin_wasm_memory_size(0) * 65536;
    if (end > have && __builtin_wasm_memory_grow(0, (end - have + 65535) / 65536) == (size_t)-1) return NULL;
    heap_top = end;
    *(size_t *)p = n;                                   /* the size, for realloc */
    return (void *)(p + 16);
}
void free(void *p) { (void)p; }
void *memcpy(void *d, const void *s, size_t n) { unsigned char *q = (unsigned char *)d; const unsigned char *r = (const unsigned char *)s; while (n--) *q++ = *r++; return d; }
void *memset(void *d, int v, size_t n) { unsigned char *q = (unsigned char *)d; while (n--) *q++ = (unsigned char)v; return d; }
int memcmp(const void *a, const void *b, size_t n) { const unsigned char *p = (const unsigned char *)a, *q = (const unsigned char *)b; for (; n; n--, p++, q++) if (*p != *q) return *p < *q ? -1 : 1; return 0; }
void *calloc(size_t n, size_t s) { void *p = malloc(n * s); if (p) memset(p, 0, n * s); return p; }
void *realloc(void *p, size_t n) {
    if (!p) return malloc(n);
    size_t old = *(size_t *)((unsigned char *)p - 16);
    if (n <= old) return p;
    void *q = malloc(n); if (q) memcpy(q, p, old);
    return q;
}
__attribute__((import_module("env"), import_name("cpu_seconds"))) double host_cpu_seconds(void);
typedef int jmp_buf[1];
#define setjmp(b) 0
#define longjmp(b, v) __builtin_trap()
#define fprintf(...) ((void)0)
#define abort() __builtin_trap()
#endif

#define TS 0
#define TI 1
#define TB 2
#define NOP 22
#define MAXIN 8
#define MAXEX 32
#define MAXS 2048            /* buffers: strings up to this; the filter is MAXSL */
static int MAXSL = 100;      /* strings must be shorter than this, integers within +-(MAXSL - 1): BUSTLE's filter at 100 */
#define MAXB 96              /* priorities (buckets) */
#define MAXK 4               /* arguments */
#define NFT 64               /* features */

typedef uint16_t ch;

/* ----------------------------------------------------------------------------------------- operations */
static const char *OPNAME[NOP] = {"Add", "Concatenate", "Find", "Find", "Left", "Len", "Mid", "Minus", "Replace", "Right", "Trim",
                                  "Lower", "Upper", "Proper", "Rept", "Substitute", "Substitute", "To_Text", "If", "Exact", "Gt", "Gte"};
static const int8_t ARITY[NOP] = {2, 2, 2, 3, 2, 1, 3, 2, 4, 2, 1, 1, 1, 1, 2, 3, 4, 1, 3, 2, 2, 2};
static const int8_t ARGT[NOP][MAXK] = {
    {TI, TI}, {TS, TS}, {TS, TS}, {TS, TS, TI}, {TS, TI}, {TS}, {TS, TI, TI}, {TI, TI}, {TS, TI, TI, TS}, {TS, TI}, {TS},
    {TS}, {TS}, {TS}, {TS, TI}, {TS, TS, TS}, {TS, TS, TS, TI}, {TI}, {TB, TS, TS}, {TS, TS}, {TI, TI}, {TI, TI}};
static const int8_t RET[NOP] = {TI, TS, TI, TI, TS, TI, TS, TI, TS, TS, TS, TS, TS, TS, TS, TS, TS, TS, TS, TB, TB, TB};

static uint16_t CLOW[65536], CUP[65536], CTIT[65536];   /* 0xFFFF: no one-character mapping */
static uint8_t CCASED[65536];
static int CASE_SET = 0;
void sx_set_case(const uint16_t *low, const uint16_t *up, const uint16_t *tit, const uint8_t *cased) {
    memcpy(CLOW, low, sizeof CLOW); memcpy(CUP, up, sizeof CUP); memcpy(CTIT, tit, sizeof CTIT); memcpy(CCASED, cased, sizeof CCASED);
    CASE_SET = 1;
}

/* one example's value of an argument */
typedef struct { int t; int n; const ch *s; int i; } arg;

static int find_from(const ch *s, int n, const ch *p, int m, int start) {      /* Python's s.find(p, start) */
    if (start < 0) start = 0;
    if (start > n) return -1;
    for (int i = start; i + m <= n; i++) if (!memcmp(s + i, p, (size_t)m * sizeof(ch))) return i;
    return -1;
}
/* hooks for an outside proposer: an operation's own weight (1: CrossBeam's; 0 or less: not allowed) and the
 * weights of the leaf values (constants, inputs and seeded values; 1 unless set) */
static int OPW[22] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static int *LEAFW, NLEAFW;
/* an integer as decimal text (what "%d" gives), without a C library */
static int itos(char *t, int x) {
    char b[12]; int n = 0, m = 0; unsigned u = x < 0 ? 0u - (unsigned)x : (unsigned)x;
    do { b[n++] = (char)('0' + u % 10); u /= 10; } while (u);
    if (x < 0) t[m++] = '-';
    while (n) t[m++] = b[--n];
    return m;
}
static int clampi(int x, int lo, int hi) { return x < lo ? lo : (x > hi ? hi : x); }

/* applies op to one example; returns 0 on an error (or a value that fails the filter), else fills *o */
static int ap1(int f, const arg *a, arg *o, ch *buf) {
    int n;
    switch (f) {
    case 0: o->i = a[0].i + a[1].i; break;
    case 1: n = a[0].n + a[1].n; if (n >= MAXSL) return 0;
        memcpy(buf, a[0].s, a[0].n * sizeof(ch)); memcpy(buf + a[0].n, a[1].s, a[1].n * sizeof(ch)); o->s = buf; o->n = n; break;
    case 2: { int k = find_from(a[1].s, a[1].n, a[0].s, a[0].n, 0); if (k < 0) return 0; o->i = k + 1; break; }
    case 3: { int st = a[2].i; if (st <= 0 || st > a[1].n) return 0;
        int k = find_from(a[1].s, a[1].n, a[0].s, a[0].n, st - 1); if (k < 0) return 0; o->i = k + 1; break; }
    case 4: if (a[1].i < 0) return 0; o->s = a[0].s; o->n = a[1].i < a[0].n ? a[1].i : a[0].n; break;
    case 5: o->i = a[0].n; break;
    case 6: { int st = a[1].i, m = a[2].i; if (st <= 0 || m < 0) return 0;
        int lo = clampi(st - 1, 0, a[0].n), hi = clampi(st - 1 + m, 0, a[0].n); if (hi < lo) hi = lo;
        o->s = a[0].s + lo; o->n = hi - lo; break; }
    case 7: o->i = a[0].i - a[1].i; break;
    case 8: { int st = a[1].i, m = a[2].i; if (st <= 0 || m < 0) return 0;
        int head = clampi(st - 1, 0, a[0].n), tail = clampi(st - 1 + m, 0, a[0].n);
        n = head + a[3].n + (a[0].n - tail); if (n >= MAXSL) return 0;
        memcpy(buf, a[0].s, head * sizeof(ch)); memcpy(buf + head, a[3].s, a[3].n * sizeof(ch));
        memcpy(buf + head + a[3].n, a[0].s + tail, (a[0].n - tail) * sizeof(ch)); o->s = buf; o->n = n; break; }
    case 9: { if (a[1].i < 0) return 0; int st = a[0].n - a[1].i; if (st < 0) st = 0; o->s = a[0].s + st; o->n = a[0].n - st; break; }
    case 10: { int i = 0, j = a[0].n; while (i < j && a[0].s[i] == ' ') i++; while (j > i && a[0].s[j - 1] == ' ') j--;
        n = 0; for (int k = i; k < j; k++) { if (a[0].s[k] == ' ' && n && buf[n - 1] == ' ') continue; buf[n++] = a[0].s[k]; }
        o->s = buf; o->n = n; break; }
    case 11: case 12: case 13: {
        if (!CASE_SET) return 0;
        int prev = 0;
        for (int k = 0; k < a[0].n; k++) {
            ch c = a[0].s[k], m;
            if (f == 11) m = CLOW[c]; else if (f == 12) m = CUP[c]; else m = prev ? CLOW[c] : CTIT[c];
            if (m == 0xFFFF) return 0;
            buf[k] = m; prev = CCASED[c];
        }
        o->s = buf; o->n = a[0].n; break; }
    case 14: { int t = a[1].i; if (t < 0) return 0; if (a[0].n * t > MAXSL) return 0; n = a[0].n * t; if (n >= MAXSL) return 0;
        for (int k = 0; k < t; k++) memcpy(buf + k * a[0].n, a[0].s, a[0].n * sizeof(ch)); o->s = buf; o->n = n; break; }
    case 15: case 16: {
        const arg *src = &a[0], *se = &a[1], *rp = &a[2];
        int occ = f == 16 ? a[3].i : 0;
        if (f == 16 && occ < 0) return 0;
        if (se->n == 0) { o->s = src->s; o->n = src->n; break; }
        if (occ == 0) {                                   /* every occurrence, left to right, without overlap */
            n = 0; int i = 0;
            while (i <= src->n) {
                int k = find_from(src->s, src->n, se->s, se->n, i);
                if (k < 0) break;
                if (n + (k - i) + rp->n >= MAXSL) return 0;
                memcpy(buf + n, src->s + i, (k - i) * sizeof(ch)); n += k - i;
                memcpy(buf + n, rp->s, rp->n * sizeof(ch)); n += rp->n;
                i = k + se->n;
            }
            if (n + (src->n - i) >= MAXSL) return 0;
            memcpy(buf + n, src->s + i, (src->n - i) * sizeof(ch)); n += src->n - i;
            o->s = buf; o->n = n; break;
        }
        int idx = -1;
        for (int r = 0; r < occ; r++) { idx += 1; idx = find_from(src->s, src->n, se->s, se->n, idx); if (idx == -1) break; }
        if (idx == -1) { o->s = src->s; o->n = src->n; break; }
        n = idx + rp->n + (src->n - idx - se->n); if (n >= MAXSL) return 0;
        memcpy(buf, src->s, idx * sizeof(ch)); memcpy(buf + idx, rp->s, rp->n * sizeof(ch));
        memcpy(buf + idx + rp->n, src->s + idx + se->n, (src->n - idx - se->n) * sizeof(ch)); o->s = buf; o->n = n; break; }
    case 17: { char t[12]; int m = itos(t, a[0].i);
        for (int k = 0; k < m; k++) buf[k] = (ch)t[k]; o->s = buf; o->n = m; break; }
    case 18: if (a[0].i) { o->s = a[1].s; o->n = a[1].n; } else { o->s = a[2].s; o->n = a[2].n; } break;
    case 19: o->i = a[0].n == a[1].n && !memcmp(a[0].s, a[1].s, a[0].n * sizeof(ch)); break;
    case 20: o->i = a[0].i > a[1].i; break;
    default: o->i = a[0].i >= a[1].i; break;
    }
    o->t = RET[f];
    if (o->t == TI && (o->i >= MAXSL || o->i <= -MAXSL)) return 0;      /* BUSTLE's filter */
    if (o->t == TS && o->n >= MAXSL) return 0;
    return 1;
}

/* ----------------------------------------------------------------------------------------- the value store */
/* a record is a run of 16-bit units: the type, then per example: a string as its length and its characters; an
 * integer or a boolean as one unit (two's complement). Lengths in the store are in bytes (twice the units). */
static int NEX, NFIT;                        /* examples; the first NFIT have outputs, the rest are inputs only */
static int NFIT_SET, CONS_PEN, PIECE_PEN;     /* set by sx_set_unlabeled */
static uint8_t *ARENA; static size_t arena_n, arena_cap;
static uint64_t *ROFF; static uint32_t *RLEN, *RHASH; static uint16_t *WBASE, *WPRI; static int16_t *VOP; static uint32_t *VARG;
static size_t nval, capv;
static uint32_t *HT; static size_t htcap;
static jmp_buf *XJ;
static long long MAXVALS = 0, MAXBYTES = 0; static int CAPHIT;     /* caps on stored values and on their memory */
static void *xr(void *p) { if (!p) { if (XJ) longjmp(*XJ, 1); fprintf(stderr, "sx.c: out of memory\n"); abort(); } return p; }

static uint32_t hash_rec(const uint8_t *r, size_t n) {
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 0; i < n; i++) { h ^= r[i]; h *= 1099511628211ull; }
    return (uint32_t)(h ^ (h >> 32));
}
static inline const uint8_t *rec(uint32_t id) { return ARENA + ROFF[id]; }
static void vs_reset(void) {
    nval = 0; arena_n = 0;
    if (!ARENA) { arena_cap = 1 << 22; ARENA = xr(malloc(arena_cap)); }
    if (!ROFF) { capv = 1 << 16; ROFF = xr(malloc(capv * 8)); RLEN = xr(malloc(capv * 4)); RHASH = xr(malloc(capv * 4)); WBASE = xr(malloc(capv * 2));
        WPRI = xr(malloc(capv * 2)); VOP = xr(malloc(capv * 2)); VARG = xr(malloc(capv * 4 * MAXK)); }
    if (HT && htcap > (1u << 22)) { free(HT); HT = NULL; }
    if (!HT) { htcap = 1 << 18; HT = xr(calloc(htcap, 4)); } else memset(HT, 0, htcap * 4);
}
static void grow_table(void) {
    size_t nc = htcap * 2; uint32_t *nt = xr(calloc(nc, 4));
    for (size_t i = 0; i < nval; i++) { size_t h = RHASH[i] & (nc - 1); while (nt[h]) h = (h + 1) & (nc - 1); nt[h] = (uint32_t)i + 1; }
    free(HT); HT = nt; htcap = nc;
}
/* the id of the value with this record, or -1; with add, adds it (returns its id, *isnew = 1) */
static long long vs_get(const uint8_t *r, size_t n, int add, int *isnew) {
    if (add && 2 * (nval + 1) > htcap) grow_table();
    uint32_t h = hash_rec(r, n);
    size_t s = h & (htcap - 1);
    while (HT[s]) {
        uint32_t id = HT[s] - 1;
        if (RHASH[id] == h && RLEN[id] == n && !memcmp(rec(id), r, n)) { if (isnew) *isnew = 0; return id; }
        s = (s + 1) & (htcap - 1);
    }
    if (!add) return -1;
    if (nval == capv) {
        capv *= 2;
        ROFF = xr(realloc(ROFF, capv * 8)); RLEN = xr(realloc(RLEN, capv * 4)); RHASH = xr(realloc(RHASH, capv * 4)); WBASE = xr(realloc(WBASE, capv * 2));
        WPRI = xr(realloc(WPRI, capv * 2)); VOP = xr(realloc(VOP, capv * 2)); VARG = xr(realloc(VARG, capv * 4 * MAXK));
    }
    while (arena_n + n > arena_cap) { arena_cap *= 2; ARENA = xr(realloc(ARENA, arena_cap)); }
    memcpy(ARENA + arena_n, r, n);
    ROFF[nval] = arena_n; RLEN[nval] = (uint32_t)n; RHASH[nval] = h; arena_n += n;
    HT[s] = (uint32_t)nval + 1;
    if (isnew) *isnew = 1;
    return (long long)nval++;
}
/* reads example after example from a record */
typedef struct { const uint16_t *p; int t; } cursor;
static inline void cur_init_rec(cursor *c, const uint8_t *r) { c->p = (const uint16_t *)r; c->t = *c->p++; }
static inline void cur_init(cursor *c, uint32_t id) { cur_init_rec(c, rec(id)); }
static inline void cur_next(cursor *c, arg *a) {
    a->t = c->t;
    if (c->t == TS) { a->n = *c->p++; a->s = c->p; c->p += a->n; }
    else a->i = (int16_t)*c->p++;
}

/* ----------------------------------------------------------------------------------------- the search */
static uint8_t *TGT; static size_t TGTN;       /* the target's record */
static int TGT_T;
static uint32_t *POOL[MAXB][3]; static size_t npool[MAXB][3], cappool[MAXB][3];
static int PERM[NOP];
static long long NEXEC, MAXEXEC; static double T0CPU, TLIM; static int STOP, FOUND; static uint32_t FOUND_ID;
static int CURB;
static uint16_t RBU[1 << 17];                  /* scratch record (16-bit units; holds MAXEX * MAXS safely) */
#define RB ((uint8_t *)RBU)
#ifndef SX_FREESTANDING
static inline double cpu(void) { return (double)clock() / CLOCKS_PER_SEC; }
#else
static inline double cpu(void) { return host_cpu_seconds(); }
#endif
static void pool_add(int b, int t, uint32_t id) {
    if (npool[b][t] == cappool[b][t]) { cappool[b][t] = cappool[b][t] ? 2 * cappool[b][t] : 256; POOL[b][t] = xr(realloc(POOL[b][t], cappool[b][t] * 4)); }
    POOL[b][t][npool[b][t]++] = id;
}

/* scorer */
static int NT = 0, *T_ROOT, *T_FEAT, *T_LEFT, *T_RIGHT, *T_LEAFOFF; static double *T_THR; static float *T_LEAF;
static int USE_MODEL; static double WPEN, ZREF; static int PMAX; static long long NSCORED;
void sx_set_model(int nt, const int *root, const int *leafoff, int nnode, const int *feat, const double *thr, const int *left, const int *right,
                  int nleaf, const float *leaf) {
#define CP(dst, src, n, T) do { free(dst); dst = xr(malloc(((n) ? (n) : 1) * sizeof(T))); memcpy(dst, src, (n) * sizeof(T)); } while (0)
    CP(T_ROOT, root, nt, int); CP(T_LEAFOFF, leafoff, nt, int); CP(T_FEAT, feat, nnode, int); CP(T_THR, thr, nnode, double);
    CP(T_LEFT, left, nnode, int); CP(T_RIGHT, right, nnode, int); CP(T_LEAF, leaf, nleaf, float);
#undef CP
    NT = nt;
}
static double score(const float *x) {
    double z = 0.0;
    for (int t = 0; t < NT; t++) {
        int node = T_ROOT[t];
        while (node >= 0) node = (double)x[T_FEAT[node]] <= T_THR[node] ? T_LEFT[node] : T_RIGHT[node];
        z += T_LEAF[T_LEAFOFF[t] + ~node];
    }
    return z;
}

/* features of a value against the target, each a share of the examples (so they do not depend on how many there
 * are): for a string value, against four slots (the target, and the target through Lower, Upper and Trim): equal,
 * prefix of, suffix of, inside, contains, same length, shorter, empty, share of its characters found in the slot,
 * common prefix over the slot's length (40); for an integer value: the target's length, a position in the
 * target, its text inside the target, not negative (4); for a boolean: share true, mixed (2); the type (3); the
 * operation that made it; its weight; its length over the target's; whether it is the same on every example. */
static ch SLOT[4][MAXEX][MAXS]; static int SLOTN[4][MAXEX]; static int SLOT_OK[4];
static uint64_t SLOTBITS[4][MAXEX][1024];          /* which characters each slot has, per example */
static int NFEAT = 53;
static void make_slots(void) {
    cursor c; cur_init_rec(&c, TGT);
    for (int e = 0; e < NFIT; e++) {
        arg a, o; ch buf[MAXS * 2];
        cur_next(&c, &a);
        int n = a.n; const ch *s = a.s;
        if (n >= MAXS) { for (int k = 0; k < 4; k++) SLOT_OK[k] = 0; n = MAXS - 1; }
        memcpy(SLOT[0][e], s, n * sizeof(ch)); SLOTN[0][e] = n;
        for (int k = 1; k < 4; k++) {
            int f = k == 1 ? 11 : (k == 2 ? 12 : 10);
            if (!ap1(f, &a, &o, buf)) { SLOT_OK[k] = 0; continue; }
            memcpy(SLOT[k][e], o.s, o.n * sizeof(ch)); SLOTN[k][e] = o.n;
        }
    }
    for (int k = 0; k < 4; k++) for (int e = 0; e < NFIT; e++) {
        memset(SLOTBITS[k][e], 0, sizeof SLOTBITS[k][e]);
        if (SLOT_OK[k]) for (int i = 0; i < SLOTN[k][e]; i++) { ch c = SLOT[k][e][i]; SLOTBITS[k][e][c >> 6] |= 1ull << (c & 63); }
    }
}
static void feats(uint32_t id, int f, int wbase, float *x) {
    memset(x, 0, NFT * sizeof(float));
    cursor c; cur_init(&c, id);
    int t = c.t;
    arg v[MAXEX];
    for (int e = 0; e < NEX; e++) cur_next(&c, &v[e]);
    float inv = 1.0f / NFIT;
    if (t == TS) {
        for (int k = 0; k < 4; k++) {
            if (!SLOT_OK[k]) continue;
            float *y = x + 10 * k;
            for (int e = 0; e < NFIT; e++) {
                const ch *s = SLOT[k][e]; int m = SLOTN[k][e], n = v[e].n; const ch *a = v[e].s;
                y[0] += (n == m && !memcmp(a, s, n * sizeof(ch))) * inv;
                y[1] += (n <= m && !memcmp(a, s, n * sizeof(ch))) * inv;
                y[2] += (n <= m && !memcmp(a, s + m - n, n * sizeof(ch))) * inv;
                y[3] += (find_from(s, m, a, n, 0) >= 0) * inv;
                y[4] += (find_from(a, n, s, m, 0) >= 0) * inv;
                y[5] += (n == m) * inv;
                y[6] += (n < m) * inv;
                y[7] += (n == 0) * inv;
                if (n) { int in = 0; for (int i = 0; i < n; i++) in += (int)(SLOTBITS[k][e][a[i] >> 6] >> (a[i] & 63) & 1); y[8] += (float)in / n * inv; }
                if (m) { int q = 0; while (q < n && q < m && a[q] == s[q]) q++; y[9] += (float)q / m * inv; }
            }
        }
    } else if (t == TI) {
        for (int e = 0; e < NFIT; e++) {
            int i = v[e].i, m = SLOTN[0][e];
            x[40] += (i == m) * inv;
            x[41] += (i >= 1 && i <= m) * inv;
            ch tb[12]; char tt[12]; int q = itos(tt, i); for (int k = 0; k < q; k++) tb[k] = (ch)tt[k];
            x[42] += (find_from(SLOT[0][e], m, tb, q, 0) >= 0) * inv;
            x[43] += (i >= 0) * inv;
        }
    } else {
        float tr = 0; for (int e = 0; e < NFIT; e++) tr += (v[e].i != 0) * inv;
        x[44] = tr; x[45] = tr > 0 && tr < 1;
    }
    x[46 + t] = 1;
    x[49] = (float)f;
    x[50] = (float)wbase;
    if (t == TS) { float r = 0; for (int e = 0; e < NFIT; e++) r += SLOTN[0][e] ? (float)v[e].n / SLOTN[0][e] : (float)v[e].n; x[51] = r * inv; }
    int same = 1;
    for (int e = 1; e < NFIT && same; e++) {
        if (t == TS) same = v[e].n == v[0].n && !memcmp(v[e].s, v[0].s, v[0].n * sizeof(ch));
        else same = v[e].i == v[0].i;
    }
    x[52] = same;
}


/* ---------------------------------------------------------------- inputs without outputs: shape of the outputs */
/* the shape of a string: runs of capitals, small letters, digits and spaces each one symbol, other characters
 * themselves; its 64-bit hash. A fit or a piece whose outputs on the unlabeled inputs have shapes not seen in its
 * outputs on the fitted examples pays a penalty (CONS_PEN for a whole output, PIECE_PEN for a piece), in weight units
 * times the share of unlabeled inputs that disagree, rounded up. */
static uint64_t shape(const ch *s, int n) {
    uint64_t h = 1469598103934665603ULL; int last = -1;
    for (int i = 0; i < n; i++) {
        ch x = s[i]; int k;
        if (x < 128) k = (x >= 'A' && x <= 'Z') ? 1 : (x >= 'a' && x <= 'z') ? 2 : (x >= '0' && x <= '9') ? 3 : (x == ' ' || x == '\t') ? 4 : 16 + x;
        else k = CCASED[x] ? (CUP[x] == x ? 1 : 2) : 16 + x;
        if (k <= 4 && k == last) continue;
        last = k; h ^= (uint64_t)k; h *= 1099511628211ULL;
    }
    return h ^ (uint64_t)(n == 0);
}
static uint64_t TSHAPE[MAXEX]; static int NTSHAPE;
static void target_shapes(void) {
    NTSHAPE = 0;
    if (TGT_T != TS) return;
    cursor c; cur_init_rec(&c, TGT);
    for (int e = 0; e < NFIT; e++) { arg a; cur_next(&c, &a); uint64_t h = shape(a.s, a.n); int k = 0; while (k < NTSHAPE && TSHAPE[k] != h) k++; if (k == NTSHAPE) TSHAPE[NTSHAPE++] = h; }
}
static int shape_pen(uint32_t id, int pen, const uint64_t *ts, int nts) {
    if (pen <= 0 || NFIT >= NEX) return 0;
    cursor c; cur_init(&c, id);
    if (c.t != TS) return 0;
    uint64_t own[MAXEX]; int nown = 0, bad = 0;
    for (int e = 0; e < NEX; e++) {
        arg a; cur_next(&c, &a); uint64_t h = shape(a.s, a.n);
        if (e < NFIT) { if (!ts) { int k = 0; while (k < nown && own[k] != h) k++; if (k == nown) own[nown++] = h; } continue; }
        const uint64_t *S = ts ? ts : own; int ns = ts ? nts : nown, k = 0;
        while (k < ns && S[k] != h) k++;
        bad += k == ns;
    }
    return (pen * bad + (NEX - NFIT) - 1) / (NEX - NFIT);
}
/* a fit not taken at once (it pays a penalty, or it is a split heavier than the bucket): the lightest so far */
static int CAND_W, CAND_SPLIT_N, CAND_B, PATIENCE; static uint32_t CAND_ID, CAND_SPLIT[64];
/* every improvement of the held fit, with its CPU time: what an anytime search would answer at any budget */
#define NHIST 64
static int CHN, CHW[NHIST], CCHNP[NHIST]; static double CHT[NHIST]; static uint32_t CHID[NHIST][64];
static void hist_add(void) {
    CAND_B = CURB;
    if (CHN >= NHIST) return;
    CHT[CHN] = cpu() - T0CPU; CHW[CHN] = CAND_W; CCHNP[CHN] = CAND_SPLIT_N;
    if (CAND_SPLIT_N) memcpy(CHID[CHN], CAND_SPLIT, CAND_SPLIT_N * sizeof(uint32_t)); else CHID[CHN][0] = CAND_ID;
    CHN++;
}
/* top-K behaviorally distinct fits (TOPK == 1 keeps study 30/31 exact single-fit behavior) */
#define MAXFITS 32
typedef struct { int w, np; uint32_t ids[64]; uint64_t bh; size_t blen, bcap; uint8_t *brec; } Fit;
static int TOPK = 1, NFITS = 0, FITS_B = 0;
static Fit FITS[MAXFITS];
static uint16_t FBU[1 << 17];
static uint64_t hash64_rec(const uint8_t *r, size_t n) {
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 0; i < n; i++) { h ^= r[i]; h *= 1099511628211ull; }
    return h;
}
static int fit_same_ids(const Fit *f, int np, const uint32_t *ids) {
    if (f->np != np) return 0;
    int m = np ? np : 1;
    for (int i = 0; i < m; i++) if (f->ids[i] != ids[i]) return 0;
    return 1;
}
static const uint8_t *fit_behavior(int np, const uint32_t *ids, size_t *out_n) {
    if (!np) { *out_n = RLEN[ids[0]]; return rec(ids[0]); }
    size_t u = 0;
    FBU[u++] = TS;
    cursor pcs[64];
    for (int i = 0; i < np; i++) cur_init(&pcs[i], ids[i]);
    for (int e = 0; e < NEX; e++) {
        size_t lpos = u++;
        size_t tot = 0;
        for (int i = 0; i < np; i++) {
            arg a = {0}; cur_next(&pcs[i], &a);
            if (u + (size_t)a.n >= (1u << 17)) return NULL;
            if (a.n) { memcpy(FBU + u, a.s, (size_t)a.n * sizeof(ch)); u += (size_t)a.n; tot += (size_t)a.n; }
        }
        FBU[lpos] = (uint16_t)tot;
    }
    *out_n = 2 * u;
    return (const uint8_t *)FBU;
}
static int fit_add(int w, int np, const uint32_t *ids) {
    int use_beh = NFIT < NEX;
    const uint8_t *src = NULL; size_t bn = 0; uint64_t bh = 0;
    if (use_beh) {
        src = fit_behavior(np, ids, &bn);
        if (!src) return 0;
        bh = hash64_rec(src, bn);
    }
    int dup = -1;
    for (int i = 0; i < NFITS; i++) {
        if (use_beh) {
            if (FITS[i].bh == bh && FITS[i].blen == bn && !memcmp(FITS[i].brec, src, bn)) { dup = i; break; }
        } else if (fit_same_ids(&FITS[i], np, ids)) { dup = i; break; }
    }
    int slot;
    if (dup >= 0) {
        if (w >= FITS[dup].w) return 0;
        slot = dup;
        FITS[slot].w = w; FITS[slot].np = np;
        memcpy(FITS[slot].ids, ids, (size_t)(np ? np : 1) * sizeof(uint32_t));
    } else {
        if (NFITS < TOPK) slot = NFITS++;
        else if (w < FITS[TOPK - 1].w) slot = TOPK - 1;
        else return 0;
        FITS[slot].w = w; FITS[slot].np = np;
        memcpy(FITS[slot].ids, ids, (size_t)(np ? np : 1) * sizeof(uint32_t));
        FITS[slot].bh = bh; FITS[slot].blen = bn;
        if (use_beh) {
            if (bn > FITS[slot].bcap) {
                size_t nc = FITS[slot].bcap ? FITS[slot].bcap : 256;
                while (nc < bn) nc *= 2;
                FITS[slot].brec = (uint8_t *)xr(realloc(FITS[slot].brec, nc));
                FITS[slot].bcap = nc;
            }
            memcpy(FITS[slot].brec, src, bn);
        }
    }
    while (slot > 0 && FITS[slot].w < FITS[slot - 1].w) {
        Fit tmp = FITS[slot - 1]; FITS[slot - 1] = FITS[slot]; FITS[slot] = tmp;
        slot--;
    }
    FITS_B = CURB;
    return 1;
}
static int fits_target(const uint8_t *r, size_t n) {
    if (NFIT == NEX) return n == TGTN && !memcmp(r, TGT, n);
    return n > TGTN && !memcmp(r, TGT, TGTN);
}

/* trace (training data): features and labels of new values, positive when equal to a given record */
static int TRACE, TN, TCAP, TCAPNEG, TSTRIDE, TNNEG, TSEEN, NPOS;
static float *TX; static int8_t *TY; static uint8_t **POSR; static size_t *POSN;

static int try_value(int f, const uint32_t *args, int nargs) {
    NEXEC++;
    if (MAXEXEC > 0 && NEXEC >= MAXEXEC) { STOP = 1; return -1; }
    if (TLIM > 0 && (NEXEC & 1023) == 0 && cpu() - T0CPU >= TLIM) { STOP = 1; return -1; }
    cursor cs[MAXK];
    for (int k = 0; k < nargs; k++) cur_init(&cs[k], args[k]);
    size_t u = 0;
    RBU[u++] = (uint16_t)RET[f];
    static ch buf[MAXS * 2];
    for (int e = 0; e < NEX; e++) {
        arg a[MAXK], o;
        for (int k = 0; k < nargs; k++) cur_next(&cs[k], &a[k]);
        if (!ap1(f, a, &o, buf)) return 0;
        if (o.t == TS) { RBU[u++] = (uint16_t)o.n; memcpy(RBU + u, o.s, o.n * sizeof(ch)); u += o.n; }
        else RBU[u++] = (uint16_t)(int16_t)o.i;
    }
    size_t n = 2 * u;
    if (MAXVALS && (long long)nval >= MAXVALS) { CAPHIT = 1; STOP = 1; return -1; }
    /* memory: the records, plus about 64 bytes a value for the index, hash table, weights, derivations and buckets */
    if (MAXBYTES && (long long)(arena_n + n) + 64LL * (long long)(nval + 1) > MAXBYTES) { CAPHIT = 2; STOP = 1; return -1; }
    int isnew;
    long long id = vs_get(RB, n, 1, &isnew);
    if (!isnew) return 0;
    VOP[id] = (int16_t)f;
    for (int k = 0; k < MAXK; k++) VARG[id * MAXK + k] = k < nargs ? args[k] : 0;
    int base = OPW[f]; for (int k = 0; k < nargs; k++) base += WBASE[args[k]];
    if (base > 60000) base = 60000;
    WBASE[id] = (uint16_t)base;
    if (fits_target(RB, n)) {
        int p = shape_pen((uint32_t)id, CONS_PEN, TSHAPE, NTSHAPE);
        if (TOPK > 1) {
            uint32_t uid = (uint32_t)id;
            fit_add(base + p, 0, &uid);
        } else {
            if (!p) { FOUND = 1; FOUND_ID = (uint32_t)id; return 1; }
            if (!CAND_W || base + p < CAND_W) { CAND_W = base + p; CAND_ID = (uint32_t)id; CAND_SPLIT_N = 0; hist_add(); }
        }
    }
    int pen = 0;
    if (USE_MODEL || TRACE) {
        float x[NFT];
        feats((uint32_t)id, f, base, x);
        if (USE_MODEL) { double z = score(x); NSCORED++; double p = WPEN * (ZREF - z); pen = p <= 0 ? 0 : (p >= PMAX ? PMAX : (int)(p + 0.5)); }
        if (TRACE) {
            int pos = 0;
            for (int k = 0; k < NPOS && !pos; k++) pos = POSN[k] == n && !memcmp(POSR[k], RB, n);
            int keep = pos || (TNNEG < TCAPNEG && (TSEEN++ % TSTRIDE) == 0);
            if (keep && TN < TCAP) { memcpy(TX + (size_t)TN * NFEAT, x, NFEAT * sizeof(float)); TY[TN++] = (int8_t)pos; if (!pos) TNNEG++; }
        }
    }
    int pr = base + pen;
    if (pr < CURB) pr = CURB;
    WPRI[id] = (uint16_t)(pr < MAXB ? pr : MAXB - 1);
    if (pr < MAXB) pool_add(pr, RET[f], (uint32_t)id);
    return 0;
}

/* CrossBeam's generate_partitions(n, k) order: dividers by combinations_with_replacement(range(n + 1), k - 1) */
static int bucket(int B) {
    for (int pi = 0; pi < NOP; pi++) {
        int f = PERM[pi], k = ARITY[f];
        if (OPW[f] <= 0) continue;
        int rem = B - OPW[f] - k;                    /* the arguments' priorities minus 1 each, summing to rem */
        if (rem < 0) continue;
        int dv[MAXK + 1];
        for (int i = 0; i < k - 1; i++) dv[i] = 0;
        for (;;) {
            int w[MAXK], prev = 0;
            for (int i = 0; i < k; i++) { int nx = i < k - 1 ? dv[i] : rem; w[i] = nx - prev + 1; prev = nx; }
            /* the product of the pools, first argument outermost */
            size_t idx[MAXK] = {0};
            int ok = 1;
            for (int i = 0; i < k; i++) if (w[i] >= MAXB || npool[w[i]][ARGT[f][i]] == 0) ok = 0;
            while (ok) {
                uint32_t args[MAXK];
                for (int i = 0; i < k; i++) args[i] = POOL[w[i]][ARGT[f][i]][idx[i]];
                int q = try_value(f, args, k);
                if (q) return q;
                int i = k - 1;
                while (i >= 0) { if (++idx[i] < npool[w[i]][ARGT[f][i]]) break; idx[i] = 0; i--; }
                if (i < 0) break;
            }
            /* next combination with replacement of k - 1 dividers from 0..rem */
            if (k == 1) break;
            int i = k - 2;
            while (i >= 0 && dv[i] == rem) i--;
            if (i < 0) break;
            dv[i]++;
            for (int j = i + 1; j < k - 1; j++) dv[j] = dv[i];
        }
    }
    return 0;
}

/* a task: nin inputs and the target as records (built by Python with sx_record helpers), constants likewise.
 * vals: the records of the constants (first) and inputs, back to back; vlen: their lengths; nconst, nin.
 * out: [0] found (1) or not, [1] candidates run, [2] values stored, [3] stopped, [4] last bucket, [5] found id,
 * [6] values scored, [7] trace rows, [8] error (1: out of memory, 2: bad arguments), [9] values made by the start,
 * [10] a cap stopped the search (1: values, 2: memory), [11] pieces of a split program (0: none), [12] its weight */

/* ---------------------------------------------------------------------------- splitting the target into pieces */
/* A top-down step over the bottom-up store (as in Duet, Lee 2021, and FlashFill's concatenation): after each bucket,
 * the values that are a substring of the target on every example (empty allowed, not all empty) are the pieces;
 * a lightest sequence of pieces that tiles the target on every example, found by Dijkstra over the vector of
 * positions, is the program Concatenate(p1, Concatenate(p2, ...)), weighing the pieces plus one Concatenate each
 * join. Off by default (study 30 ran without it). */
static int SPLIT_ON, SPLIT_MINB = 3, SPLIT_MAXP = 8, SPLIT_MAXW = 60, SPLIT_MAXS = 200000;
static uint32_t *SU; static int *SUPEN; static size_t SUN, SUCAP, SU_SCANNED;
static int SPLIT_N, SPLIT_W; static uint32_t SPLIT_IDS[64];
typedef struct { int w, parent, np; uint32_t piece; } SState;
static SState *SS; static uint16_t *SPOS; static size_t SSN, SSCAP;
static int32_t *SH; static size_t SHCAP;
static int32_t *SQ[64 + 1]; static size_t SQN[64 + 1], SQCAP[64 + 1];

static int sub_at(const ch *s, int n, const ch *t, int m) {     /* the first place s occurs in t, or -1 */
    if (n == 0) return 0;
    for (int i = 0; i + n <= m; i++) if (t[i] == s[0] && !memcmp(t + i, s, n * sizeof(ch))) return i;
    return -1;
}
static void split_scan(const arg *tv) {
    for (size_t id = SU_SCANNED; id < nval; id++) {
        cursor c; cur_init(&c, (uint32_t)id);
        if (c.t != TS) continue;
        int ok = 1, nonempty = 0, whole = 1;
        for (int e = 0; e < NFIT && ok; e++) {
            arg a; cur_next(&c, &a);
            if (a.n > tv[e].n || sub_at(a.s, a.n, tv[e].s, tv[e].n) < 0) ok = 0;
            nonempty += a.n > 0; whole &= a.n == tv[e].n;
        }
        if (!ok || !nonempty || whole) continue;
        if (SUN == SUCAP) { SUCAP = SUCAP ? 2 * SUCAP : 1024; SU = (uint32_t *)xr(realloc(SU, SUCAP * 4)); SUPEN = (int *)xr(realloc(SUPEN, SUCAP * sizeof(int))); }
        SUPEN[SUN] = shape_pen((uint32_t)id, PIECE_PEN, NULL, 0);
        SU[SUN++] = (uint32_t)id;
    }
    SU_SCANNED = nval;
}
static uint64_t pos_hash(const uint16_t *p) { uint64_t h = 1469598103934665603ULL; for (int e = 0; e < NFIT; e++) { h ^= p[e]; h *= 1099511628211ULL; } return h; }
static int32_t state_find(const uint16_t *p) {
    for (size_t i = pos_hash(p) & (SHCAP - 1);; i = (i + 1) & (SHCAP - 1)) {
        int32_t s = SH[i];
        if (s < 0 || !memcmp(SPOS + (size_t)s * NFIT, p, NFIT * 2)) return s < 0 ? -1 - (int32_t)i : s;
    }
}
static void sq_push(int w, int32_t s) {
    if (SQN[w] == SQCAP[w]) { SQCAP[w] = SQCAP[w] ? 2 * SQCAP[w] : 256; SQ[w] = (int32_t *)xr(realloc(SQ[w], SQCAP[w] * 4)); }
    SQ[w][SQN[w]++] = s;
}

/* the output-shape penalty of the split program's outputs on the unlabeled inputs */
static int split_final_pen_ids(int np, const uint32_t *ids) {
    if (CONS_PEN <= 0 || NFIT >= NEX) return 0;
    int bad = 0;
    static ch buf[MAXS * 64];
    for (int e = NFIT; e < NEX; e++) {
        int n = 0;
        for (int i = 0; i < np; i++) {
            cursor c; cur_init(&c, ids[i]); arg a = {0};
            for (int k = 0; k <= e; k++) cur_next(&c, &a);
            if (n + a.n <= (int)(sizeof buf / sizeof buf[0])) { memcpy(buf + n, a.s, a.n * sizeof(ch)); n += a.n; }
        }
        uint64_t h = shape(buf, n);
        int k = 0; while (k < NTSHAPE && TSHAPE[k] != h) k++;
        bad += k == NTSHAPE;
    }
    return (CONS_PEN * bad + (NEX - NFIT) - 1) / (NEX - NFIT);
}
static int split_final_pen(void) { return split_final_pen_ids(SPLIT_N, SPLIT_IDS); }
static int split_search_once(const arg *tv, const uint8_t *banned) {
    int maxw = SPLIT_MAXW < 64 ? SPLIT_MAXW : 64;
    SSN = 0;
    if (SHCAP < 2 * (size_t)SPLIT_MAXS) { SHCAP = 1; while (SHCAP < 2 * (size_t)SPLIT_MAXS) SHCAP <<= 1; free(SH); SH = (int32_t *)xr(malloc(SHCAP * 4)); }
    for (size_t i = 0; i < SHCAP; i++) SH[i] = -1;
    if (SSCAP < (size_t)SPLIT_MAXS) { SSCAP = SPLIT_MAXS; free(SS); free(SPOS); SS = (SState *)xr(malloc(SSCAP * sizeof(SState))); SPOS = (uint16_t *)xr(malloc(SSCAP * MAXEX * 2)); }
    for (int w = 0; w <= maxw; w++) SQN[w] = 0;
    uint16_t p0[MAXEX]; memset(p0, 0, sizeof p0);
    int32_t h = state_find(p0); SH[-1 - h] = 0;
    memcpy(SPOS, p0, NFIT * 2); SS[0] = (SState){0, -1, 0, 0}; SSN = 1; sq_push(0, 0);
    for (int w = 0; w <= maxw; w++) {
        for (size_t qi = 0; qi < SQN[w]; qi++) {
            int32_t s = SQ[w][qi];
            if (SS[s].w != w) continue;                                  /* a lighter way here was found later */
            const uint16_t *ps = SPOS + (size_t)s * NFIT;
            int goal = 1; for (int e = 0; e < NFIT; e++) goal &= ps[e] == tv[e].n;
            if (goal) {
                int n = SS[s].np; SPLIT_N = n; SPLIT_W = w;
                for (int32_t k = s; k > 0; k = SS[k].parent) SPLIT_IDS[--n] = SS[k].piece;
                SPLIT_W += split_final_pen();
                return 1;
            }
            if (SS[s].np >= SPLIT_MAXP) continue;
            if (TLIM > 0 && cpu() - T0CPU >= TLIM) { STOP = 1; return 0; }
            for (size_t ui = 0; ui < SUN; ui++) {
                if (banned && banned[ui]) continue;
                uint32_t u = SU[ui];
                int nw = w + WBASE[u] + SUPEN[ui] + (SS[s].np > 0 ? OPW[1] : 0);
                if (nw > maxw) continue;
                cursor c; cur_init(&c, u);
                uint16_t np[MAXEX]; int ok = 1, adv = 0;
                for (int e = 0; e < NFIT; e++) {
                    arg a = {0}; cur_next(&c, &a);
                    if (ps[e] + a.n > tv[e].n || (a.n && memcmp(tv[e].s + ps[e], a.s, a.n * sizeof(ch)))) { ok = 0; break; }
                    np[e] = (uint16_t)(ps[e] + a.n); adv |= a.n > 0;
                }
                if (!ok || !adv) continue;
                int32_t t = state_find(np);
                if (t >= 0) {
                    if (SS[t].w <= nw) continue;
                    SS[t] = (SState){nw, s, SS[s].np + 1, u}; sq_push(nw, t); continue;
                }
                if (SSN >= SSCAP) continue;                              /* out of room: this path is not followed */
                t = (int32_t)SSN++; SH[-1 - state_find(np)] = t;
                memcpy(SPOS + (size_t)t * NFIT, np, NFIT * 2);
                SS[t] = (SState){nw, s, SS[s].np + 1, u}; sq_push(nw, t);
            }
        }
    }
    return 0;
}
static int piece_same_train(uint32_t a_id, uint32_t b_id) {
    cursor ca, cb; cur_init(&ca, a_id); cur_init(&cb, b_id);
    for (int e = 0; e < NFIT; e++) {
        arg aa = {0}, ab = {0}; cur_next(&ca, &aa); cur_next(&cb, &ab);
        if (aa.n != ab.n || (aa.n && memcmp(aa.s, ab.s, (size_t)aa.n * sizeof(ch)))) return 0;
    }
    return 1;
}
static uint8_t *SBAN; static size_t SBANCAP;
static void split_add_subs(int np, const uint32_t *base_ids) {
    int base_w_nopen = (np > 1 ? (np - 1) * OPW[1] : 0);
    int p_cost[64];
    for (int i = 0; i < np; i++) {
        int c = WBASE[base_ids[i]] + shape_pen(base_ids[i], PIECE_PEN, NULL, 0);
        p_cost[i] = c; base_w_nopen += c;
    }
    /* collect up to 8 lightest alternative pieces per position that agree on all NFIT training rows */
    uint32_t alts[64][8]; int altc[64][8]; int nalts[64];
    for (int i = 0; i < np; i++) nalts[i] = 0;
    for (size_t ui = 0; ui < SUN; ui++) {
        uint32_t u = SU[ui];
        int cw = WBASE[u] + SUPEN[ui];
        for (int i = 0; i < np; i++) {
            if (u == base_ids[i] || !piece_same_train(u, base_ids[i])) continue;
            int m = nalts[i];
            if (m < 8) { alts[i][m] = u; altc[i][m] = cw; nalts[i] = ++m; }
            else if (cw < altc[i][7]) { alts[i][7] = u; altc[i][7] = cw; }
            else continue;
            int k = m - 1;
            while (k > 0 && altc[i][k] < altc[i][k - 1]) {
                uint32_t tu = alts[i][k - 1]; alts[i][k - 1] = alts[i][k]; alts[i][k] = tu;
                int tc = altc[i][k - 1]; altc[i][k - 1] = altc[i][k]; altc[i][k] = tc;
                k--;
            }
        }
    }
    uint32_t cand[64];
    memcpy(cand, base_ids, (size_t)np * sizeof(uint32_t));
    for (int i = 0; i < np; i++) {
        for (int j = 0; j < nalts[i]; j++) {
            cand[i] = alts[i][j];
            int w = base_w_nopen - p_cost[i] + altc[i][j] + split_final_pen_ids(np, cand);
            fit_add(w, np, cand);
        }
        cand[i] = base_ids[i];
    }
    /* pairwise substitutions across 2 positions (captures multi-part date/time views like MM/DD) */
    int pairs_tried = 0;
    for (int i = 0; i < np && pairs_tried < 64; i++) {
        if (!nalts[i]) continue;
        for (int j = i + 1; j < np && pairs_tried < 64; j++) {
            if (!nalts[j]) continue;
            for (int a = 0; a < nalts[i] && a < 4 && pairs_tried < 64; a++) {
                cand[i] = alts[i][a];
                for (int b = 0; b < nalts[j] && b < 4 && pairs_tried < 64; b++) {
                    cand[j] = alts[j][b];
                    int w = base_w_nopen - p_cost[i] - p_cost[j] + altc[i][a] + altc[j][b] + split_final_pen_ids(np, cand);
                    fit_add(w, np, cand);
                    pairs_tried++;
                }
            }
            cand[j] = base_ids[j];
        }
        cand[i] = base_ids[i];
    }
}
static int split_search(void) {
    if (!SPLIT_ON || TGT_T != TS || OPW[1] <= 0) return 0;
    cursor tc; arg tv[MAXEX]; cur_init_rec(&tc, TGT); for (int e = 0; e < NFIT; e++) cur_next(&tc, &tv[e]);
    split_scan(tv);
    if (!SUN) return 0;
    return split_search_once(tv, NULL);
}
static void split_search_topk(void) {
    if (!SPLIT_ON || TGT_T != TS || OPW[1] <= 0) return;
    cursor tc; arg tv[MAXEX]; cur_init_rec(&tc, TGT); for (int e = 0; e < NFIT; e++) cur_next(&tc, &tv[e]);
    split_scan(tv);
    if (!SUN) return;
    if (!split_search_once(tv, NULL)) return;
    int base_n = SPLIT_N; uint32_t base_ids[64];
    memcpy(base_ids, SPLIT_IDS, (size_t)base_n * sizeof(uint32_t));
    fit_add(SPLIT_W, base_n, base_ids);
    split_add_subs(base_n, base_ids);
    if (SUN > SBANCAP) { SBANCAP = SUN * 2; SBAN = (uint8_t *)xr(realloc(SBAN, SBANCAP)); }
    int lim = base_n < TOPK ? base_n : TOPK;
    for (int pos = 0; pos < lim && !STOP; pos++) {
        if (TLIM > 0 && cpu() - T0CPU >= TLIM) { STOP = 1; break; }
        memset(SBAN, 0, SUN);
        for (size_t ui = 0; ui < SUN; ui++) if (piece_same_train(SU[ui], base_ids[pos])) SBAN[ui] = 1;
        if (split_search_once(tv, SBAN)) {
            int alt_n = SPLIT_N; uint32_t alt_ids[64];
            memcpy(alt_ids, SPLIT_IDS, (size_t)alt_n * sizeof(uint32_t));
            fit_add(SPLIT_W, alt_n, alt_ids);
            split_add_subs(alt_n, alt_ids);
        }
    }
}

int sx_search(int nex, int nvals, const uint8_t *vals, const int *vlen, const uint8_t *tgt, int tgtn, const int *perm,
              int use_model, double wpen, double zref, int pmax, long long max_exec, double time_limit, int maxb,
              int npos, const uint8_t *posr, const int *posn, float *tx, int8_t *ty, int tcap, int tcapneg, int tstride,
              long long *out, double *cpu_out) {
    memset(out, 0, 16 * sizeof(long long)); *cpu_out = 0;
    if (nex < 1 || nex > MAXEX || nvals < 0 || maxb < 2 || maxb > MAXB) { out[8] = 2; return -3; }
    jmp_buf jb;
    if (setjmp(jb)) { XJ = NULL; out[8] = 1; return -2; }
    XJ = &jb;
    NEX = nex; NFIT = NFIT_SET > 0 && NFIT_SET < nex ? NFIT_SET : nex; CAND_W = 0; CAND_SPLIT_N = 0; CHN = 0;
    NFITS = 0; FITS_B = 0;
    T0CPU = cpu(); TLIM = time_limit; MAXEXEC = max_exec; NEXEC = 0; STOP = 0; FOUND = 0; NSCORED = 0; CAPHIT = 0;
    USE_MODEL = use_model && NT > 0; WPEN = wpen; ZREF = zref; PMAX = pmax;
    for (int i = 0; i < NOP; i++) PERM[i] = perm ? perm[i] : i;
    vs_reset();
    for (int b = 0; b < MAXB; b++) npool[b][0] = npool[b][1] = npool[b][2] = 0;
    free(TGT); TGT = xr(malloc(tgtn)); memcpy(TGT, tgt, tgtn); TGTN = (size_t)tgtn; TGT_T = ((const uint16_t *)tgt)[0];
    for (int k = 0; k < 4; k++) SLOT_OK[k] = TGT_T == TS;
    if (TGT_T == TS) make_slots();
    target_shapes();
    TRACE = tcap > 0; TN = TNNEG = TSEEN = 0; TCAP = tcap; TCAPNEG = tcapneg; TSTRIDE = tstride > 0 ? tstride : 1; TX = tx; TY = ty; NPOS = npos;
    if (TRACE) {
        free(POSR); free(POSN); POSR = xr(malloc((npos ? npos : 1) * sizeof(uint8_t *))); POSN = xr(malloc((npos ? npos : 1) * sizeof(size_t)));
        size_t o = 0; for (int k = 0; k < npos; k++) { POSR[k] = (uint8_t *)posr + o; POSN[k] = (size_t)posn[k]; o += posn[k]; }
    }
    CURB = 1;
    size_t o = 0;
    int r = 0;
    for (int k = 0; k < nvals; k++) {                /* constants and inputs, weight 1 */
        int isnew;
        long long id = vs_get(vals + o, vlen[k], 1, &isnew);
        o += vlen[k];
        if (!isnew) continue;
        int lw = k < NLEAFW && LEAFW[k] > 0 ? LEAFW[k] : 1;
        VOP[id] = (int16_t)(-1 - k); WBASE[id] = (uint16_t)lw; WPRI[id] = (uint16_t)(lw < MAXB ? lw : MAXB - 1);
        if (lw < MAXB) pool_add(lw, ((const uint16_t *)(vals + o - vlen[k]))[0], (uint32_t)id);
        if (fits_target(rec((uint32_t)id), (size_t)vlen[k])) {
            int p = shape_pen((uint32_t)id, CONS_PEN, TSHAPE, NTSHAPE);
            if (TOPK > 1) {
                uint32_t uid = (uint32_t)id;
                fit_add(lw + p, 0, &uid);
            } else if (!p) {
                if (!FOUND || lw < WBASE[FOUND_ID]) { FOUND = 1; FOUND_ID = (uint32_t)id; r = 1; }
            } else if (!CAND_W || lw + p < CAND_W) {
                CAND_W = lw + p; CAND_ID = (uint32_t)id; CAND_SPLIT_N = 0; hist_add();
            }
        }
    }
    out[9] = (long long)nval;
    int B = 1;
    SUN = 0; SU_SCANNED = 0; SPLIT_N = 0;
    if (TOPK <= 1) {
        if (!r) for (B = 2; B < maxb; B++) {
            CURB = B; r = bucket(B);
            if (r > 0) {                                     /* a fit with no penalty: a lighter held fit wins */
                if (CAND_W && CAND_W < WBASE[FOUND_ID]) FOUND = 0; else break;
            }
            if (!STOP && SPLIT_ON && B >= SPLIT_MINB && split_search() && (!CAND_W || SPLIT_W < CAND_W)) {
                CAND_W = SPLIT_W; CAND_SPLIT_N = SPLIT_N; memcpy(CAND_SPLIT, SPLIT_IDS, SPLIT_N * sizeof(uint32_t)); hist_add();
            }
            /* every lighter program has been seen, or time is up, or PATIENCE buckets passed without a lighter fit */
            if (CAND_W && (CAND_W <= B || r > 0 || STOP || (PATIENCE > 0 && B - CAND_B >= PATIENCE))) break;
            if (STOP) break;
        }
        if (!FOUND && CAND_W) {                              /* the held fit: a whole value or a split */
            FOUND = 1; r = 1;
            if (CAND_SPLIT_N) { SPLIT_N = CAND_SPLIT_N; SPLIT_W = CAND_W; memcpy(SPLIT_IDS, CAND_SPLIT, SPLIT_N * sizeof(uint32_t)); FOUND_ID = SPLIT_IDS[0]; }
            else { SPLIT_N = 0; FOUND_ID = CAND_ID; }
        } else if (FOUND) SPLIT_N = 0;
        if (FOUND) {
            if (SPLIT_N) fit_add(SPLIT_W, SPLIT_N, SPLIT_IDS);
            else fit_add(WBASE[FOUND_ID], 0, &FOUND_ID);
        }
    } else {
        for (B = 2; B < maxb; B++) {
            CURB = B; bucket(B);
            if (!STOP && SPLIT_ON && B >= SPLIT_MINB) split_search_topk();
            if (STOP) break;
            if (NFITS >= TOPK && (FITS[TOPK - 1].w <= B || (PATIENCE > 0 && B - FITS_B >= PATIENCE))) break;
            if (NFITS > 0 && PATIENCE > 0 && B - FITS_B >= PATIENCE + 3) break;
        }
        if (NFITS > 0) {
            FOUND = 1; r = 1;
            if (FITS[0].np) { SPLIT_N = FITS[0].np; SPLIT_W = FITS[0].w; memcpy(SPLIT_IDS, FITS[0].ids, (size_t)SPLIT_N * sizeof(uint32_t)); FOUND_ID = SPLIT_IDS[0]; }
            else { SPLIT_N = 0; FOUND_ID = FITS[0].ids[0]; }
        }
    }
    out[0] = FOUND; out[1] = NEXEC; out[2] = (long long)nval; out[3] = STOP; out[4] = B; out[5] = FOUND ? (long long)FOUND_ID : -1; out[6] = NSCORED; out[7] = TN; out[10] = CAPHIT; out[11] = SPLIT_N; out[12] = SPLIT_W;
    *cpu_out = cpu() - T0CPU;
    XJ = NULL;
    return FOUND;
}

/* reading the store after a search: a value's derivation (operation, or -1 - k for the k-th constant or input),
 * its arguments, weight and record */
int sx_nval(void) { return (int)nval; }
int sx_value(int id, int *op, int *args, int *weight, uint8_t *recbuf, int cap) {
    if (id < 0 || (size_t)id >= nval) return -1;
    *op = VOP[id]; for (int k = 0; k < MAXK; k++) args[k] = (int)VARG[id * MAXK + k]; *weight = WBASE[id];
    int n = (int)RLEN[id]; if (n > cap) return -n;
    memcpy(recbuf, rec(id), n);
    return n;
}
int sx_nfeat(void) { return NFEAT; }
void sx_set_max_values(long long n) { MAXVALS = n > 0 ? n : 0; }
void sx_set_max_bytes(long long n) { MAXBYTES = n > 0 ? n : 0; }
int sx_maxs(void) { return MAXSL; }
/* the filter: strings shorter than n, integers within +-(n - 1); 2 .. 2048 (BUSTLE: 100) */
int sx_set_max_len(int n) { if (n < 2 || n > MAXS) return -1; MAXSL = n; return 0; }

/* one operation on one example's arguments, each given as a one-example record; the result record's length in
 * bytes, or 0 on an error or a value that fails the filter (for the checks against bustle.py) */
int sx_apply(int f, const uint8_t *a0, const uint8_t *a1, const uint8_t *a2, const uint8_t *a3, uint8_t *outrec) {
    const uint8_t *ar[MAXK] = {a0, a1, a2, a3};
    arg a[MAXK], o; ch buf[MAXS * 2];
    for (int k = 0; k < ARITY[f]; k++) { cursor c; cur_init_rec(&c, ar[k]); if (c.t != ARGT[f][k]) return 0; cur_next(&c, &a[k]); }
    if (!ap1(f, a, &o, buf)) return 0;
    uint16_t *u = (uint16_t *)outrec; size_t n = 0;
    u[n++] = (uint16_t)o.t;
    if (o.t == TS) { u[n++] = (uint16_t)o.n; memcpy(u + n, o.s, o.n * sizeof(ch)); n += o.n; } else u[n++] = (uint16_t)(int16_t)o.i;
    return (int)(2 * n);
}
const char *sx_opname(int f) { return f >= 0 && f < NOP ? OPNAME[f] : ""; }

/* the stored values of type t and weight wmin..wmax that differ between examples (for making training tasks):
 * ids and weights, at most cap; returns how many */
int sx_candidates(int t, int wmin, int wmax, int *ids, int *weights, int cap) {
    int m = 0;
    for (size_t id = 0; id < nval && m < cap; id++) {
        if (VOP[id] < 0 || WBASE[id] < wmin || WBASE[id] > wmax) continue;
        cursor c; cur_init(&c, (uint32_t)id);
        if (c.t != t) continue;
        arg first, a; cur_next(&c, &first);
        int differ = 0;
        for (int e = 1; e < NEX && !differ; e++) {
            cur_next(&c, &a);
            differ = t == TS ? (a.n != first.n || memcmp(a.s, first.s, a.n * sizeof(ch))) : a.i != first.i;
        }
        if (differ) { ids[m] = (int)id; weights[m] = WBASE[id]; m++; }
    }
    return m;
}

/* ---------------------------------------------------------------------------------- hooks for outside proposers */
/* w[f] for the 22 operations: 1 is CrossBeam's weight, larger is later, 0 or less leaves the operation out; NULL
 * restores 1 for all */
void sx_set_op_weights(const int *w) { for (int f = 0; f < NOP; f++) OPW[f] = w ? w[f] : 1; }
/* weights of the leaf values in the order they are passed (constants, then inputs, then any seeded values); n = 0
 * restores 1 for all */
void sx_set_leaf_weights(int n, const int *w) {
    free(LEAFW); LEAFW = NULL; NLEAFW = 0;
    if (n > 0 && w) { LEAFW = (int *)malloc(n * sizeof(int)); if (!LEAFW) return; memcpy(LEAFW, w, n * sizeof(int)); NLEAFW = n; }
}

/* If built from partial fits, after a search: among the stored values, the lightest If(c, a, b) where the boolean
 * c is true on the examples where a equals the target and false where b does (CrossBeam's If, op 18). Uses the
 * store as the last search left it; at most 16 examples. Returns the weight (0: none) and the three ids. */
int sx_unify(int *cond, int *then_, int *else_) {
    if (NFIT > 16 || TGT_T != TS || OPW[18] <= 0) return 0;
    int M = 1 << NFIT; uint32_t full = (uint32_t)M - 1;
    int32_t *bmatch = (int32_t *)malloc((size_t)M * 4), *bsup = (int32_t *)malloc((size_t)M * 4), *bbool = (int32_t *)malloc((size_t)M * 4);
    if (!bmatch || !bsup || !bbool) { free(bmatch); free(bsup); free(bbool); return 0; }
    for (int m = 0; m < M; m++) bmatch[m] = bbool[m] = -1;
    cursor tc; arg tv[MAXEX]; cur_init_rec(&tc, TGT); for (int e = 0; e < NFIT; e++) cur_next(&tc, &tv[e]);
    for (size_t id = 0; id < nval; id++) {
        cursor c; cur_init(&c, (uint32_t)id);
        uint32_t m = 0;
        if (c.t == TS) {
            for (int e = 0; e < NFIT; e++) { arg a; cur_next(&c, &a); if (a.n == tv[e].n && !memcmp(a.s, tv[e].s, a.n * sizeof(ch))) m |= 1u << e; }
            if (m && (bmatch[m] < 0 || WBASE[id] < WBASE[bmatch[m]])) bmatch[m] = (int32_t)id;
        } else if (c.t == TB) {
            for (int e = 0; e < NFIT; e++) { arg a; cur_next(&c, &a); if (a.i) m |= 1u << e; }
            if (m && m != full && (bbool[m] < 0 || WBASE[id] < WBASE[bbool[m]])) bbool[m] = (int32_t)id;
        }
    }
    /* the lightest value whose match set contains m, for every m (sum over supersets) */
    for (int m = 0; m < M; m++) bsup[m] = bmatch[m];
    for (int b = 0; b < NFIT; b++) for (int m = 0; m < M; m++) if (!(m & (1 << b))) {
        int32_t o = bsup[m | (1 << b)];
        if (o >= 0 && (bsup[m] < 0 || WBASE[o] < WBASE[bsup[m]])) bsup[m] = o;
    }
    int best = 0;
    for (int m = 1; m < M - 1; m++) {
        if (bbool[m] < 0) continue;
        int32_t a = bsup[m], b = bsup[full & ~(uint32_t)m];
        if (a < 0 || b < 0) continue;
        int w = OPW[18] + WBASE[bbool[m]] + WBASE[a] + WBASE[b];
        if (!best || w < best) { best = w; *cond = bbool[m]; *then_ = a; *else_ = b; }
    }
    free(bmatch); free(bsup); free(bbool);
    return best;
}

/* the splitting step: on (0/1), the first bucket it runs after, at most this many pieces, this total weight, this
 * many position states */
void sx_set_split(int on, int minb, int maxp, int maxw, int maxs) {
    SPLIT_ON = on; SPLIT_MINB = minb > 1 ? minb : 2; SPLIT_MAXP = maxp > 1 ? (maxp < 64 ? maxp : 64) : 2;
    SPLIT_MAXW = maxw > 1 ? maxw : 2; SPLIT_MAXS = maxs > 16 ? maxs : 16;
}
/* the pieces of the last search's split (out[11] of them) */
int sx_split_ids(int *ids) { for (int i = 0; i < SPLIT_N; i++) ids[i] = (int)SPLIT_IDS[i]; return SPLIT_N; }

/* inputs without outputs: the first nfit examples of the next searches have outputs (0: all); pen and piece_pen
 * are the output-shape penalties (weight units; 0: none) */
void sx_set_unlabeled(int nfit, int pen, int piece_pen) { NFIT_SET = nfit > 0 ? nfit : 0; CONS_PEN = pen > 0 ? pen : 0; PIECE_PEN = piece_pen > 0 ? piece_pen : 0; }

/* the held-fit history of the last search: for each improvement k < n, its CPU time, weight, pieces (0: one value)
 * and ids (64 per entry); returns n */
int sx_history(double *t, int *w, int *np, int *ids) {
    for (int k = 0; k < CHN; k++) { t[k] = CHT[k]; w[k] = CHW[k]; np[k] = CCHNP[k]; for (int i = 0; i < (CCHNP[k] ? CCHNP[k] : 1); i++) ids[k * 64 + i] = (int)CHID[k][i]; }
    return CHN;
}

/* stop PATIENCE buckets after the held fit last improved (0: only when no lighter program can come) */
void sx_set_patience(int p) { PATIENCE = p > 0 ? p : 0; }
/* collect up to k behaviorally distinct fits (1: study 30/31 default single-fit search; up to MAXFITS) */
void sx_set_topk(int k) { TOPK = k < 1 ? 1 : (k > MAXFITS ? MAXFITS : k); }
int sx_nfits(void) { return NFITS; }
int sx_fit_info(int k, int *weight, int *np, int *ids) {
    if (k < 0 || k >= NFITS) return -1;
    *weight = FITS[k].w;
    *np = FITS[k].np;
    int m = FITS[k].np ? FITS[k].np : 1;
    for (int i = 0; i < m; i++) ids[i] = (int)FITS[k].ids[i];
    return m;
}
