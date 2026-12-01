/* xe.c - study 28: the search of studies 25-27 for any vocabulary.
 *
 * The same engine as oe.c (exact search, mode B) and oeg.c (bottom-up search ordered by cost, value scorer,
 * generated relations, traces), with the vocabulary plugged in at compile time:
 *     gcc -O2 -shared -fPIC -DDOM='"dom_il.h"' -o libxe_il.so xe.c -lm
 * A vocabulary header is included twice. With DOM_PART 1 it defines ELEM (the element type of a cell), MAXLEN
 * and NFUN; with DOM_PART 2 the function table (RT, T0, T1, COMM: result and argument types, 0 sequence,
 * 1 number, -1 none), the interpreter ap() and dom_setup(). Every vocabulary has the same two types: a sequence
 * (a list of numbers or a string of characters) and a number.
 *
 * A value is held per example as a cell {len, v[MAXLEN]} of ELEMs; a number is a cell of length 1; a crash on an
 * extra example (fresh inputs, mode C only) is the length CRASH. len has the type ELEM, so a cell has no padding
 * and compares byte by byte.
 *
 * What is the same in every vocabulary (study 28): the search, the value store, the scorer and its penalty, and
 * the way relations are made. Relations: the target is passed through each of the vocabulary's one-argument
 * functions that take the target's type (and kept as it is); a new value is compared with each result by one
 * fixed set of generic comparisons (14 for a sequence slot, 8 for a number slot; see rel_one). The universal
 * features summarize each comparison kind over the slots (the target itself, the maximum and the mean over the
 * transformed slots), so their width does not depend on the vocabulary.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <pthread.h>

static void *xr(void *p) { if (!p) { fprintf(stderr, "xe.c: out of memory\n"); abort(); } return p; }

#define MAXEX 24
#define CRASH (-2)
#define MAXV 8           /* inputs (at most 2) + lines (at most 6) */

#define DOM_PART 1
#include DOM
#undef DOM_PART
typedef struct { ELEM len; ELEM v[MAXLEN]; } cell;
#define DOM_PART 2
#include DOM
#undef DOM_PART

/* for the parity check against the Python interpreter: one function on one example; 1 = a value, 0 = a crash */
int xe_apply(int f, const cell *a, const cell *b, cell *o) { return ap(f, a, T1[f] >= 0 ? b : NULL, o); }
int xe_nfun(void) { return NFUN; }
int xe_cellsize(void) { return (int)sizeof(cell); }
void xe_types(int8_t *rt, int8_t *t0, int8_t *t1, int8_t *comm) {
    for (int f = 0; f < NFUN; f++) { rt[f] = RT[f]; t0[f] = T0[f]; t1[f] = T1[f]; comm[f] = COMM[f]; }
}

/* ------------------------------------------------------------------------------------------- value store */
static int NEX = 3, NFIT = 3;
static size_t RS;
static uint8_t *VAL = NULL;
static size_t nval = 0, capval = 0;
static uint32_t *HT = NULL;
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
    /* the entries of the old table, not every value: with study 29's copies a record has several values, and the
     * table keeps one, the latest (without copies the same values go in, so every lookup gives the same value) */
    size_t nc = htcap * 2;
    uint32_t *nt = xr(calloc(nc, sizeof(uint32_t)));
    for (size_t s = 0; s < htcap; s++) {
        if (!HT[s]) continue;
        uint32_t i = HT[s] - 1;
        uint64_t h = hash_bytes(VAL + (size_t)i * RS, RS) & (nc - 1);
        while (nt[h]) h = (h + 1) & (nc - 1);
        nt[h] = i + 1;
    }
    free(HT); HT = nt; htcap = nc;
}
static uint64_t LAST_SLOT;                     /* the table slot of the last value found by vs_intern */
static uint32_t vs_intern(const uint8_t *rec, int *isnew) {
    if (2 * (nval + 1) > htcap) vs_grow_table();
    uint64_t h = hash_bytes(rec, RS) & (htcap - 1);
    while (HT[h]) {
        uint32_t id = HT[h] - 1;
        if (!memcmp(VAL + (size_t)id * RS, rec, RS)) { if (isnew) *isnew = 0; LAST_SLOT = h; return id; }
        h = (h + 1) & (htcap - 1);
    }
    if (nval == capval) { capval *= 2; VAL = xr(realloc(VAL, capval * RS)); }
    memcpy(VAL + nval * RS, rec, RS);
    HT[h] = (uint32_t)(nval + 1);
    if (isnew) *isnew = 1;
    return (uint32_t)nval++;
}
/* study 29: a second copy of the value last found, which the table now points to (the first copy keeps its
 * derivation, so programs built on it stay valid) */
static uint32_t vs_copy_last(uint32_t id) {
    if (nval == capval) { capval *= 2; VAL = xr(realloc(VAL, capval * RS)); }
    memcpy(VAL + nval * RS, VAL + (size_t)id * RS, RS);
    HT[LAST_SLOT] = (uint32_t)(nval + 1);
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
/* the clock for candidates that are rejected before they run (too many lines, or no argument pair to try): found
 * in study 28's test, where such loops over large bit-vector pools ran past the time limit (once for 40 minutes).
 * Only when a search stops changes, and only after its time limit. */
static long long NREJ, NPAIRS, NREJLINES;          /* NPAIRS, NREJLINES: counted for the audit of study 28 (out[42], out[43]) */
/* study 28 audit only, built with -DPROFREJ (never in the normal build): CPU cycles of one argument pair in 256, split
 * by whether the pair ran a line or was skipped or rejected without running one */
static int LAST_REJ;
#ifdef PROFREJ
#include <x86intrin.h>
static unsigned long long PR_CYC, PR_N, PA_CYC, PA_N, PAIR_SKIP;
#endif
static inline int over_rej(void) {
    if (STOP) return 1;
    if (TLIM > 0 && (++NREJ & 4095) == 0 && cpu() - T0CPU >= TLIM) { STOP = 1; return 1; }
    return 0;
}

/* ------------------------------------------------------------------------------------------- task */
static int NIN, TT;
static uint8_t *TARGET = NULL, *REC = NULL;
static int PERM[NFUN];
static uint32_t VARS[MAXV];
static int8_t VT[MAXV];
static int NV;

static int exec_line(int f, uint32_t a, uint32_t b, uint8_t *rec, int last) {
    rec[0] = (uint8_t)RT[f];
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

/* ------------------------------------------------------------------------------------------- mode B / C (oe.c) */
typedef struct { uint8_t n, unused; uint32_t ids[6]; } skey;
static skey *ST = NULL;
static size_t stcap = 0, nst = 0;
static void st_reset(void) {
    if (ST && stcap > (1u << 21)) { free(ST); ST = NULL; }
    if (!ST) { stcap = 1 << 16; ST = xr(calloc(stcap, sizeof(skey))); }
    else memset(ST, 0, stcap * sizeof(skey));
    nst = 0;
}
static int st_insert(const skey *k);
static void st_grow(void) {
    skey *old = ST; size_t oc = stcap;
    stcap *= 2; ST = xr(calloc(stcap, sizeof(skey))); nst = 0;
    for (size_t i = 0; i < oc; i++) if (old[i].n) st_insert(&old[i]);
    free(old);
}
static int st_insert(const skey *k) {
    if (2 * (nst + 1) > stcap) st_grow();
    uint64_t h = hash_bytes((const uint8_t *)k, sizeof(skey)) & (stcap - 1);
    while (ST[h].n) {
        if (!memcmp(&ST[h], k, sizeof(skey))) return 0;
        h = (h + 1) & (stcap - 1);
    }
    ST[h] = *k; nst++;
    return 1;
}
static int PROG[MAXV][3], BEST[MAXV][3], BESTN;
static long long EXEC_AT_FIT;
static int COUNT_MODE;
static uint32_t *FITS = NULL;
static size_t nfits = 0, capfits = 0;
static int REF_SEEN;

static void make_key(skey *k, unsigned unused) {
    int m = NV - NIN, idx[MAXV];
    for (int i = 0; i < m; i++) idx[i] = NIN + i;
    for (int i = 1; i < m; i++) { int x = idx[i], j = i - 1; while (j >= 0 && VARS[idx[j]] > VARS[x]) { idx[j + 1] = idx[j]; j--; } idx[j + 1] = x; }
    memset(k, 0, sizeof(skey));
    k->n = (uint8_t)(m + 1);
    for (int i = 0; i < m; i++) { k->ids[i] = VARS[idx[i]]; if (unused >> (idx[i] - NIN) & 1) k->unused |= (uint8_t)(1 << i); }
}
static int popc(unsigned x) { int c = 0; while (x) { c += x & 1; x >>= 1; } return c; }
static void record_fit(int depth) { if (!BESTN) { BESTN = depth; memcpy(BEST, PROG, sizeof(PROG)); EXEC_AT_FIT = NEXEC; } }
static int dfs(int k, int d, unsigned unused);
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
        return 0;
    }
    int isnew;
    uint32_t id = vs_intern(REC, &isnew);
    if (!isnew) for (int i = 0; i < NV; i++) if (VARS[i] == id) return 0;
    unsigned nun = unused;
    if (ia >= NIN) nun &= ~(1u << (ia - NIN));
    if (ib >= NIN) nun &= ~(1u << (ib - NIN));
    nun |= 1u << (NV - NIN);
    int left = d - (k + 1);
    if (popc(nun) > left + 1) return 0;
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
int xe_exact(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int nfit,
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
    memset(out, 0, 64 * sizeof(long long));
    out[0] = BESTN; out[1] = NEXEC; out[2] = EXEC_AT_FIT; out[3] = (long long)nfits; out[4] = REF_SEEN; out[5] = STOP; out[6] = (long long)nval; out[7] = done;
    for (int i = 0; i < BESTN; i++) for (int j = 0; j < 3; j++) out[8 + 3 * i + j] = BEST[i][j];
    *cpu_out = cpu() - T0CPU;
    return BESTN;
}

/* ------------------------------------------------------------------------------------------- the search of oeg.c */
#define GL 6
#define GA 5
#define MAXB 512
#define MAXSLOT (2 + NFUN)
#define NKS 14                                      /* comparisons of a sequence slot */
#define NKN 8                                       /* comparisons of a number slot */
#define NUNI (3 * (NKS + NKN) + 3)                  /* universal features */
#define NFTMAX (MAXSLOT * NKS + 8)

static int GCOST[NFUN];
static int MAXL = GL;
static int NT = 0;
static int *T_ROOT = NULL, *T_FEAT = NULL, *T_LEFT = NULL, *T_RIGHT = NULL, *T_LEAFOFF = NULL;
static double *T_THR = NULL;
static float *T_LEAF = NULL;
static double T_INIT = 0.0, WPEN = 0.0, ZREF = 0.0;
static int PMAX = 0, USE_MODEL = 0;
static long long NSCORED;
static uint16_t *GPR = NULL, *GBA = NULL;
static uint8_t *GN = NULL, *GFN = NULL;
static int32_t (*GPA)[2] = NULL;
static uint32_t (*GD)[GA] = NULL;
static size_t gcap = 0;
static uint32_t *POOLF[2][MAXB][2];
static size_t npoolf[2][MAXB][2], cappoolf[2][MAXB][2];
static int FAM = 0;                                   /* the family g_bucket reads */
#define POOL POOLF[FAM]
#define npool npoolf[FAM]
/* study 29: ALT alternates the plain order (family 0) and the scored order (family 1) over one value store (see
 * alt_run); LM: a 64-bit mask of each value's lines (bit = line id & 63), for the exact pair filter;
 * NCHEAPER: derivations dropped by the value store although they have fewer lines than the stored one */
static int ALT = 0, CURBF[2];
static uint64_t *LM = NULL;
static long long NCHEAPER, NFASTSKIP, NROOMSKIP;
/* study 29: the values of each pool that have room for one more line (RPOOLF[0]: GN <= MAXL - 2, RPOOLF[1]:
 * GN <= MAXL - 3), in pool order; PAIRF = 0 turns the study 29 pair filters off (for the check) */
static uint32_t *RPOOLF[2][2][MAXB][2];
static size_t nrpoolf[2][2][MAXB][2], caprpoolf[2][2][MAXB][2];
static int PAIRF = 1, DUPL = 0;
static long long NDUP;
void xe_set_pairfilter(int on) { PAIRF = on; }
void xe_set_dupl(int on) { DUPL = on; }
static int GFOUND, GFF, GLINES;
static uint32_t GFA, GFB;
#define CURB CURBF[FAM]
/* features: FEATMODE 1 every generated relation, 2 the selected ones, 3 the universal features; GEN_FN: the
 * function that made the value as one more input (modes 1 and 2) */
static int FEATMODE = 1, GEN_FN = 1, NSEL = 0, SEL[NFTMAX];
static int TRACE = 0, NPOS = 0, TSTRIDE = 1, TCAP = 0, TCAPNEG = 0;
static uint8_t *POSREC = NULL;
static float *TX = NULL;
static int8_t *TY = NULL;
static int TN = 0, TNNEG = 0, TSEEN = 0;

static void g_fit(void) {
    if (gcap >= capval) return;
    gcap = capval;
    GPR = xr(realloc(GPR, gcap * sizeof(uint16_t))); GBA = xr(realloc(GBA, gcap * sizeof(uint16_t)));
    GN = xr(realloc(GN, gcap)); GFN = xr(realloc(GFN, gcap));
    GD = xr(realloc(GD, gcap * sizeof(*GD)));
    GPA = xr(realloc(GPA, gcap * sizeof(*GPA)));
    LM = xr(realloc(LM, gcap * sizeof(uint64_t)));
}
static void pool_addf(int fam, int b, int t, uint32_t id) {
    if (npoolf[fam][b][t] == cappoolf[fam][b][t]) {
        cappoolf[fam][b][t] = cappoolf[fam][b][t] ? 2 * cappoolf[fam][b][t] : 256;
        POOLF[fam][b][t] = xr(realloc(POOLF[fam][b][t], cappoolf[fam][b][t] * sizeof(uint32_t)));
    }
    POOLF[fam][b][t][npoolf[fam][b][t]++] = id;
    for (int k = 0; k < 2; k++) {
        if (GN[id] + 2 + k > MAXL) break;
        if (nrpoolf[k][fam][b][t] == caprpoolf[k][fam][b][t]) {
            caprpoolf[k][fam][b][t] = caprpoolf[k][fam][b][t] ? 2 * caprpoolf[k][fam][b][t] : 256;
            RPOOLF[k][fam][b][t] = xr(realloc(RPOOLF[k][fam][b][t], caprpoolf[k][fam][b][t] * sizeof(uint32_t)));
        }
        RPOOLF[k][fam][b][t][nrpoolf[k][fam][b][t]++] = id;
    }
}
#define pool_add(b, t, id) pool_addf(FAM, b, t, id)
static inline int g_in(uint32_t x, uint32_t a) { for (int i = 0; i < GN[a]; i++) if (GD[a][i] == x) return 1; return 0; }

/* ------------------------------------------------------------------------------------------- generic comparisons */
static int has(const cell *c, long x) { for (int i = 0; i < c->len; i++) if (c->v[i] == x) return 1; return 0; }
static int seq_eq(const ELEM *a, const ELEM *b, int n) { for (int i = 0; i < n; i++) if (a[i] != b[i]) return 0; return 1; }
static int is_prefix(const cell *p, const cell *s) { return p->len <= s->len && seq_eq(p->v, s->v, p->len); }
static int is_suffix(const cell *p, const cell *s) { return p->len <= s->len && seq_eq(p->v, s->v + s->len - p->len, p->len); }
static int is_contig(const cell *p, const cell *s) {
    if (p->len == 0) return 1;
    for (int i = 0; i + p->len <= s->len; i++) if (seq_eq(p->v, s->v + i, p->len)) return 1;
    return 0;
}
static int subset_set(const cell *a, const cell *b) { for (int i = 0; i < a->len; i++) if (!has(b, a->v[i])) return 0; return 1; }
static float align_eq(const cell *a, const cell *b) {
    int m = a->len < b->len ? a->len : b->len, M = a->len > b->len ? a->len : b->len, k = 0;
    for (int i = 0; i < m; i++) k += a->v[i] == b->v[i];
    return M ? (float)k / M : 1.0f;
}
static void isort(cell *c) { for (int i = 1; i < c->len; i++) { ELEM k = c->v[i]; int j = i - 1; while (j >= 0 && c->v[j] > k) { c->v[j + 1] = c->v[j]; j--; } c->v[j + 1] = k; } }
static inline uint32_t bits(long x) { return (uint32_t)(int32_t)x; }
static inline int bitcount(uint32_t x) { return __builtin_popcount(x); }

/* slots: 0 the target as a sequence, 1 the target as a number, then f(target) for each one-argument function f
 * that takes a sequence, then for each one-argument function that takes a number, in the vocabulary's order */
static int NSLOT = 0, SLOTF[MAXSLOT], SLOTT[MAXSLOT], SLOTNEED[MAXSLOT], SLOTOK[MAXSLOT];
static cell SLOTC[MAXSLOT][MAXEX], SLOTSRT[MAXSLOT][MAXEX];
/* a 128-bit filter of the elements of a sequence (element & 127): if a value's filter is not within the slot's, some
 * element of the value is not in the slot; only then is the exact test needed (speed only, results unchanged) */
typedef struct { uint64_t lo, hi; } mask;
static mask SLOTM[MAXSLOT][MAXEX];
static int SLOTDUP[MAXSLOT];                         /* an earlier slot with the same cells on every example, or -1 */
static inline mask cmask(const cell *c) { mask m = {0, 0}; for (int i = 0; i < c->len; i++) { int b = c->v[i] & 127; if (b < 64) m.lo |= 1ull << b; else m.hi |= 1ull << (b - 64); } return m; }
static inline int mwithin(mask a, mask b) { return !(a.lo & ~b.lo) && !(a.hi & ~b.hi); }
static inline int mhas(mask m, long x) { int b = (int)(x & 127); return b < 64 ? (int)(m.lo >> b & 1) : (int)(m.hi >> (b - 64) & 1); }
static int NPOOL = 0, RSLOT[NFTMAX], RKIND[NFTMAX];
static void gen_layout(void) {
    if (NSLOT) return;
    int k = 0, j = 0;
    SLOTF[k] = -1; SLOTT[k] = 0; SLOTNEED[k++] = 0;
    SLOTF[k] = -1; SLOTT[k] = 1; SLOTNEED[k++] = 1;
    for (int need = 0; need < 2; need++)
        for (int f = 0; f < NFUN; f++) if (T1[f] < 0 && T0[f] == need) { SLOTF[k] = f; SLOTT[k] = RT[f]; SLOTNEED[k++] = need; }
    NSLOT = k;
    for (int sl = 0; sl < NSLOT; sl++) {
        int nk = SLOTT[sl] == 0 ? NKS : NKN;
        for (int q = 0; q < nk; q++) { RSLOT[j] = sl; RKIND[j] = q; j++; }
    }
    NPOOL = j;
}
int xe_pool_size(void) { gen_layout(); return NPOOL; }
int xe_universal_size(void) { return NUNI; }
void xe_pool_layout(int *nslot, int *slotf, int *slott, int *slotneed, int *rslot, int *rkind) {
    gen_layout();
    *nslot = NSLOT;
    for (int i = 0; i < NSLOT; i++) { slotf[i] = SLOTF[i]; slott[i] = SLOTT[i]; slotneed[i] = SLOTNEED[i]; }
    for (int j = 0; j < NPOOL; j++) { rslot[j] = RSLOT[j]; rkind[j] = RKIND[j]; }
}
static void gen_task(void) {
    gen_layout();
    for (int sl = 0; sl < NSLOT; sl++) {
        SLOTOK[sl] = TT == SLOTNEED[sl];
        for (int e = 0; e < NEX && SLOTOK[sl]; e++) {
            const cell *y = (const cell *)(TARGET + 1 + (size_t)e * sizeof(cell));
            if (SLOTF[sl] < 0) SLOTC[sl][e] = *y;
            else if (!ap(SLOTF[sl], y, NULL, &SLOTC[sl][e])) SLOTOK[sl] = 0;
            if (SLOTOK[sl]) { SLOTSRT[sl][e] = SLOTC[sl][e]; isort(&SLOTSRT[sl][e]); SLOTM[sl][e] = cmask(&SLOTC[sl][e]); }
        }
        SLOTDUP[sl] = -1;
        for (int p = 0; p < sl && SLOTOK[sl] && SLOTDUP[sl] < 0; p++)
            if (SLOTOK[p] && SLOTT[p] == SLOTT[sl] && !memcmp(SLOTC[p], SLOTC[sl], (size_t)NEX * sizeof(cell))) SLOTDUP[sl] = p;
    }
}
/* the value type a comparison takes: sequence slot kinds 0-11 a sequence, 12-13 a number; number slot kinds 0-1 a
 * sequence, 2-7 a number */
static inline int kind_need(int ts, int q) { return ts == 0 ? (q < 12 ? 0 : 1) : (q < 2 ? 0 : 1); }
static float rel_one(int j, int tv, const cell *const *VC, const cell *VS) {
    int sl = RSLOT[j], q = RKIND[j];
    if (!SLOTOK[sl]) return -1.0f;
    int ts = SLOTT[sl];
    if (tv != kind_need(ts, q)) return -1.0f;
    float acc = 0;
    for (int e = 0; e < NEX; e++) {
        const cell *v = VC[e], *t = &SLOTC[sl][e];
        float h = 0;
        if (ts == 0 && tv == 0) {
            switch (q) {
            case 0: h = v->len == t->len && seq_eq(v->v, t->v, v->len); break;            /* equal */
            case 1: h = v->len == t->len; break;                                           /* same length */
            case 2: h = v->len == t->len && seq_eq(VS[e].v, SLOTSRT[sl][e].v, v->len); break;   /* same multiset */
            case 3: h = subset_set(v, t); break;                                           /* value's set within */
            case 4: h = subset_set(t, v); break;                                           /* value's set contains */
            case 5: h = is_prefix(v, t); break;                                            /* value a prefix */
            case 6: h = is_prefix(t, v); break;                                            /* value has the slot as prefix */
            case 7: h = is_suffix(v, t); break;
            case 8: h = is_suffix(t, v); break;
            case 9: h = align_eq(v, t); break;                                             /* share of equal positions */
            case 10: h = is_contig(v, t); break;                                           /* value a contiguous part */
            default: h = is_contig(t, v);                                                  /* value contains the slot */
            }
        } else if (ts == 0) {
            h = q == 12 ? has(t, v->v[0]) : v->v[0] == t->len;                             /* occurs in; is the length of */
        } else if (tv == 0) {
            h = q == 0 ? has(v, t->v[0]) : v->len == t->v[0];                               /* contains; length is */
        } else {
            long a = v->v[0], b = t->v[0];
            uint32_t ua = bits(a), ub = bits(b);
            switch (q) {
            case 2: h = a == b; break;
            case 3: h = a < b; break;
            case 4: h = a > b; break;
            case 5: h = (ua & ~ub) == 0; break;                                             /* value's bits within */
            case 6: h = (ub & ~ua) == 0; break;                                             /* value's bits contain */
            default: h = 1.0f - bitcount(ua ^ ub) / 32.0f;                                 /* share of equal bits */
            }
        }
        acc += h;
    }
    return acc / NEX;
}
/* every comparison of one slot at once (the same numbers as rel_one, summed over the examples in the same order);
 * need: which of the 22 kinds to compute (others -1); r[q] for the slot's kinds */
static uint8_t UNI_NEED[NKS + NKN];
static int UNI_LAZY = 0;
static void slot_rel(int sl, int tv, const cell *const *VC, const cell *VS, const mask *VM, const uint8_t *need, float *r) {
    int ts = SLOTT[sl], nk = ts == 0 ? NKS : NKN, k0 = ts == 0 ? 0 : NKS;
    float acc[NKS];
    int on[NKS];
    for (int q = 0; q < nk; q++) { r[q] = -1.0f; acc[q] = 0; on[q] = SLOTOK[sl] && tv == kind_need(ts, q) && need[k0 + q]; }
    if (!SLOTOK[sl]) return;
    for (int e = 0; e < NEX; e++) {
        const cell *v = VC[e], *t = &SLOTC[sl][e];
        if (ts == 0 && tv == 0) {
            int eqlen = v->len == t->len;
            if (on[0]) acc[0] += eqlen && seq_eq(v->v, t->v, v->len);
            if (on[1]) acc[1] += eqlen;
            if (on[2]) acc[2] += eqlen && seq_eq(VS[e].v, SLOTSRT[sl][e].v, v->len);
            if (on[3]) acc[3] += mwithin(VM[e], SLOTM[sl][e]) && subset_set(v, t);
            if (on[4]) acc[4] += mwithin(SLOTM[sl][e], VM[e]) && subset_set(t, v);
            if (on[5]) acc[5] += is_prefix(v, t);
            if (on[6]) acc[6] += is_prefix(t, v);
            if (on[7]) acc[7] += is_suffix(v, t);
            if (on[8]) acc[8] += is_suffix(t, v);
            if (on[9]) acc[9] += align_eq(v, t);
            if (on[10]) acc[10] += mwithin(VM[e], SLOTM[sl][e]) && is_contig(v, t);
            if (on[11]) acc[11] += mwithin(SLOTM[sl][e], VM[e]) && is_contig(t, v);
        } else if (ts == 0) {
            if (on[12]) acc[12] += mhas(SLOTM[sl][e], v->v[0]) && has(t, v->v[0]);
            if (on[13]) acc[13] += v->v[0] == t->len;
        } else if (tv == 0) {
            if (on[0]) acc[0] += mhas(VM[e], t->v[0]) && has(v, t->v[0]);
            if (on[1]) acc[1] += v->len == t->v[0];
        } else {
            long a = v->v[0], b = t->v[0];
            uint32_t ua = bits(a), ub = bits(b);
            if (on[2]) acc[2] += a == b;
            if (on[3]) acc[3] += a < b;
            if (on[4]) acc[4] += a > b;
            if (on[5]) acc[5] += (ua & ~ub) == 0;
            if (on[6]) acc[6] += (ub & ~ua) == 0;
            if (on[7]) acc[7] += 1.0f - bitcount(ua ^ ub) / 32.0f;
        }
    }
    for (int q = 0; q < nk; q++) if (on[q]) r[q] = acc[q] / NEX;
}
static const uint8_t NEED_ALL[NKS + NKN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
/* the whole pool (if pool != NULL) and the universal features (if x != NULL) of a value, one slot at a time */
static void all_rel(int tv, int fn, const cell *const *VC, const cell *VS, const uint8_t *need, float *pool, float *x) {
    mask VM[MAXEX];
    for (int e = 0; e < NEX; e++) VM[e] = tv == 0 ? cmask(VC[e]) : (mask){0, 0};
    float sum[NKS + NKN] = {0}; int cnt[NKS + NKN] = {0};
    if (x) for (int k = 0; k < NKS + NKN; k++) { x[3 * k] = -1.0f; x[3 * k + 1] = -1.0f; x[3 * k + 2] = -1.0f; }
    int j = 0;
    float R[MAXSLOT][NKS];
    for (int sl = 0; sl < NSLOT; sl++) {
        float *r = R[sl];
        int nk = SLOTT[sl] == 0 ? NKS : NKN, k0 = SLOTT[sl] == 0 ? 0 : NKS;
        if (SLOTDUP[sl] >= 0) memcpy(r, R[SLOTDUP[sl]], (size_t)nk * sizeof(float));   /* the same slot: the same numbers */
        else slot_rel(sl, tv, VC, VS, VM, need, r);
        for (int q = 0; q < nk; q++, j++) {
            if (pool) pool[j] = r[q];
            if (!x || r[q] < 0) continue;
            int k = k0 + q;
            if (SLOTF[sl] < 0) { x[3 * k] = r[q]; continue; }
            if (r[q] > x[3 * k + 1]) x[3 * k + 1] = r[q];
            sum[k] += r[q]; cnt[k]++;
        }
    }
    if (!x) return;
    for (int k = 0; k < NKS + NKN; k++) if (cnt[k]) x[3 * k + 2] = sum[k] / cnt[k];
    x[3 * (NKS + NKN)] = (float)tv; x[3 * (NKS + NKN) + 1] = (float)TT; x[3 * (NKS + NKN) + 2] = fn >= 0 ? (T1[fn] >= 0 ? 2.0f : 1.0f) : 0.0f;
}

static int feats(uint32_t id, int fn, float *x) {      /* returns the width */
    int tv = vtype(id), w = 0;
    const cell *vc[MAXEX]; cell vs[MAXEX];
    for (int e = 0; e < NEX; e++) { vc[e] = vcell(id, e); vs[e] = *vc[e]; if (tv == 0) isort(&vs[e]); }
    if (FEATMODE == 1) { all_rel(tv, fn, vc, vs, NEED_ALL, x, NULL); w = NPOOL; }
    else if (FEATMODE == 2) for (int i = 0; i < NSEL; i++) x[w++] = rel_one(SEL[i], tv, vc, vs);
    else {
        /* in a search with the scorer, only the kinds its trees read (the others are never looked at) */
        all_rel(tv, fn, vc, vs, (UNI_LAZY && USE_MODEL && !TRACE) ? UNI_NEED : NEED_ALL, NULL, x);
        return NUNI;
    }
    if (GEN_FN) x[w++] = (float)fn;
    return w;
}
/* for the checks: every relation (and the universal features) of a value given as cells, with the slots of the
 * last search */
void xe_rel_cells(int tv, const cell *v, int fn, float *pool, float *uni) {
    const cell *vc[MAXEX]; cell vs[MAXEX];
    for (int e = 0; e < NEX; e++) { vc[e] = v + e; vs[e] = v[e]; if (tv == 0) isort(&vs[e]); }
    all_rel(tv, fn, vc, vs, NEED_ALL, pool, uni);
}
/* the selected relations one by one (the path of FEATMODE 2), for the check */
void xe_rel_one_cells(int tv, const cell *v, float *pool) {
    const cell *vc[MAXEX]; cell vs[MAXEX];
    for (int e = 0; e < NEX; e++) { vc[e] = v + e; vs[e] = v[e]; if (tv == 0) isort(&vs[e]); }
    for (int j = 0; j < NPOOL; j++) pool[j] = rel_one(j, tv, vc, vs);
}
void xe_set_mode(int featmode, int gen_fn, int nsel, const int *sel) {
    gen_layout();
    FEATMODE = featmode; GEN_FN = gen_fn;
    NSEL = nsel > NPOOL ? NPOOL : nsel;
    for (int i = 0; i < NSEL; i++) SEL[i] = sel[i];
}
int xe_width(void) { gen_layout(); return FEATMODE == 3 ? NUNI : (FEATMODE == 1 ? NPOOL : NSEL) + GEN_FN; }

static double score(const float *x) {
    double z = T_INIT;
    for (int t = 0; t < NT; t++) {
        int node = T_ROOT[t];
        while (node >= 0) node = (double)x[T_FEAT[node]] <= T_THR[node] ? T_LEFT[node] : T_RIGHT[node];
        z += T_LEAF[T_LEAFOFF[t] + ~node];
    }
    return z;
}
void xe_set_model(int nt, const int *root, const int *leafoff, int nnode, const int *feat, const double *thr, const int *left, const int *right,
                  int nleaf, const float *leaf, double init) {
    NT = nt;
    T_ROOT = xr(realloc(T_ROOT, (nt ? nt : 1) * sizeof(int))); memcpy(T_ROOT, root, nt * sizeof(int));
    T_LEAFOFF = xr(realloc(T_LEAFOFF, (nt ? nt : 1) * sizeof(int))); memcpy(T_LEAFOFF, leafoff, nt * sizeof(int));
    T_FEAT = xr(realloc(T_FEAT, (nnode ? nnode : 1) * sizeof(int))); memcpy(T_FEAT, feat, nnode * sizeof(int));
    T_THR = xr(realloc(T_THR, (nnode ? nnode : 1) * sizeof(double))); memcpy(T_THR, thr, nnode * sizeof(double));
    T_LEFT = xr(realloc(T_LEFT, (nnode ? nnode : 1) * sizeof(int))); memcpy(T_LEFT, left, nnode * sizeof(int));
    T_RIGHT = xr(realloc(T_RIGHT, (nnode ? nnode : 1) * sizeof(int))); memcpy(T_RIGHT, right, nnode * sizeof(int));
    T_LEAF = xr(realloc(T_LEAF, (nleaf ? nleaf : 1) * sizeof(float))); memcpy(T_LEAF, leaf, nleaf * sizeof(float));
    T_INIT = init;
    for (int k = 0; k < NKS + NKN; k++) UNI_NEED[k] = 0;
    for (int i = 0; i < nnode; i++) if (feat[i] < 3 * (NKS + NKN)) UNI_NEED[feat[i] / 3] = 1;
}
void xe_set_lazy(int on) { UNI_LAZY = on; }
static int ALT_NEXT = 0;
void xe_set_alt(int on) { ALT_NEXT = on; }
/* the raw score of a feature vector (check against LightGBM) */
double xe_score(const float *x) { return NT ? score(x) : 0.0; }

/* ------------------------------------------------------------------------------------------- search */
static int g_try(int f, uint32_t a, uint32_t b, int binary, int reuse) {
    uint32_t u[2 * GA + 1]; int nu = 0;
    for (int i = 0; i < GN[a]; i++) u[nu++] = GD[a][i];
    if (binary) for (int i = 0; i < GN[b]; i++) if (!g_in(GD[b][i], a)) u[nu++] = GD[b][i];
    int lines = nu + 1;
    if (lines > MAXL) { NREJLINES++; LAST_REJ = 1; return over_rej() ? -1 : 0; }
    if (lines == MAXL && RT[f] != TT) { LAST_REJ = 1; return over_rej() ? -1 : 0; }
    LAST_REJ = 0;
    NEXEC++;
    if (over()) return -1;
    int last = lines == MAXL;
    if (!exec_line(f, a, b, REC, last)) return 0;
    if (last) { GFOUND = 1; GFF = f; GFA = a; GFB = b; GLINES = lines; return 1; }
    int isnew;
    uint32_t id = vs_intern(REC, &isnew);
    if (!isnew) {
        if (!(id < gcap && GN[id])) return 0;
        int fewer = nu + 1 < GN[id];
        NCHEAPER += fewer;
        /* study 29, DUPL 1: a value found again with fewer lines than its stored derivation is kept as a second
         * copy with the new derivation (the store points to the copy from then on). DUPL 2: also when it has as
         * many lines but other ones; DUPL 3: whenever its lines differ. */
        if (!DUPL) return 0;
        if (!fewer) {
            if (DUPL < 2 || (DUPL == 2 && nu + 1 > GN[id])) return 0;
            int same = nu + 1 == GN[id];
            for (int i = 0; i < nu && same; i++) same = g_in(u[i], id);
            if (same) return 0;
        }
        NDUP++;
        id = vs_copy_last(id);
    }
    g_fit();
    u[nu++] = id;
    GN[id] = (uint8_t)nu; LM[id] = 0; for (int i = 0; i < nu; i++) { GD[id][i] = u[i]; LM[id] |= 1ull << (u[i] & 63); }
    GFN[id] = (uint8_t)f; GPA[id][0] = (int32_t)a; GPA[id][1] = binary ? (int32_t)b : -1;
    int base = GCOST[f] + (reuse == 2 ? GBA[b] : GBA[a]) + (binary && !reuse ? GBA[b] : 0);
    if (base > 65000) base = 65000;
    GBA[id] = (uint16_t)base;
    if (!memcmp(REC, TARGET, 1 + (size_t)NFIT * sizeof(cell))) { GFOUND = 2; GFA = id; GLINES = nu; return 1; }
    int pen = 0;
    float x[NFTMAX];
    int width = 0;
    if (USE_MODEL || TRACE) width = feats(id, f, x);
    if (USE_MODEL) {
        double z = score(x);
        NSCORED++;
        double p = WPEN * (ZREF - z);
        pen = p <= 0 ? 0 : (p >= PMAX ? PMAX : (int)(p + 0.5));
    }
    if (TRACE) {
        int pos = 0;
        for (int k = 0; k < NPOS && !pos; k++) pos = !memcmp(REC, POSREC + (size_t)k * RS, RS);
        int keep = pos || (TNNEG < TCAPNEG && (TSEEN++ % TSTRIDE) == 0);
        if (keep && TN < TCAP) { memcpy(TX + (size_t)TN * width, x, (size_t)width * sizeof(float)); TY[TN++] = (int8_t)pos; if (!pos) TNNEG++; }
    }
    if (!ALT) {
        int pr = base + pen;
        if (pr < CURB) pr = CURB;
        if (nu < MAXL && nu <= GA && pr < MAXB) { GPR[id] = (uint16_t)pr; pool_add(pr, RT[f], id); }
    } else if (nu < MAXL && nu <= GA) {
        int p0 = base < CURBF[0] ? CURBF[0] : base, p1 = base + pen < CURBF[1] ? CURBF[1] : base + pen;
        if (p0 < MAXB) pool_addf(0, p0, RT[f], id);
        if (p1 < MAXB) pool_addf(1, p1, RT[f], id);
        GPR[id] = (uint16_t)(p1 < MAXB ? p1 : MAXB - 1);
    }
    return 0;
}
/* study 29, alternation (ALT): the plain order (family 0) and the scored order (family 1) each run their own loop
 * over buckets, in two threads that take turns holding one lock: a family runs for a slice of work (ALT_UNITS:
 * 8 per candidate run plus 1 per candidate looked at, so the turns are the same in every run), then hands over at
 * the head of a loop over candidates, where no shared scratch state is live. Both read and add to one
 * value store; a new value goes into both families' pools, at the bucket its own order gives it (at least the bucket
 * each family is on). A family that finds a program, or the time limit, ends both; a family that runs out leaves the
 * other to go on alone. (A first version alternated whole buckets in one thread; since a value's scored priority is
 * never below its plain one, the scored family then only met candidates the plain family had already run.) */
#define ALT_UNITS 32768
static pthread_mutex_t AM = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t AC = PTHREAD_COND_INITIALIZER;
static int TURN, AFIN[2], AQ[2], ABF[2], ADONE;
static long long YCOUNT, NSWITCH;
static long long SLICE_U0;
static inline long long alt_units(void) { return 8 * NEXEC + YCOUNT; }
static void alt_wait(int me) { while (TURN != me) pthread_cond_wait(&AC, &AM); FAM = me; SLICE_U0 = alt_units(); }
static inline int alt_yield(void) {
    if (!ALT || (++YCOUNT & 63)) return 0;
    if (alt_units() - SLICE_U0 < ALT_UNITS) return 0;
    int me = FAM;
    if (!AFIN[1 - me]) { NSWITCH++; TURN = 1 - me; pthread_cond_broadcast(&AC); alt_wait(me); }
    else SLICE_U0 = alt_units();
    return ADONE || STOP;
}
static int g_bucket(int B);
static void *alt_run(void *arg) {
    int me = (int)(intptr_t)arg, q = 0, B;
    pthread_mutex_lock(&AM);
    alt_wait(me);
    for (B = 1; B < MAXB; B++) {
        if (ADONE || STOP) { q = -1; break; }
        CURBF[me] = B;
        q = g_bucket(B);
        if (q) break;
    }
    CURBF[me] = B < MAXB ? B + 1 : MAXB;
    ABF[me] = B; AQ[me] = q; AFIN[me] = 1;
    if (q) ADONE = 1;
    TURN = 1 - me;
    pthread_cond_broadcast(&AC);
    pthread_mutex_unlock(&AM);
    return NULL;
}
static int g_bucket(int B) {
    for (int pi = 0; pi < NFUN; pi++) {
        int f = PERM[pi], c = GCOST[f];
        if (c > B) continue;
        int r = B - c;
        if (T1[f] < 0) {
            int t = T0[f];
            for (size_t i = 0; i < npool[r][t]; i++) { if (alt_yield()) return -1; int q = g_try(f, POOL[r][t][i], 0, 0, 0); if (q) return q; }
            continue;
        }
        int ta = T0[f], tb = T1[f];
        for (int place = 0; place < 2; place++) {
            if (COMM[f] && place == 1) break;
            int tbig = place == 0 ? ta : tb, tsmall = place == 0 ? tb : ta;
            for (size_t i = 0; i < npool[r][tbig]; i++) {
                if (alt_yield()) return -1;
                uint32_t a = POOL[r][tbig][i];
                for (int k = 0; k < GN[a]; k++) {
                    uint32_t b = GD[a][k];
                    if (vtype(b) != tsmall) continue;
                    int q = place == 0 ? g_try(f, a, b, 1, 1) : g_try(f, b, a, 1, 2);
                    if (q) return q;
                }
            }
        }
        int ttok = RT[f] == TT;
        for (int pa = 0; pa <= r; pa++) {
            int pb = r - pa;
            if (COMM[f] && pa > pb) continue;
            for (size_t i = 0; i < npool[pa][ta]; i++) {
                if (alt_yield()) return -1;
                uint32_t a = POOL[pa][ta][i];
                /* study 29. Pairs that reach g_try here have a not among b's lines and b not among a's, so the
                 * candidate has at least GN[a] + 2 and at least GN[b] + 2 lines when neither is an input. So a value
                 * with no room for one more line pairs only with inputs (pool 0; its own lines go by the reuse
                 * route), and for a computed a only the b's with room for one more line are looked at (a sub-list of
                 * the pool in the same order). Only pairs that g_try would reject unrun are left out. */
                if (PAIRF && GN[a] && pb > 0 && (GN[a] + 2 > MAXL || (GN[a] + 2 == MAXL && !ttok))) {
                    NROOMSKIP++;
                    if (over_rej()) return -1;
                    continue;
                }
                int k = (!PAIRF || !GN[a] || pb == 0) ? -1 : (ttok ? 0 : 1);
                for (size_t j = 0; j < (k < 0 ? npool[pb][tb] : nrpoolf[k][FAM][pb][tb]); j++) {
                    if (alt_yield()) return -1;
                    uint32_t b = k < 0 ? POOL[pb][tb][j] : RPOOLF[k][FAM][pb][tb][j];
                    NPAIRS++;
                    if (over_rej()) return -1;
#ifdef PROFREJ
                    int samp = (NPAIRS & 255) == 0; unsigned long long c0 = samp ? __rdtsc() : 0;
#define PROF_END(skipped) do { if (skipped) PAIR_SKIP++; if (samp) { unsigned long long dc = __rdtsc() - c0; if (skipped) { PR_CYC += dc; PR_N++; } else { PA_CYC += dc; PA_N++; } } } while (0)
#else
#define PROF_END(skipped) do { } while (0)
#endif
                    if (COMM[f] && pa == pb && b < a) { PROF_END(1); continue; }
                    if (PAIRF && !(LM[a] & LM[b])) {
                        /* no line in common (study 29): the candidate has GN[a] + GN[b] + 1 lines, so the pairs
                         * g_try would reject are skipped here without building the union */
                        int lines = GN[a] + GN[b] + 1;
                        if (lines > MAXL || (lines == MAXL && RT[f] != TT)) { NFASTSKIP++; PROF_END(1); continue; }
                    } else {
                        if ((GN[a] && g_in(b, a)) || (GN[b] && g_in(a, b))) { PROF_END(1); continue; }
                        if (GN[a] + GN[b] + 1 > MAXL + 4) { PROF_END(1); continue; }
                    }
                    int q = g_try(f, a, b, 1, 0);
                    PROF_END(LAST_REJ);
                    if (q) return q;
                }
            }
        }
    }
    return 0;
}
static void prog_out(long long *out) {
    uint32_t lines[2 * GA + 2]; int n = 0;
    if (GFOUND == 1) {
        for (int k = 0; k < 2; k++) {
            if (k == 1 && T1[GFF] < 0) break;
            uint32_t a = k ? GFB : GFA;
            for (int i = 0; i < GN[a]; i++) { int dup = 0; for (int j = 0; j < n; j++) dup |= lines[j] == GD[a][i]; if (!dup) lines[n++] = GD[a][i]; }
        }
    } else {
        for (int i = 0; i < GN[GFA]; i++) lines[n++] = GD[GFA][i];
    }
    for (int i = 1; i < n; i++) { uint32_t x = lines[i]; int j = i - 1; while (j >= 0 && lines[j] > x) { lines[j + 1] = lines[j]; j--; } lines[j + 1] = x; }
    int m = 0;
    #define GPOS(id) ({ int _p = -1; for (int _x = 0; _x < NIN; _x++) if (VARS[_x] == (uint32_t)(id)) _p = _x; for (int _j = 0; _j < n; _j++) if (lines[_j] == (uint32_t)(id)) _p = NIN + _j; _p; })
    for (int i = 0; i < n; i++) {
        uint32_t v = lines[i];
        out[8 + 3 * m] = GFN[v]; out[9 + 3 * m] = GPOS(GPA[v][0]); out[10 + 3 * m] = GPA[v][1] >= 0 ? GPOS(GPA[v][1]) : -1;
        m++;
    }
    if (GFOUND == 1) { out[8 + 3 * m] = GFF; out[9 + 3 * m] = GPOS(GFA); out[10 + 3 * m] = T1[GFF] >= 0 ? GPOS(GFB) : -1; m++; }
    out[0] = m;
}
/* out: [0] lines found (0 none), [1] executions, [2] executions at the fit, [5] stopped by a budget, [6] values stored,
 * [7] last bucket reached, [8..] the program (3 numbers a line), [40] values scored, [41] trace rows. */
int xe_search(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int maxl, const int *cost,
              int use_model, double wpen, double zref, int pmax, long long max_exec, double time_limit, const int *perm,
              int npos, const cell *pos_cells, const int8_t *pos_types, float *tx, int8_t *ty, int tcap, int tcapneg, int tstride,
              long long *out, double *cpu_out) {
    load(nin, in_types, in_cells, ttype, target, nex, nex, perm);
    g_fit();
#ifdef PROFREJ
    PR_CYC = PR_N = PA_CYC = PA_N = PAIR_SKIP = 0; unsigned long long TSC0 = __rdtsc();
#endif
    NEXEC = 0; NREJ = 0; NPAIRS = 0; NREJLINES = 0; MAXEXEC = max_exec; TLIM = time_limit; STOP = 0; T0CPU = cpu();
    MAXL = maxl > GL ? GL : maxl;
    for (int i = 0; i < NFUN; i++) GCOST[i] = cost ? (cost[i] < 1 ? 1 : cost[i]) : 1;
    USE_MODEL = use_model && NT > 0; WPEN = wpen; ZREF = zref; PMAX = pmax; NSCORED = 0;
    for (int fm = 0; fm < 2; fm++) for (int b = 0; b < MAXB; b++) {
        npoolf[fm][b][0] = npoolf[fm][b][1] = 0;
        for (int k = 0; k < 2; k++) nrpoolf[k][fm][b][0] = nrpoolf[k][fm][b][1] = 0;
    }
    FAM = 0; CURBF[0] = CURBF[1] = 0; NCHEAPER = NFASTSKIP = NROOMSKIP = NDUP = NSWITCH = 0;
    ALT = ALT_NEXT && USE_MODEL;
    for (int x = 0; x < NIN; x++) {
        uint32_t id = VARS[x]; GN[id] = 0; LM[id] = 0; GBA[id] = 0; GPR[id] = 0; GFN[id] = 255; GPA[id][0] = GPA[id][1] = -1;
        pool_addf(0, 0, vtype(id), id);
        if (ALT) pool_addf(1, 0, vtype(id), id);
    }
    gen_task();
    TRACE = tcap > 0; TN = TNNEG = TSEEN = 0; TCAP = tcap; TCAPNEG = tcapneg; TSTRIDE = tstride > 0 ? tstride : 1; TX = tx; TY = ty; NPOS = npos;
    if (TRACE) {
        POSREC = xr(realloc(POSREC, (size_t)(npos ? npos : 1) * RS));
        for (int k = 0; k < npos; k++) { POSREC[(size_t)k * RS] = (uint8_t)pos_types[k]; memcpy(POSREC + (size_t)k * RS + 1, pos_cells + (size_t)k * NEX, (size_t)NEX * sizeof(cell)); }
    }
    GFOUND = 0;
    int r = 0, B;
    if (!ALT) {
        for (B = 1; B < MAXB && !r; B++) {
            CURB = B;
            r = g_bucket(B);
            if (r) break;
        }
    } else {
        pthread_t th[2];
        TURN = 0; AFIN[0] = AFIN[1] = 0; ADONE = 0; YCOUNT = 0;
        CURBF[0] = CURBF[1] = 1;
        for (int fm = 0; fm < 2; fm++) pthread_create(&th[fm], NULL, alt_run, (void *)(intptr_t)fm);
        for (int fm = 0; fm < 2; fm++) pthread_join(th[fm], NULL);
        FAM = 0;
        r = GFOUND ? 1 : (STOP ? -1 : 0);
        B = ABF[1];
    }
    memset(out, 0, 64 * sizeof(long long));
    out[1] = NEXEC; out[5] = STOP; out[6] = (long long)nval; out[7] = B; out[40] = NSCORED; out[41] = TN; out[42] = NPAIRS; out[43] = NREJLINES;
    out[50] = NCHEAPER; out[51] = NFASTSKIP; out[53] = NROOMSKIP; out[54] = NDUP; out[55] = NSWITCH; out[52] = (r == 0 && !STOP);       /* out[52]: the search ran out without a fit */
#ifdef PROFREJ
    out[44] = (long long)PR_CYC; out[45] = (long long)PR_N; out[46] = (long long)PA_CYC; out[47] = (long long)PA_N; out[48] = (long long)PAIR_SKIP;
    out[49] = (long long)(__rdtsc() - TSC0);
#endif
    if (r == 1) { prog_out(out); out[2] = NEXEC; }
    *cpu_out = cpu() - T0CPU;
    return (int)out[0];
}
