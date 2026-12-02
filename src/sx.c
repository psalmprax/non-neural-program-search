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
static int NEX;
static uint8_t *ARENA; static size_t arena_n, arena_cap;
static uint64_t *ROFF; static uint32_t *RLEN, *RHASH; static uint16_t *WBASE, *WPRI; static int8_t *VOP; static uint32_t *VARG;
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
        WPRI = xr(malloc(capv * 2)); VOP = xr(malloc(capv)); VARG = xr(malloc(capv * 4 * MAXK)); }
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
        WPRI = xr(realloc(WPRI, capv * 2)); VOP = xr(realloc(VOP, capv)); VARG = xr(realloc(VARG, capv * 4 * MAXK));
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
static uint16_t RBU[1 << 15];                  /* scratch record (16-bit units) */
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
    for (int e = 0; e < NEX; e++) {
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
    for (int k = 0; k < 4; k++) for (int e = 0; e < NEX; e++) {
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
    float inv = 1.0f / NEX;
    if (t == TS) {
        for (int k = 0; k < 4; k++) {
            if (!SLOT_OK[k]) continue;
            float *y = x + 10 * k;
            for (int e = 0; e < NEX; e++) {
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
        for (int e = 0; e < NEX; e++) {
            int i = v[e].i, m = SLOTN[0][e];
            x[40] += (i == m) * inv;
            x[41] += (i >= 1 && i <= m) * inv;
            ch tb[12]; char tt[12]; int q = itos(tt, i); for (int k = 0; k < q; k++) tb[k] = (ch)tt[k];
            x[42] += (find_from(SLOT[0][e], m, tb, q, 0) >= 0) * inv;
            x[43] += (i >= 0) * inv;
        }
    } else {
        float tr = 0; for (int e = 0; e < NEX; e++) tr += (v[e].i != 0) * inv;
        x[44] = tr; x[45] = tr > 0 && tr < 1;
    }
    x[46 + t] = 1;
    x[49] = (float)f;
    x[50] = (float)wbase;
    if (t == TS) { float r = 0; for (int e = 0; e < NEX; e++) r += SLOTN[0][e] ? (float)v[e].n / SLOTN[0][e] : (float)v[e].n; x[51] = r * inv; }
    int same = 1;
    for (int e = 1; e < NEX && same; e++) {
        if (t == TS) same = v[e].n == v[0].n && !memcmp(v[e].s, v[0].s, v[0].n * sizeof(ch));
        else same = v[e].i == v[0].i;
    }
    x[52] = same;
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
    VOP[id] = (int8_t)f;
    for (int k = 0; k < MAXK; k++) VARG[id * MAXK + k] = k < nargs ? args[k] : 0;
    int base = OPW[f]; for (int k = 0; k < nargs; k++) base += WBASE[args[k]];
    if (base > 60000) base = 60000;
    WBASE[id] = (uint16_t)base;
    if (n == TGTN && !memcmp(RB, TGT, n)) { FOUND = 1; FOUND_ID = (uint32_t)id; return 1; }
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
 * [10] a cap stopped the search (1: values, 2: memory) */
int sx_search(int nex, int nvals, const uint8_t *vals, const int *vlen, const uint8_t *tgt, int tgtn, const int *perm,
              int use_model, double wpen, double zref, int pmax, long long max_exec, double time_limit, int maxb,
              int npos, const uint8_t *posr, const int *posn, float *tx, int8_t *ty, int tcap, int tcapneg, int tstride,
              long long *out, double *cpu_out) {
    memset(out, 0, 16 * sizeof(long long)); *cpu_out = 0;
    if (nex < 1 || nex > MAXEX || nvals < 0 || maxb < 2 || maxb > MAXB) { out[8] = 2; return -3; }
    jmp_buf jb;
    if (setjmp(jb)) { XJ = NULL; out[8] = 1; return -2; }
    XJ = &jb;
    NEX = nex; T0CPU = cpu(); TLIM = time_limit; MAXEXEC = max_exec; NEXEC = 0; STOP = 0; FOUND = 0; NSCORED = 0; CAPHIT = 0;
    USE_MODEL = use_model && NT > 0; WPEN = wpen; ZREF = zref; PMAX = pmax;
    for (int i = 0; i < NOP; i++) PERM[i] = perm ? perm[i] : i;
    vs_reset();
    for (int b = 0; b < MAXB; b++) npool[b][0] = npool[b][1] = npool[b][2] = 0;
    free(TGT); TGT = xr(malloc(tgtn)); memcpy(TGT, tgt, tgtn); TGTN = (size_t)tgtn; TGT_T = ((const uint16_t *)tgt)[0];
    for (int k = 0; k < 4; k++) SLOT_OK[k] = TGT_T == TS;
    if (TGT_T == TS) make_slots();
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
        VOP[id] = (int8_t)(-1 - k); WBASE[id] = (uint16_t)lw; WPRI[id] = (uint16_t)(lw < MAXB ? lw : MAXB - 1);
        if (lw < MAXB) pool_add(lw, ((const uint16_t *)(vals + o - vlen[k]))[0], (uint32_t)id);
        if ((size_t)vlen[k] == TGTN && !memcmp(rec((uint32_t)id), TGT, TGTN)) { FOUND = 1; FOUND_ID = (uint32_t)id; r = 1; }
    }
    out[9] = (long long)nval;
    int B = 1;
    if (!r) for (B = 2; B < maxb; B++) { CURB = B; r = bucket(B); if (r) break; }
    out[0] = FOUND; out[1] = NEXEC; out[2] = (long long)nval; out[3] = STOP; out[4] = B; out[5] = FOUND ? (long long)FOUND_ID : -1; out[6] = NSCORED; out[7] = TN; out[10] = CAPHIT;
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
    if (NEX > 16 || TGT_T != TS || OPW[18] <= 0) return 0;
    int M = 1 << NEX; uint32_t full = (uint32_t)M - 1;
    int32_t *bmatch = (int32_t *)malloc((size_t)M * 4), *bsup = (int32_t *)malloc((size_t)M * 4), *bbool = (int32_t *)malloc((size_t)M * 4);
    if (!bmatch || !bsup || !bbool) { free(bmatch); free(bsup); free(bbool); return 0; }
    for (int m = 0; m < M; m++) bmatch[m] = bbool[m] = -1;
    cursor tc; arg tv[MAXEX]; cur_init_rec(&tc, TGT); for (int e = 0; e < NEX; e++) cur_next(&tc, &tv[e]);
    for (size_t id = 0; id < nval; id++) {
        cursor c; cur_init(&c, (uint32_t)id);
        uint32_t m = 0;
        if (c.t == TS) {
            for (int e = 0; e < NEX; e++) { arg a; cur_next(&c, &a); if (a.n == tv[e].n && !memcmp(a.s, tv[e].s, a.n * sizeof(ch))) m |= 1u << e; }
            if (m && (bmatch[m] < 0 || WBASE[id] < WBASE[bmatch[m]])) bmatch[m] = (int32_t)id;
        } else if (c.t == TB) {
            for (int e = 0; e < NEX; e++) { arg a; cur_next(&c, &a); if (a.i) m |= 1u << e; }
            if (m && m != full && (bbool[m] < 0 || WBASE[id] < WBASE[bbool[m]])) bbool[m] = (int32_t)id;
        }
    }
    /* the lightest value whose match set contains m, for every m (sum over supersets) */
    for (int m = 0; m < M; m++) bsup[m] = bmatch[m];
    for (int b = 0; b < NEX; b++) for (int m = 0; m < M; m++) if (!(m & (1 << b))) {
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
