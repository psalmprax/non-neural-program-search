/* oe.c - search with no learning for the DeepCoder-style language (study 25).
 *
 * A value is held per example as a cell {len, v[MAXLEN]} of int8 numbers: the benchmark's values lie within
 * -50..50 and its lists have at most 5 elements. A number is a cell of length 1; a crash on an extra example
 * (fresh inputs, used only when counting programs) is the length CRASH. Each distinct value (its type and its
 * cells on every example) is stored once and named by an id.
 *
 * The interpreter (oe_apply) follows deepcoder.py under run24.bench(): values outside -cap..cap crash, Take and
 * Drop read a negative number as a Python slice does, Access needs 0 <= n < length, division rounds down.
 *
 * oe_exact (modes B and C): every program of 1, 2, ..., maxd lines in turn, depth first. A program state is the
 * set of values computed so far and which of them are still unread; two states with the same values and the
 * same unread ones have the same continuations, so a state is expanded once. A line is never a copy of an
 * existing variable or input, and no line is dead: a state with more unread values than the remaining lines can
 * read is dropped, and the last line must read every unread value (a program with a dead line has a shorter
 * one that fits). So the first fit is a shortest program, and "no program of at most d lines fits" is exact.
 * With count != 0 the search finishes the length of the first fit and counts the distinct values (on all
 * examples, fresh inputs included) of every program of that length that fits the given examples (mode C).
 *
 * oe_bottomup (mode A): values built bottom-up, each kept once (observational equivalence on the examples), see
 * the comment there.
 *
 * Build: gcc -O2 -shared -fPIC -o liboe.so oe.c
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

/* every allocation is checked: out of memory stops the process with a message instead of writing through NULL */
static void *xr(void *p) { if (!p) { fprintf(stderr, "oe.c: out of memory\n"); abort(); } return p; }

#define MAXLEN 10
#define MAXEX 24
#define NFUN 38
#define CRASH (-2)
#define MAXV 8           /* inputs (at most 2) + lines (at most 6) */

typedef struct { int8_t len; int8_t v[MAXLEN]; } cell;

static int CAPV = 50, NEGSLICE = 1;

/* result type and argument types: 0 list, 1 number, -1 none */
static const int8_t RT[NFUN] = {1, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static const int8_t T0[NFUN] = {0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static const int8_t T1[NFUN] = {-1, -1, 0, 0, 0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
                                0, 0, 0, 0, 0, -1, -1, -1, -1, -1};
static const int8_t COMM[NFUN] = {[28] = 1, [30] = 1, [31] = 1, [32] = 1};

static inline int inb(long x) { return x >= -CAPV && x <= CAPV; }
static inline long fdiv(long a, long b) { long q = a / b; if ((a % b) != 0 && ((a < 0) != (b < 0))) q--; return q; }
static inline long lam(int j, long x) {
    switch (j) {
    case 0: return x + 1;
    case 1: return x - 1;
    case 2: return x * 2;
    case 3: return fdiv(x, 2);
    case 4: return -x;
    case 5: return x * x;
    case 6: return x * 3;
    case 7: return fdiv(x, 3);
    case 8: return x * 4;
    default: return fdiv(x, 4);
    }
}
static inline int pred(int j, long x) {
    switch (j) {
    case 0: return x > 0;
    case 1: return x < 0;
    case 2: return (x & 1) == 0;
    default: return (x & 1) == 1;
    }
}
static inline long bop(int j, long a, long b) {
    switch (j) {
    case 0: return a + b;
    case 1: return a - b;
    case 2: return a * b;
    case 3: return a < b ? a : b;
    default: return a > b ? a : b;
    }
}

/* one function on one example; 1 = a value, 0 = a crash. o is fully written (unused elements 0). */
static int ap(int f, const cell *a, const cell *b, cell *o) {
    int n = a->len, i, k;
    long acc;
    memset(o, 0, sizeof(cell));
    if (n == CRASH || (b && b->len == CRASH)) return 0;
    switch (f) {
    case 0: if (!n) return 0; o->len = 1; o->v[0] = a->v[0]; return 1;
    case 1: if (!n) return 0; o->len = 1; o->v[0] = a->v[n - 1]; return 1;
    case 2: case 3: {
        int t = a->v[0], m = b->len, s;
        if (t >= 0) s = t < m ? t : m;
        else { if (!NEGSLICE) return 0; s = m + t; if (s < 0) s = 0; }
        if (f == 2) { o->len = s; memcpy(o->v, b->v, s); }
        else { o->len = m - s; memcpy(o->v, b->v + s, m - s); }
        return 1;
    }
    case 4: { int t = a->v[0]; if (t < 0 || t >= b->len) return 0; o->len = 1; o->v[0] = b->v[t]; return 1; }
    case 5: case 6: {
        if (!n) return 0;
        int m = a->v[0];
        for (i = 1; i < n; i++) m = (f == 5) ? (a->v[i] < m ? a->v[i] : m) : (a->v[i] > m ? a->v[i] : m);
        o->len = 1; o->v[0] = m; return 1;
    }
    case 7: o->len = n; for (i = 0; i < n; i++) o->v[i] = a->v[n - 1 - i]; return 1;
    case 8:
        o->len = n; memcpy(o->v, a->v, n);
        for (i = 1; i < n; i++) { int8_t x = o->v[i]; k = i - 1; while (k >= 0 && o->v[k] > x) { o->v[k + 1] = o->v[k]; k--; } o->v[k + 1] = x; }
        return 1;
    case 9: acc = 0; for (i = 0; i < n; i++) acc += a->v[i]; if (!inb(acc)) return 0; o->len = 1; o->v[0] = (int8_t)acc; return 1;
    default: break;
    }
    if (f < 20) {                                   /* MAP */
        o->len = n;
        for (i = 0; i < n; i++) { acc = lam(f - 10, a->v[i]); if (!inb(acc)) return 0; o->v[i] = (int8_t)acc; }
        return 1;
    }
    if (f < 24) {                                   /* FILTER */
        k = 0;
        for (i = 0; i < n; i++) if (pred(f - 20, a->v[i])) o->v[k++] = a->v[i];
        o->len = k; return 1;
    }
    if (f < 28) {                                   /* COUNT */
        k = 0;
        for (i = 0; i < n; i++) k += pred(f - 24, a->v[i]);
        if (!inb(k)) return 0;
        o->len = 1; o->v[0] = k; return 1;
    }
    if (f < 33) {                                   /* ZIPWITH */
        int m = n < b->len ? n : b->len;
        o->len = m;
        for (i = 0; i < m; i++) { acc = bop(f - 28, a->v[i], b->v[i]); if (!inb(acc)) return 0; o->v[i] = (int8_t)acc; }
        return 1;
    }
    /* SCANL1 */
    o->len = n;
    for (i = 0; i < n; i++) {
        acc = i == 0 ? a->v[0] : bop(f - 33, o->v[i - 1], a->v[i]);
        if (!inb(acc)) return 0;
        o->v[i] = (int8_t)acc;
    }
    return 1;
}

void oe_setup(int cap, int negslice) { CAPV = cap; NEGSLICE = negslice; }

/* for the parity check against deepcoder.py: one function on one example; returns 1 for a value, 0 for a crash */
int oe_apply(int f, const cell *a, const cell *b, cell *o) { return ap(f, a, T1[f] >= 0 ? b : NULL, o); }

/* ------------------------------------------------------------------------------------------- value store */
static int NEX = 3, NFIT = 3;                       /* examples held; the first NFIT must fit and may not crash */
static size_t RS;                                   /* bytes of one value: type + NEX cells */
static uint8_t *VAL = NULL;
static size_t nval = 0, capval = 0;
static uint32_t *HT = NULL;                         /* open addressing, 0 = empty, else id + 1 */
static size_t htcap = 0;

static uint64_t hash_bytes(const uint8_t *p, size_t n) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h ^ (h >> 29);
}
static void vs_reset(void) {
    RS = 1 + (size_t)NEX * sizeof(cell);
    nval = 0;
    if (VAL && capval > (1u << 20)) { free(VAL); VAL = NULL; }
    if (!VAL) { capval = 1 << 16; VAL = xr(malloc(capval * RS)); }
    else VAL = xr(realloc(VAL, capval * RS));
    if (HT && htcap > (1u << 21)) { free(HT); HT = NULL; }
    if (!HT) { htcap = 1 << 17; HT = xr(calloc(htcap, sizeof(uint32_t))); }
    else memset(HT, 0, htcap * sizeof(uint32_t));
}
static void vs_grow_table(void) {
    size_t nc = htcap * 2;
    uint32_t *nt = xr(calloc(nc, sizeof(uint32_t)));
    for (size_t i = 0; i < nval; i++) {
        uint64_t h = hash_bytes(VAL + i * RS, RS) & (nc - 1);
        while (nt[h]) h = (h + 1) & (nc - 1);
        nt[h] = (uint32_t)(i + 1);
    }
    free(HT); HT = nt; htcap = nc;
}
/* id of a value (inserted if new); *isnew tells */
static uint32_t vs_intern(const uint8_t *rec, int *isnew) {
    if (2 * (nval + 1) > htcap) vs_grow_table();
    uint64_t h = hash_bytes(rec, RS) & (htcap - 1);
    while (HT[h]) {
        uint32_t id = HT[h] - 1;
        if (!memcmp(VAL + (size_t)id * RS, rec, RS)) { if (isnew) *isnew = 0; return id; }
        h = (h + 1) & (htcap - 1);
    }
    if (nval == capval) { capval *= 2; VAL = xr(realloc(VAL, capval * RS)); }
    memcpy(VAL + nval * RS, rec, RS);
    HT[h] = (uint32_t)(nval + 1);
    if (isnew) *isnew = 1;
    return (uint32_t)nval++;
}
static inline const cell *vcell(uint32_t id, int e) { return (const cell *)(VAL + (size_t)id * RS + 1 + (size_t)e * sizeof(cell)); }
static inline int vtype(uint32_t id) { return VAL[(size_t)id * RS]; }

/* ------------------------------------------------------------------------------------------- budgets */
static long long NEXEC, MAXEXEC;
static double T0CPU, TLIM;
static int STOP;
static inline double cpu(void) { return (double)clock() / CLOCKS_PER_SEC; }
static inline int over(void) {
    if (STOP) return 1;
    if (MAXEXEC > 0 && NEXEC >= MAXEXEC) { STOP = 1; return 1; }
    if (TLIM > 0 && (NEXEC & 1023) == 0 && cpu() - T0CPU >= TLIM) { STOP = 1; return 1; }
    return 0;
}

/* ------------------------------------------------------------------------------------------- task */
static int NIN, TT;                                 /* inputs; target type */
static uint8_t *TARGET = NULL;                      /* target record (type + NEX cells) */
static int PERM[NFUN];

/* run f on variable ids a, b over all examples into rec; 0 if it crashes on a fitting example */
static int exec_line(int f, uint32_t a, uint32_t b, uint8_t *rec, int last) {
    rec[0] = RT[f];
    cell *o = (cell *)(rec + 1);
    for (int e = 0; e < NEX; e++) {
        const cell *ca = vcell(a, e), *cb = T1[f] >= 0 ? vcell(b, e) : NULL;
        int ok = ap(f, ca, cb, o + e);
        if (!ok) {
            if (e < NFIT) return 0;
            memset(o + e, 0, sizeof(cell)); o[e].len = CRASH;
        }
        if (last && e < NFIT && memcmp(o + e, TARGET + 1 + (size_t)e * sizeof(cell), sizeof(cell))) return 0;
    }
    return 1;
}

/* ------------------------------------------------------------------------------------------- mode B / C */
typedef struct { uint8_t n, unused; uint32_t ids[6]; } skey;
static skey *ST = NULL;
static size_t stcap = 0, nst = 0;
static void st_reset(void) {
    if (ST && stcap > (1u << 21)) { free(ST); ST = NULL; }
    if (!ST) { stcap = 1 << 16; ST = xr(calloc(stcap, sizeof(skey))); }
    else memset(ST, 0, stcap * sizeof(skey));
    nst = 0;
}
static uint64_t skey_hash(const skey *k) { return hash_bytes((const uint8_t *)k, sizeof(skey)); }
static int st_insert(const skey *k);
static void st_grow(void) {
    skey *old = ST; size_t oc = stcap;
    stcap *= 2; ST = xr(calloc(stcap, sizeof(skey))); nst = 0;
    for (size_t i = 0; i < oc; i++) if (old[i].n) st_insert(&old[i]);
    free(old);
}
/* 1 if new */
static int st_insert(const skey *k) {
    if (2 * (nst + 1) > stcap) st_grow();
    uint64_t h = skey_hash(k) & (stcap - 1);
    while (ST[h].n) {
        if (!memcmp(&ST[h], k, sizeof(skey))) return 0;
        h = (h + 1) & (stcap - 1);
    }
    ST[h] = *k; nst++;
    return 1;
}

static uint32_t VARS[MAXV];
static int8_t VT[MAXV];
static int NV;
static int PROG[MAXV][3], BEST[MAXV][3], BESTN;
static long long EXEC_AT_FIT;
static int COUNT_MODE;
static uint32_t *FITS = NULL;                        /* mode C: distinct ids of fitting final values */
static size_t nfits = 0, capfits = 0;
static int REF_SEEN;
static uint8_t *REC;

static void make_key(skey *k, unsigned unused) {
    /* computed variables (positions NIN..NV-1) sorted by id; unused bits follow the sorted order */
    int m = NV - NIN, idx[MAXV];
    for (int i = 0; i < m; i++) idx[i] = NIN + i;
    for (int i = 1; i < m; i++) { int x = idx[i], j = i - 1; while (j >= 0 && VARS[idx[j]] > VARS[x]) { idx[j + 1] = idx[j]; j--; } idx[j + 1] = x; }
    memset(k, 0, sizeof(skey));
    k->n = (uint8_t)(m + 1);
    for (int i = 0; i < m; i++) { k->ids[i] = VARS[idx[i]]; if (unused >> (idx[i] - NIN) & 1) k->unused |= (uint8_t)(1 << i); }
}

static int popcount(unsigned x) { int c = 0; while (x) { c += x & 1; x >>= 1; } return c; }

static void record_fit(int depth) {
    if (!BESTN) {
        BESTN = depth;
        memcpy(BEST, PROG, sizeof(PROG));
        EXEC_AT_FIT = NEXEC;
    }
}

static int dfs(int k, int d, unsigned unused);

/* try line f(a[, b]) as line k (0-based) of a program of d lines */
static int try_line(int f, int ia, int ib, int k, int d, unsigned unused) {
    int last = (k == d - 1);
    NEXEC++;
    if (over()) return -1;
    uint32_t a = VARS[ia], b = ib >= 0 ? VARS[ib] : 0;
    if (!exec_line(f, a, b, REC, last)) return 0;
    PROG[k][0] = f; PROG[k][1] = ia; PROG[k][2] = ib;
    if (last) {
        if (!COUNT_MODE) { record_fit(d); return 1; }
        int isnew;
        uint32_t id = vs_intern(REC, &isnew);
        if (isnew) {
            if (nfits == capfits) { capfits = capfits ? 2 * capfits : 256; FITS = xr(realloc(FITS, capfits * sizeof(uint32_t))); }
            FITS[nfits++] = id;
            if (!memcmp(REC, TARGET, RS)) REF_SEEN = 1;
        }
        record_fit(d);
        return 0;                                    /* go on: every fit of this length */
    }
    int isnew;
    uint32_t id = vs_intern(REC, &isnew);
    if (!isnew) for (int i = 0; i < NV; i++) if (VARS[i] == id) return 0;   /* a copy of an existing variable */
    unsigned nun = unused;
    if (ia >= NIN) nun &= ~(1u << (ia - NIN));
    if (ib >= NIN) nun &= ~(1u << (ib - NIN));
    nun |= 1u << (NV - NIN);
    int left = d - (k + 1);
    if (popcount(nun) > left + 1) return 0;
    VARS[NV] = id; VT[NV] = RT[f]; NV++;
    skey key; make_key(&key, nun);
    int r = 0;
    if (st_insert(&key)) r = dfs(k + 1, d, nun);
    NV--;
    return r;
}

static int dfs(int k, int d, unsigned unused) {
    int last = (k == d - 1);
    int need[2], nneed = 0;
    if (last) {
        for (int i = 0; i < NV - NIN; i++) if (unused >> i & 1) need[nneed++] = NIN + i;
        if (nneed > 2) return 0;
    }
    for (int pi = 0; pi < NFUN; pi++) {
        int f = PERM[pi];
        if (last && RT[f] != TT) continue;
        if (last && nneed == 2 && T1[f] < 0) continue;
        for (int ia = 0; ia < NV; ia++) {
            if (VT[ia] != T0[f]) continue;
            if (T1[f] < 0) {
                if (last && nneed && !(nneed == 1 && need[0] == ia)) continue;
                int r = try_line(f, ia, -1, k, d, unused);
                if (r) return r;
                continue;
            }
            for (int ib = (COMM[f] ? ia : 0); ib < NV; ib++) {
                if (VT[ib] != T1[f]) continue;
                if (last && nneed) {
                    int hit0 = need[0] == ia || need[0] == ib;
                    int hit1 = nneed < 2 || need[1] == ia || need[1] == ib;
                    if (!(hit0 && hit1)) continue;
                }
                int r = try_line(f, ia, ib, k, d, unused);
                if (r) return r;
            }
        }
    }
    return 0;
}

/* load a task: inputs and target as cells. in_types[NIN] (0 list, 1 number); in_cells[NIN][NEX]; target[NEX]. */
static void load(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int nfit, const int *perm) {
    NEX = nex; NFIT = nfit;
    vs_reset();
    NIN = nin; TT = ttype; NV = 0;
    free(TARGET); TARGET = xr(malloc(RS)); free(REC); REC = xr(malloc(RS));
    TARGET[0] = (uint8_t)ttype; memcpy(TARGET + 1, target, (size_t)NEX * sizeof(cell));
    for (int j = 0; j < nin; j++) {
        uint8_t *r = xr(malloc(RS));
        r[0] = (uint8_t)in_types[j]; memcpy(r + 1, in_cells + (size_t)j * NEX, (size_t)NEX * sizeof(cell));
        VARS[NV] = vs_intern(r, NULL); VT[NV] = in_types[j]; NV++;
        free(r);
    }
    for (int i = 0; i < NFUN; i++) PERM[i] = perm ? perm[i] : i;
}

/* out: [0] found lines (0 = none), [1] executions, [2] executions at the first fit, [3] distinct fits (mode C),
 *      [4] the reference's value among them (mode C), [5] stopped by a budget, [6] values stored,
 *      [7] deepest length finished, then 3 numbers per line (function, argument a, argument b or -1).
 * cpu_out: CPU seconds. */
int oe_exact(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int nfit,
             int maxd, int count, long long max_exec, double time_limit, const int *perm, long long *out, double *cpu_out) {
    load(nin, in_types, in_cells, ttype, target, nex, nfit, perm);
    NEXEC = 0; MAXEXEC = max_exec; TLIM = time_limit; STOP = 0; T0CPU = cpu();
    BESTN = 0; EXEC_AT_FIT = 0; COUNT_MODE = count; nfits = 0; REF_SEEN = 0;
    int done = 0;
    for (int d = 1; d <= maxd; d++) {
        st_reset();
        int r = dfs(0, d, 0);
        if (r < 0 || STOP) break;
        done = d;
        if (BESTN) break;
    }
    out[0] = BESTN; out[1] = NEXEC; out[2] = EXEC_AT_FIT; out[3] = (long long)nfits; out[4] = REF_SEEN; out[5] = STOP; out[6] = (long long)nval; out[7] = done;
    for (int i = 0; i < BESTN; i++) for (int j = 0; j < 3; j++) out[8 + 3 * i + j] = BEST[i][j];
    *cpu_out = cpu() - T0CPU;
    return BESTN;
}

/* ------------------------------------------------------------------------------------------- mode A
 * Bottom-up: level s holds the new values that s lines compute, each value kept once (the first derivation found,
 * in order of levels). A value remembers the set D of values its derivation computes (itself included). A line
 * f(a) costs |D(a)| + 1; a line f(a, b) costs |D(a) u D(b)| + 1, enumerated in the two cases a plain bottom-up
 * search covers: b is an input or a value of D(a) (a result reused), or D(a) and D(b) are disjoint (levels add up).
 * Two arguments that share a value without one containing the other (a diamond) are counted as disjoint, so such a
 * program costs more lines than it has; the exact search shows how often that matters. At the last level the
 * values are only compared with the target (example 0 first) and not kept. */
static uint8_t *LEV = NULL;                          /* level of each value (0 = input) */
static uint32_t (*DS)[4] = NULL;                     /* D of each value (sorted ids, at most 4) */
static uint8_t *DN = NULL;
static int32_t (*PAR)[3] = NULL;                     /* function, argument ids (-1 none) */
static size_t capmeta = 0;
static uint32_t *LV[8][2];                           /* ids by level and type */
static size_t nlv[8][2], caplv[8][2];
static uint32_t FOUND[3]; static int FOUNDF, FOUNDLEV;

static void meta_fit(void) {
    if (capmeta >= capval) return;
    capmeta = capval;
    LEV = xr(realloc(LEV, capmeta)); DN = xr(realloc(DN, capmeta));
    DS = xr(realloc(DS, capmeta * sizeof(*DS))); PAR = xr(realloc(PAR, capmeta * sizeof(*PAR)));
}
static void lv_add(int s, int t, uint32_t id) {
    if (nlv[s][t] == caplv[s][t]) { caplv[s][t] = caplv[s][t] ? 2 * caplv[s][t] : 1024; LV[s][t] = xr(realloc(LV[s][t], caplv[s][t] * sizeof(uint32_t))); }
    LV[s][t][nlv[s][t]++] = id;
}
static int in_d(uint32_t x, uint32_t a) { for (int i = 0; i < DN[a]; i++) if (DS[a][i] == x) return 1; return 0; }
static int disjoint(uint32_t a, uint32_t b) { for (int i = 0; i < DN[b]; i++) if (in_d(DS[b][i], a)) return 0; return 1; }

/* one candidate at level s: 1 = target found, -1 = budget, 0 = go on */
static int bu_try(int f, uint32_t a, uint32_t b, int s, int S) {
    NEXEC++;
    if (over()) return -1;
    int last = (s == S);
    if (!exec_line(f, a, b, REC, last)) return 0;
    if (last) { FOUNDF = f; FOUND[0] = a; FOUND[1] = b; FOUNDLEV = s; return 1; }
    int isnew;
    uint32_t id = vs_intern(REC, &isnew);
    if (!isnew) return 0;
    meta_fit();
    uint32_t u[8]; int nu = 0;
    for (int i = 0; i < DN[a]; i++) u[nu++] = DS[a][i];
    if (T1[f] >= 0) for (int i = 0; i < DN[b]; i++) if (!in_d(DS[b][i], a)) u[nu++] = DS[b][i];
    u[nu++] = id;
    LEV[id] = (uint8_t)s; DN[id] = (uint8_t)(nu <= 4 ? nu : 4);
    for (int i = 0; i < nu && i < 4; i++) DS[id][i] = u[i];
    PAR[id][0] = f; PAR[id][1] = (int32_t)a; PAR[id][2] = T1[f] >= 0 ? (int32_t)b : -1;
    if (nu <= 4) lv_add(s, RT[f], id);               /* values of more than 4 lines are never arguments here */
    if (!memcmp(REC, TARGET, 1 + (size_t)NFIT * sizeof(cell))) { FOUNDF = -1; FOUND[0] = id; FOUNDLEV = s; return 1; }
    return 0;
}

static int bu_level(int s, int S) {
    int nin_ids = NIN;
    for (int pi = 0; pi < NFUN; pi++) {
        int f = PERM[pi];
        if (s == S && RT[f] != TT) continue;
        if (T1[f] < 0) {                             /* one argument of level s - 1 */
            int t = T0[f];
            for (size_t i = 0; i < nlv[s - 1][t]; i++) { int r = bu_try(f, LV[s - 1][t][i], 0, s, S); if (r) return r; }
            continue;
        }
        int ta = T0[f], tb = T1[f];
        if (s == 1) {                                /* two inputs */
            for (int x = 0; x < nin_ids; x++) for (int y = 0; y < nin_ids; y++) {
                if (vtype(VARS[x]) != ta || vtype(VARS[y]) != tb) continue;
                if (COMM[f] && y < x) continue;
                int r = bu_try(f, VARS[x], VARS[y], s, S); if (r) return r;
            }
            continue;
        }
        /* a result of level s - 1 with an input or a value it already holds (both argument places) */
        for (int place = 0; place < 2; place++) {
            int tbig = place == 0 ? ta : tb, tsmall = place == 0 ? tb : ta;
            if (COMM[f] && place == 1) break;
            for (size_t i = 0; i < nlv[s - 1][tbig]; i++) {
                uint32_t a = LV[s - 1][tbig][i];
                uint32_t cand[8]; int nc = 0;
                for (int x = 0; x < nin_ids; x++) if (vtype(VARS[x]) == tsmall) cand[nc++] = VARS[x];
                for (int k = 0; k < DN[a]; k++) if (vtype(DS[a][k]) == tsmall) cand[nc++] = DS[a][k];
                for (int c = 0; c < nc; c++) {
                    int r = place == 0 ? bu_try(f, a, cand[c], s, S) : bu_try(f, cand[c], a, s, S);
                    if (r) return r;
                }
            }
        }
        /* two results whose lines add up to s - 1, with nothing in common */
        for (int i = 1; i < s - 1; i++) {
            int j = s - 1 - i;
            if (COMM[f] && i > j) continue;
            for (size_t x = 0; x < nlv[i][ta]; x++) {
                uint32_t a = LV[i][ta][x];
                for (size_t y = 0; y < nlv[j][tb]; y++) {
                    uint32_t b = LV[j][tb][y];
                    if (COMM[f] && i == j && b < a) continue;
                    if (!disjoint(a, b)) continue;
                    int r = bu_try(f, a, b, s, S); if (r) return r;
                }
            }
        }
    }
    return 0;
}

/* out as oe_exact ([3] = values kept, [4..7] = values per level 1-4 of the last run); lines via PAR */
int oe_bottomup(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int maxd, int kder,
                long long max_exec, double time_limit, const int *perm, long long *out, double *cpu_out) {
    (void)kder;
    load(nin, in_types, in_cells, ttype, target, nex, nex, perm);
    meta_fit();
    NEXEC = 0; MAXEXEC = max_exec; TLIM = time_limit; STOP = 0; T0CPU = cpu();
    for (int s = 0; s < 8; s++) for (int t = 0; t < 2; t++) nlv[s][t] = 0;
    for (int x = 0; x < NIN; x++) { uint32_t id = VARS[x]; LEV[id] = 0; DN[id] = 0; PAR[id][0] = -1; lv_add(0, vtype(id), id); }
    FOUNDLEV = 0;
    int done = 0, r = 0;
    for (int s = 1; s <= maxd; s++) {
        r = bu_level(s, maxd);
        if (r) break;
        done = s;
    }
    memset(out, 0, 64 * sizeof(long long));
    out[1] = NEXEC; out[5] = STOP; out[6] = (long long)nval; out[7] = done;
    for (int s = 1; s <= 4; s++) out[40 + s] = (long long)(nlv[s][0] + nlv[s][1]);
    if (r == 1) {
        /* the lines: D of the arguments (or of the found value) in order of creation, then the last line */
        uint32_t lines[8]; int n = 0;
        if (FOUNDF >= 0) {
            for (int k = 0; k < 2; k++) {
                if (k == 1 && T1[FOUNDF] < 0) break;
                uint32_t a = FOUND[k];
                for (int i = 0; i < DN[a]; i++) { int dup = 0; for (int j = 0; j < n; j++) dup |= lines[j] == DS[a][i]; if (!dup) lines[n++] = DS[a][i]; }
            }
        } else {
            for (int i = 0; i < DN[FOUND[0]]; i++) lines[n++] = DS[FOUND[0]][i];
        }
        for (int i = 1; i < n; i++) { uint32_t x = lines[i]; int j = i - 1; while (j >= 0 && lines[j] > x) { lines[j + 1] = lines[j]; j--; } lines[j + 1] = x; }
        int pos[8];
        int m = 0;
        #define POS(id) ({ int _p = -1; for (int _x = 0; _x < NIN; _x++) if (VARS[_x] == (id)) _p = _x; for (int _j = 0; _j < n; _j++) if (lines[_j] == (id)) _p = NIN + _j; _p; })
        for (int i = 0; i < n; i++) {
            uint32_t v = lines[i];
            if (FOUNDF < 0 && v == FOUND[0] && i != n - 1) continue;
            out[8 + 3 * m] = PAR[v][0]; out[9 + 3 * m] = POS((uint32_t)PAR[v][1]); out[10 + 3 * m] = PAR[v][2] >= 0 ? POS((uint32_t)PAR[v][2]) : -1;
            m++;
        }
        if (FOUNDF >= 0) {
            out[8 + 3 * m] = FOUNDF; out[9 + 3 * m] = POS(FOUND[0]); out[10 + 3 * m] = T1[FOUNDF] >= 0 ? POS(FOUND[1]) : -1;
            m++;
        }
        (void)pos;
        out[0] = m; out[2] = NEXEC;
    }
    *cpu_out = cpu() - T0CPU;
    return (int)out[0];
}
