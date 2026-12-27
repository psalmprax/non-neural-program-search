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

#include <setjmp.h>
/* out of memory: return to the entry point of the call (xe_search, xe_exact) with an error, after which every
 * growing array is freed (its size counters may no longer match it); outside such a call, abort */
static __thread jmp_buf *XJ = NULL;
static void free_growing(void);
/* ---- state: each group of globals below is a static instance in the default build, or lives in a context
 * (xe_new, xe_use, xe_free) reached through thread-local pointers with -DXE_REENTRANT, so that several searches can
 * run at once in different threads of one process. The vocabulary's own settings (xe_dom_setup) stay per process. */
#ifdef XE_REENTRANT
#define XGROUP(T, g, ...) static __thread T *g##_p __attribute__((tls_model("initial-exec")));
#define XG(g) (*g##_p)
#else
#define XGROUP(T, g, ...) static T g##_s = __VA_ARGS__;
#define XG(g) (g##_s)
#endif
typedef struct xe_ctx xe_ctx;
xe_ctx *xe_new(void);
void xe_use(xe_ctx *c);
void xe_free(xe_ctx *c);
#ifdef XE_REENTRANT
static __thread xe_ctx *XC_CUR __attribute__((tls_model("initial-exec")));
static __thread xe_ctx *XC_DEFAULT __attribute__((tls_model("initial-exec")));
#define XE_ENSURE() do { if (!XC_CUR) { if (!XC_DEFAULT) XC_DEFAULT = xe_new(); xe_use(XC_DEFAULT); } } while (0)
#else
#define XE_ENSURE() do { } while (0)
#endif
/* globals, group 0: MAXVALS, CAPHIT */
/* 0: no cap on the values stored */
typedef struct {
    long long MAXVALS;
    int CAPHIT;
} xg0_t;
static const xg0_t xg0_init = { .MAXVALS = 0, .CAPHIT = 0 };
XGROUP(xg0_t, xg0, { .MAXVALS = 0, .CAPHIT = 0 })
#define MAXVALS (XG(xg0).MAXVALS)
#define CAPHIT (XG(xg0).CAPHIT)
void xe_set_max_values(long long n) { XE_ENSURE(); MAXVALS = n > 0 ? n : 0; }
static void *xr(void *p) {
    if (!p) {
        if (XJ) longjmp(*XJ, 1);
        fprintf(stderr, "xe.c: out of memory\n"); abort();
    }
    return p;
}

#define MAXEX 24
/* a value's record: its type in byte 0, zero padding up to OFF, then its cells; OFF is the cells' alignment, so
 * every cell is aligned (with one-byte cells, as in the DeepCoder vocabulary, OFF is 1 and records are as before) */
#define OFF ((size_t)_Alignof(cell))
#define CRASH (-2)
#ifdef XE_LONG
#define MAXV 10          /* opt-in: at most two inputs + eight lines */
#else
#define MAXV 8
#endif

#define DOM_PART 1
#include DOM
#undef DOM_PART
typedef struct { ELEM len; ELEM v[MAXLEN]; } cell;
#define DOM_PART 2
#include DOM
#undef DOM_PART

/* for the parity check against the Python interpreter: one function on one example; 1 = a value, 0 = a crash */
int xe_apply(int f, const cell *a, const cell *b, cell *o) { XE_ENSURE(); return ap(f, a, T1[f] >= 0 ? b : NULL, o); }
int xe_nfun(void) { XE_ENSURE(); return NFUN; }
int xe_cellsize(void) { XE_ENSURE(); return (int)sizeof(cell); }
void xe_types(int8_t *rt, int8_t *t0, int8_t *t1, int8_t *comm) { XE_ENSURE();
    for (int f = 0; f < NFUN; f++) { rt[f] = RT[f]; t0[f] = T0[f]; t1[f] = T1[f]; comm[f] = COMM[f]; }
}

/* ------------------------------------------------------------------------------------------- value store */
/* globals, group 1: NEX, NFIT, RS, VAL, nval, capval, HT, htcap, HV */
typedef struct {
    int NEX;
    int NFIT;
    size_t RS;
    uint8_t *VAL;
    size_t nval;
    size_t capval;
    uint32_t *HT;
    size_t htcap;
    uint32_t *HV;
} xg1_t;
static const xg1_t xg1_init = { .NEX = 3, .NFIT = 3, .VAL = NULL, .nval = 0, .capval = 0, .HT = NULL, .htcap = 0, .HV = NULL };
XGROUP(xg1_t, xg1, { .NEX = 3, .NFIT = 3, .VAL = NULL, .nval = 0, .capval = 0, .HT = NULL, .htcap = 0, .HV = NULL })
#define NEX (XG(xg1).NEX)
#define NFIT (XG(xg1).NFIT)
#define RS (XG(xg1).RS)
#define VAL (XG(xg1).VAL)
#define nval (XG(xg1).nval)
#define capval (XG(xg1).capval)
#define HT (XG(xg1).HT)
#define htcap (XG(xg1).htcap)
/* HV: the low 32 bits of each value's hash (9 December, after Phase 1). The table used to grow by hashing every
 * stored value again, which at a million values of the integer-list language took several tenths of a second
 * with no look at the clock, so searches overran their time limit. With the hashes kept, every value lands in the
 * same slot as before (the table is never larger than 2^32 slots), so the searches are unchanged. */
#define HV (XG(xg1).HV)

static uint64_t hash_bytes(const uint8_t *p, size_t n) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h ^ (h >> 29);
}
static void vs_reset(void) {
    RS = OFF + (size_t)NEX * sizeof(cell);
    nval = 0;
    if (VAL && capval > (1u << 20)) { free(VAL); VAL = NULL; }
    if (!VAL) { capval = 1 << 16; VAL = xr(malloc(capval * RS)); }
    else VAL = xr(realloc(VAL, capval * RS));
    HV = xr(realloc(HV, capval * sizeof(uint32_t)));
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
        uint64_t h = HV[i] & (nc - 1);
        while (nt[h]) h = (h + 1) & (nc - 1);
        nt[h] = i + 1;
    }
    free(HT); HT = nt; htcap = nc;
}
/* globals, group 2: LAST_SLOT */
/* the table slot of the last value found by vs_intern */
typedef struct {
    uint64_t LAST_SLOT;
} xg2_t;
static const xg2_t xg2_init;
XGROUP(xg2_t, xg2, { 0 })
#define LAST_SLOT (XG(xg2).LAST_SLOT)
/* the value with this record, or -1 (nothing is added) */
static long long vs_find(const uint8_t *rec) {
    uint64_t h = hash_bytes(rec, RS) & (htcap - 1);
    while (HT[h]) {
        uint32_t id = HT[h] - 1;
        if (!memcmp(VAL + (size_t)id * RS, rec, RS)) return id;
        h = (h + 1) & (htcap - 1);
    }
    return -1;
}
static uint32_t vs_intern(const uint8_t *rec, int *isnew) {
    if (2 * (nval + 1) > htcap) vs_grow_table();
    uint64_t hf = hash_bytes(rec, RS), h = hf & (htcap - 1);
    while (HT[h]) {
        uint32_t id = HT[h] - 1;
        if (!memcmp(VAL + (size_t)id * RS, rec, RS)) { if (isnew) *isnew = 0; LAST_SLOT = h; return id; }
        h = (h + 1) & (htcap - 1);
    }
    if (nval == capval) { capval *= 2; VAL = xr(realloc(VAL, capval * RS)); HV = xr(realloc(HV, capval * sizeof(uint32_t))); }
    memcpy(VAL + nval * RS, rec, RS);
    HV[nval] = (uint32_t)hf;
    HT[h] = (uint32_t)(nval + 1);
    if (isnew) *isnew = 1;
    return (uint32_t)nval++;
}
/* study 29: a second copy of the value last found, which the table now points to (the first copy keeps its
 * derivation, so programs built on it stay valid) */
static uint32_t vs_copy_last(uint32_t id) {
    if (nval == capval) { capval *= 2; VAL = xr(realloc(VAL, capval * RS)); HV = xr(realloc(HV, capval * sizeof(uint32_t))); }
    memcpy(VAL + nval * RS, VAL + (size_t)id * RS, RS);
    HV[nval] = HV[id];
    HT[LAST_SLOT] = (uint32_t)(nval + 1);
    return (uint32_t)nval++;
}
static inline const cell *vcell(uint32_t id, int e) { return (const cell *)(VAL + (size_t)id * RS + OFF + (size_t)e * sizeof(cell)); }
static inline int vtype(uint32_t id) { return VAL[(size_t)id * RS]; }

/* ------------------------------------------------------------------------------------------- budgets */
/* globals, group 3: NEXEC, MAXEXEC, T0CPU, TLIM, STOP */
typedef struct {
    long long NEXEC;
    long long MAXEXEC;
    double T0CPU;
    double TLIM;
    int STOP;
} xg3_t;
static const xg3_t xg3_init;
XGROUP(xg3_t, xg3, { 0 })
#define NEXEC (XG(xg3).NEXEC)
#define MAXEXEC (XG(xg3).MAXEXEC)
#define T0CPU (XG(xg3).T0CPU)
#define TLIM (XG(xg3).TLIM)
#define STOP (XG(xg3).STOP)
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
/* globals, group 4: NREJ, NPAIRS, NREJLINES, LAST_REJ */
/* NPAIRS, NREJLINES: counted for the audit of study 28 (out[42], out[43]) */
typedef struct {
    long long NREJ;
    long long NPAIRS;
    long long NREJLINES;
    int LAST_REJ;
} xg4_t;
static const xg4_t xg4_init;
XGROUP(xg4_t, xg4, { 0 })
#define NREJ (XG(xg4).NREJ)
#define NPAIRS (XG(xg4).NPAIRS)
#define NREJLINES (XG(xg4).NREJLINES)
#define LAST_REJ (XG(xg4).LAST_REJ)
/* study 28 audit only, built with -DPROFREJ (never in the normal build): CPU cycles of one argument pair in 256, split
 * by whether the pair ran a line or was skipped or rejected without running one */
#ifdef PROFREJ
#include <x86intrin.h>
#endif
/* globals, group 5: PR_CYC, PR_N, PA_CYC, PA_N, PAIR_SKIP */
/* the cycle counts of -DPROFREJ (else unused) */
typedef struct {
    unsigned long long PR_CYC;
    unsigned long long PR_N;
    unsigned long long PA_CYC;
    unsigned long long PA_N;
    unsigned long long PAIR_SKIP;
} xg5_t;
static const xg5_t xg5_init;
XGROUP(xg5_t, xg5, { 0 })
#define PR_CYC (XG(xg5).PR_CYC)
#define PR_N (XG(xg5).PR_N)
#define PA_CYC (XG(xg5).PA_CYC)
#define PA_N (XG(xg5).PA_N)
#define PAIR_SKIP (XG(xg5).PAIR_SKIP)
static inline int over_rej(void) {
    if (STOP) return 1;
    if (TLIM > 0 && (++NREJ & 4095) == 0 && cpu() - T0CPU >= TLIM) { STOP = 1; return 1; }
    return 0;
}

/* ------------------------------------------------------------------------------------------- task */
/* globals, group 6: NIN, TT, TARGET, REC, PERM, VARS, VT, NV */
typedef struct {
    int NIN;
    int TT;
    uint8_t *TARGET;
    uint8_t *REC;
    int PERM[NFUN];
    uint32_t VARS[MAXV];
    int8_t VT[MAXV];
    int NV;
    const cell *MT_CELLS;   /* caller-owned sorted, unique target cell tuples */
    const int *MT_LENS;     /* additional suffix lines */
    int MT_COUNT, MT_NEX, MT_TOTAL, MT_HIT;
} xg6_t;
static const xg6_t xg6_init = { .TARGET = NULL, .REC = NULL };
XGROUP(xg6_t, xg6, { .TARGET = NULL, .REC = NULL })
#define NIN (XG(xg6).NIN)
#define TT (XG(xg6).TT)
#define TARGET (XG(xg6).TARGET)
#define REC (XG(xg6).REC)
#define PERM (XG(xg6).PERM)
#define VARS (XG(xg6).VARS)
#define VT (XG(xg6).VT)
#define NV (XG(xg6).NV)
#define MT_CELLS (XG(xg6).MT_CELLS)
#define MT_LENS (XG(xg6).MT_LENS)
#define MT_COUNT (XG(xg6).MT_COUNT)
#define MT_NEX (XG(xg6).MT_NEX)
#define MT_TOTAL (XG(xg6).MT_TOTAL)
#define MT_HIT (XG(xg6).MT_HIT)

/* Optional prefix target index. Caller retains both arrays until the search
 * returns and resets immediately after it. Stable native-cell byte ordering,
 * exact memcmp equality, no hash-collision acceptance. */
int xe_set_multitarget(const cell *targets, const int *lengths, int count, int nex, int total) { XE_ENSURE();
    MT_CELLS = NULL; MT_LENS = NULL; MT_COUNT = 0; MT_HIT = -1;
    if (count == 0) return 1;
    if (!targets || !lengths || count < 0 || count > 32768 || nex < 1 || nex > MAXEX || total < 1 || total > 8) return 0;
    size_t stride = (size_t)nex * sizeof(cell);
    for (int i = 0; i < count; i++) {
        if (lengths[i] < 0 || lengths[i] >= total) return 0;
        if (i && memcmp(targets + (size_t)(i - 1) * nex, targets + (size_t)i * nex, stride) >= 0) return 0;
    }
    MT_CELLS = targets; MT_LENS = lengths; MT_COUNT = count; MT_NEX = nex; MT_TOTAL = total;
    return 1;
}
static int mt_match(const uint8_t *rec, int lines) {
    if (!MT_COUNT || rec[0] != (uint8_t)TT) return -1;
    size_t stride = (size_t)NEX * sizeof(cell);
    int lo = 0, hi = MT_COUNT;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        int c = memcmp(rec + OFF, MT_CELLS + (size_t)mid * NEX, stride);
        if (c < 0) hi = mid;
        else if (c > 0) lo = mid + 1;
        else return lines + MT_LENS[mid] <= MT_TOTAL ? mid : -1;
    }
    return -1;
}

static int exec_line(int f, uint32_t a, uint32_t b, uint8_t *rec, int last) {
    rec[0] = (uint8_t)RT[f];
    cell *o = (cell *)(rec + OFF);
    for (int e = 0; e < NEX; e++) {
        const cell *ca = vcell(a, e), *cb = T1[f] >= 0 ? vcell(b, e) : NULL;
        int ok = ap(f, ca, cb, o + e);
        if (!ok) {
            if (e < NFIT) return 0;
            memset(o + e, 0, sizeof(cell)); o[e].len = CRASH;
        }
        if (last && e < NFIT && memcmp(o + e, TARGET + OFF + (size_t)e * sizeof(cell), sizeof(cell))) return 0;
    }
    return 1;
}

static void load(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int nfit, const int *perm) {
    NEX = nex; NFIT = nfit;
    vs_reset();
    NIN = nin; TT = ttype; NV = 0;
    free(TARGET); TARGET = xr(calloc(1, RS)); free(REC); REC = xr(calloc(1, RS));          /* calloc: zero padding */
    TARGET[0] = (uint8_t)ttype; memcpy(TARGET + OFF, target, (size_t)NEX * sizeof(cell));
    for (int j = 0; j < nin; j++) {
        uint8_t *r = xr(calloc(1, RS));
        r[0] = (uint8_t)in_types[j]; memcpy(r + OFF, in_cells + (size_t)j * NEX, (size_t)NEX * sizeof(cell));
        VARS[NV] = vs_intern(r, NULL); VT[NV] = in_types[j]; NV++;
        free(r);
    }
    for (int i = 0; i < NFUN; i++) PERM[i] = perm ? perm[i] : i;
}

/* ------------------------------------------------------------------------------------------- mode B / C (oe.c) */
typedef struct { uint8_t n, unused; uint32_t ids[MAXV - 2]; } skey;
/* globals, group 7: ST, stcap, nst */
typedef struct {
    skey *ST;
    size_t stcap;
    size_t nst;
} xg7_t;
static const xg7_t xg7_init = { .ST = NULL, .stcap = 0, .nst = 0 };
XGROUP(xg7_t, xg7, { .ST = NULL, .stcap = 0, .nst = 0 })
#define ST (XG(xg7).ST)
#define stcap (XG(xg7).stcap)
#define nst (XG(xg7).nst)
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
/* globals, group 8: PROG, BEST, BESTN, EXEC_AT_FIT, COUNT_MODE, FITS, nfits, capfits, REF_SEEN */
typedef struct {
    int PROG[MAXV][3];
    int BEST[MAXV][3];
    int BESTN;
    long long EXEC_AT_FIT;
    int COUNT_MODE;
    uint32_t *FITS;
    size_t nfits;
    size_t capfits;
    int REF_SEEN;
} xg8_t;
static const xg8_t xg8_init = { .FITS = NULL, .nfits = 0, .capfits = 0 };
XGROUP(xg8_t, xg8, { .FITS = NULL, .nfits = 0, .capfits = 0 })
#define PROG (XG(xg8).PROG)
#define BEST (XG(xg8).BEST)
#define BESTN (XG(xg8).BESTN)
#define EXEC_AT_FIT (XG(xg8).EXEC_AT_FIT)
#define COUNT_MODE (XG(xg8).COUNT_MODE)
#define FITS (XG(xg8).FITS)
#define nfits (XG(xg8).nfits)
#define capfits (XG(xg8).capfits)
#define REF_SEEN (XG(xg8).REF_SEEN)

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
        for (int i = 0; i < NV - NIN; i++) if (unused >> i & 1) { if (nneed == 2) return 0; need[nneed++] = NIN + i; }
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
             int maxd, int count, long long max_exec, double time_limit, const int *perm, long long *out, double *cpu_out) { XE_ENSURE();
    memset(out, 0, 64 * sizeof(long long));
    *cpu_out = 0.0;
    if (nin < 0 || nin > 2 || nex < 1 || nex > MAXEX || nfit < 1 || nfit > nex || maxd < 1 || maxd > MAXV - nin) { out[56] = 2; return -3; }
    jmp_buf jb;
    if (setjmp(jb)) { XJ = NULL; free_growing(); memset(out, 0, 64 * sizeof(long long)); out[56] = 1; return -2; }
    XJ = &jb;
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
    XJ = NULL;
    return BESTN;
}

/* ------------------------------------------------------------------------------------------- the search of oeg.c */
#ifdef XE_LONG
#define GL 8
#define GA 7
#else
#define GL 6
#define GA 5
#endif
#define MAXB 512
#define MAXSLOT (2 + NFUN)
#define NKS 14                                      /* comparisons of a sequence slot */
#define NKN 8                                       /* comparisons of a number slot */
#define NUNI (3 * (NKS + NKN) + 3)                  /* universal features */
#define NFTMAX (MAXSLOT * NKS + 8)

/* globals, group 9: GCOST, MAXL, NT, T_ROOT, T_FEAT, T_LEFT, T_RIGHT, T_LEAFOFF, T_THR, T_LEAF, T_INIT, WPEN, ZREF, PMAX, USE_MODEL, NSCORED, GPR, GBA, GN, GFN, GPA, GD, gcap, POOLF, npoolf, cappoolf, FAM */
/* the family g_bucket reads */
typedef struct {
    int GCOST[NFUN];
    int MAXL;
    int NT;
    int *T_ROOT;
    int *T_FEAT;
    int *T_LEFT;
    int *T_RIGHT;
    int *T_LEAFOFF;
    double *T_THR;
    float *T_LEAF;
    double T_INIT;
    double WPEN;
    double ZREF;
    int PMAX;
    int USE_MODEL;
    long long NSCORED;
    uint16_t *GPR;
    uint16_t *GBA;
    uint8_t *GN;
    uint8_t *GFN;
    int32_t (*GPA)[2];
    uint32_t (*GD)[GA];
    size_t gcap;
    uint32_t *POOLF[2][MAXB][2];
    size_t npoolf[2][MAXB][2];
    size_t cappoolf[2][MAXB][2];
    int FAM;
} xg9_t;
static const xg9_t xg9_init = { .MAXL = GL, .NT = 0, .T_ROOT = NULL, .T_FEAT = NULL, .T_LEFT = NULL, .T_RIGHT = NULL, .T_LEAFOFF = NULL, .T_THR = NULL, .T_LEAF = NULL, .T_INIT = 0.0, .WPEN = 0.0, .ZREF = 0.0, .PMAX = 0, .USE_MODEL = 0, .GPR = NULL, .GBA = NULL, .GN = NULL, .GFN = NULL, .GPA = NULL, .GD = NULL, .gcap = 0, .FAM = 0 };
XGROUP(xg9_t, xg9, { .MAXL = GL, .NT = 0, .T_ROOT = NULL, .T_FEAT = NULL, .T_LEFT = NULL, .T_RIGHT = NULL, .T_LEAFOFF = NULL, .T_THR = NULL, .T_LEAF = NULL, .T_INIT = 0.0, .WPEN = 0.0, .ZREF = 0.0, .PMAX = 0, .USE_MODEL = 0, .GPR = NULL, .GBA = NULL, .GN = NULL, .GFN = NULL, .GPA = NULL, .GD = NULL, .gcap = 0, .FAM = 0 })
#define GCOST (XG(xg9).GCOST)
#define MAXL (XG(xg9).MAXL)
#define NT (XG(xg9).NT)
#define T_ROOT (XG(xg9).T_ROOT)
#define T_FEAT (XG(xg9).T_FEAT)
#define T_LEFT (XG(xg9).T_LEFT)
#define T_RIGHT (XG(xg9).T_RIGHT)
#define T_LEAFOFF (XG(xg9).T_LEAFOFF)
#define T_THR (XG(xg9).T_THR)
#define T_LEAF (XG(xg9).T_LEAF)
#define T_INIT (XG(xg9).T_INIT)
#define WPEN (XG(xg9).WPEN)
#define ZREF (XG(xg9).ZREF)
#define PMAX (XG(xg9).PMAX)
#define USE_MODEL (XG(xg9).USE_MODEL)
#define NSCORED (XG(xg9).NSCORED)
#define GPR (XG(xg9).GPR)
#define GBA (XG(xg9).GBA)
#define GN (XG(xg9).GN)
#define GFN (XG(xg9).GFN)
#define GPA (XG(xg9).GPA)
#define GD (XG(xg9).GD)
#define gcap (XG(xg9).gcap)
#define POOLF (XG(xg9).POOLF)
#define npoolf (XG(xg9).npoolf)
#define cappoolf (XG(xg9).cappoolf)
#define FAM (XG(xg9).FAM)
#define POOL POOLF[FAM]
#define npool npoolf[FAM]
/* study 29: ALT alternates the plain order (family 0) and the scored order (family 1) over one value store (see
 * alt_run); LM: a 64-bit mask of each value's lines (bit = line id & 63), for the exact pair filter;
 * NCHEAPER: derivations dropped by the value store although they have fewer lines than the stored one */
/* globals, group 10: ALT, CURBF, LM, NCHEAPER, NFASTSKIP, NROOMSKIP, RPOOLF, nrpoolf, caprpoolf, PAIRF, DUPL, NDUP */
typedef struct {
    int ALT;
    int CURBF[2];
    uint64_t *LM;
    long long NCHEAPER;
    long long NFASTSKIP;
    long long NROOMSKIP;
    uint32_t *RPOOLF[2][2][MAXB][2];
    size_t nrpoolf[2][2][MAXB][2];
    size_t caprpoolf[2][2][MAXB][2];
    int PAIRF;
    int DUPL;
    long long NDUP;
} xg10_t;
static const xg10_t xg10_init = { .ALT = 0, .LM = NULL, .PAIRF = 1, .DUPL = 0 };
XGROUP(xg10_t, xg10, { .ALT = 0, .LM = NULL, .PAIRF = 1, .DUPL = 0 })
#define ALT (XG(xg10).ALT)
#define CURBF (XG(xg10).CURBF)
#define LM (XG(xg10).LM)
#define NCHEAPER (XG(xg10).NCHEAPER)
#define NFASTSKIP (XG(xg10).NFASTSKIP)
#define NROOMSKIP (XG(xg10).NROOMSKIP)
#define RPOOLF (XG(xg10).RPOOLF)
#define nrpoolf (XG(xg10).nrpoolf)
#define caprpoolf (XG(xg10).caprpoolf)
#define PAIRF (XG(xg10).PAIRF)
#define DUPL (XG(xg10).DUPL)
#define NDUP (XG(xg10).NDUP)
/* study 29: the values of each pool that have room for one more line (RPOOLF[0]: GN <= MAXL - 2, RPOOLF[1]:
 * GN <= MAXL - 3), in pool order; PAIRF = 0 turns the study 29 pair filters off (for the check) */
void xe_set_pairfilter(int on) { XE_ENSURE(); PAIRF = on; }
void xe_set_dupl(int on) { XE_ENSURE(); DUPL = on; }
/* globals, group 11: GFOUND, GFF, GLINES, GFA, GFB */
typedef struct {
    int GFOUND;
    int GFF;
    int GLINES;
    uint32_t GFA;
    uint32_t GFB;
} xg11_t;
static const xg11_t xg11_init;
XGROUP(xg11_t, xg11, { 0 })
#define GFOUND (XG(xg11).GFOUND)
#define GFF (XG(xg11).GFF)
#define GLINES (XG(xg11).GLINES)
#define GFA (XG(xg11).GFA)
#define GFB (XG(xg11).GFB)
#define CURB CURBF[FAM]
/* features: FEATMODE 1 every generated relation, 2 the selected ones, 3 the universal features; GEN_FN: the
 * function that made the value as one more input (modes 1 and 2) */
/* globals, group 12: FEATMODE, GEN_FN, NSEL, SEL, TRACE, NPOS, TSTRIDE, TCAP, TCAPNEG, POSREC, TX, TY, TN, TNNEG, TSEEN */
typedef struct {
    int FEATMODE;
    int GEN_FN;
    int NSEL;
    int SEL[NFTMAX];
    int TRACE;
    int NPOS;
    int TSTRIDE;
    int TCAP;
    int TCAPNEG;
    uint8_t *POSREC;
    float *TX;
    int8_t *TY;
    int TN;
    int TNNEG;
    int TSEEN;
} xg12_t;
static const xg12_t xg12_init = { .FEATMODE = 1, .GEN_FN = 1, .NSEL = 0, .TRACE = 0, .NPOS = 0, .TSTRIDE = 1, .TCAP = 0, .TCAPNEG = 0, .POSREC = NULL, .TX = NULL, .TY = NULL, .TN = 0, .TNNEG = 0, .TSEEN = 0 };
XGROUP(xg12_t, xg12, { .FEATMODE = 1, .GEN_FN = 1, .NSEL = 0, .TRACE = 0, .NPOS = 0, .TSTRIDE = 1, .TCAP = 0, .TCAPNEG = 0, .POSREC = NULL, .TX = NULL, .TY = NULL, .TN = 0, .TNNEG = 0, .TSEEN = 0 })
#define FEATMODE (XG(xg12).FEATMODE)
#define GEN_FN (XG(xg12).GEN_FN)
#define NSEL (XG(xg12).NSEL)
#define SEL (XG(xg12).SEL)
#define TRACE (XG(xg12).TRACE)
#define NPOS (XG(xg12).NPOS)
#define TSTRIDE (XG(xg12).TSTRIDE)
#define TCAP (XG(xg12).TCAP)
#define TCAPNEG (XG(xg12).TCAPNEG)
#define POSREC (XG(xg12).POSREC)
#define TX (XG(xg12).TX)
#define TY (XG(xg12).TY)
#define TN (XG(xg12).TN)
#define TNNEG (XG(xg12).TNNEG)
#define TSEEN (XG(xg12).TSEEN)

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
/* globals, group 13: NSLOT, SLOTF, SLOTT, SLOTNEED, SLOTOK, SLOTC, SLOTSRT */
typedef struct {
    int NSLOT;
    int SLOTF[MAXSLOT];
    int SLOTT[MAXSLOT];
    int SLOTNEED[MAXSLOT];
    int SLOTOK[MAXSLOT];
    cell SLOTC[MAXSLOT][MAXEX];
    cell SLOTSRT[MAXSLOT][MAXEX];
} xg13_t;
static const xg13_t xg13_init = { .NSLOT = 0 };
XGROUP(xg13_t, xg13, { .NSLOT = 0 })
#define NSLOT (XG(xg13).NSLOT)
#define SLOTF (XG(xg13).SLOTF)
#define SLOTT (XG(xg13).SLOTT)
#define SLOTNEED (XG(xg13).SLOTNEED)
#define SLOTOK (XG(xg13).SLOTOK)
#define SLOTC (XG(xg13).SLOTC)
#define SLOTSRT (XG(xg13).SLOTSRT)
/* a 128-bit filter of the elements of a sequence (element & 127): if a value's filter is not within the slot's, some
 * element of the value is not in the slot; only then is the exact test needed (speed only, results unchanged) */
typedef struct { uint64_t lo, hi; } mask;
/* globals, group 14: SLOTM, SLOTDUP */
/* an earlier slot with the same cells on every example, or -1 */
typedef struct {
    mask SLOTM[MAXSLOT][MAXEX];
    int SLOTDUP[MAXSLOT];
} xg14_t;
static const xg14_t xg14_init;
XGROUP(xg14_t, xg14, { 0 })
#define SLOTM (XG(xg14).SLOTM)
#define SLOTDUP (XG(xg14).SLOTDUP)
static inline mask cmask(const cell *c) { mask m = {0, 0}; for (int i = 0; i < c->len; i++) { int b = c->v[i] & 127; if (b < 64) m.lo |= 1ull << b; else m.hi |= 1ull << (b - 64); } return m; }
static inline int mwithin(mask a, mask b) { return !(a.lo & ~b.lo) && !(a.hi & ~b.hi); }
static inline int mhas(mask m, long x) { int b = (int)(x & 127); return b < 64 ? (int)(m.lo >> b & 1) : (int)(m.hi >> (b - 64) & 1); }
/* globals, group 15: NPOOL, RSLOT, RKIND */
typedef struct {
    int NPOOL;
    int RSLOT[NFTMAX];
    int RKIND[NFTMAX];
} xg15_t;
static const xg15_t xg15_init = { .NPOOL = 0 };
XGROUP(xg15_t, xg15, { .NPOOL = 0 })
#define NPOOL (XG(xg15).NPOOL)
#define RSLOT (XG(xg15).RSLOT)
#define RKIND (XG(xg15).RKIND)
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
int xe_pool_size(void) { XE_ENSURE(); gen_layout(); return NPOOL; }
int xe_universal_size(void) { XE_ENSURE(); return NUNI; }
void xe_pool_layout(int *nslot, int *slotf, int *slott, int *slotneed, int *rslot, int *rkind) { XE_ENSURE();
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
            const cell *y = (const cell *)(TARGET + OFF + (size_t)e * sizeof(cell));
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
/* globals, group 16: UNI_NEED, UNI_LAZY */
typedef struct {
    uint8_t UNI_NEED[NKS + NKN];
    int UNI_LAZY;
} xg16_t;
static const xg16_t xg16_init = { .UNI_LAZY = 0 };
XGROUP(xg16_t, xg16, { .UNI_LAZY = 0 })
#define UNI_NEED (XG(xg16).UNI_NEED)
#define UNI_LAZY (XG(xg16).UNI_LAZY)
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
void xe_rel_cells(int tv, const cell *v, int fn, float *pool, float *uni) { XE_ENSURE();
    const cell *vc[MAXEX]; cell vs[MAXEX];
    for (int e = 0; e < NEX; e++) { vc[e] = v + e; vs[e] = v[e]; if (tv == 0) isort(&vs[e]); }
    all_rel(tv, fn, vc, vs, NEED_ALL, pool, uni);
}
/* the selected relations one by one (the path of FEATMODE 2), for the check */
void xe_rel_one_cells(int tv, const cell *v, float *pool) { XE_ENSURE();
    const cell *vc[MAXEX]; cell vs[MAXEX];
    for (int e = 0; e < NEX; e++) { vc[e] = v + e; vs[e] = v[e]; if (tv == 0) isort(&vs[e]); }
    for (int j = 0; j < NPOOL; j++) pool[j] = rel_one(j, tv, vc, vs);
}
void xe_set_mode(int featmode, int gen_fn, int nsel, const int *sel) { XE_ENSURE();
    gen_layout();
    FEATMODE = featmode; GEN_FN = gen_fn;
    NSEL = nsel > NPOOL ? NPOOL : nsel;
    for (int i = 0; i < NSEL; i++) SEL[i] = sel[i];
}
int xe_width(void) { XE_ENSURE(); gen_layout(); return FEATMODE == 3 ? NUNI : (FEATMODE == 1 ? NPOOL : NSEL) + GEN_FN; }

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
                  int nleaf, const float *leaf, double init) { XE_ENSURE();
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
void xe_set_lazy(int on) { XE_ENSURE(); UNI_LAZY = on; }
/* globals, group 17: ALT_NEXT */
typedef struct {
    int ALT_NEXT;
} xg17_t;
static const xg17_t xg17_init = { .ALT_NEXT = 0 };
XGROUP(xg17_t, xg17, { .ALT_NEXT = 0 })
#define ALT_NEXT (XG(xg17).ALT_NEXT)
void xe_set_alt(int on) { XE_ENSURE(); ALT_NEXT = on; }
/* the raw score of a feature vector (check against LightGBM) */
double xe_score(const float *x) { XE_ENSURE(); return NT ? score(x) : 0.0; }

/* ------------------------------------------------------------------------------------------- search */
/* kill-test 2 (after study 29): partner look-up. For a function f whose last-line partner is unique (the
 * vocabulary's dom_partner: for bit-vectors b = y ^ a for XOR, y - a for ADD, a - y and y + a for SUB), each new
 * value a looks up the value b with f(a, b) = y (or f(b, a) = y) on every example in the store; if there is one and
 * the lines fit, the program is found at once. Off by default (xe_set_partner). */
typedef struct {
    int PARTNER;
    long long NPARTNERHIT;
#ifdef DOM_PARTNER_PROJECTION
    int projection_disabled;
    dom_projection *projection;
#endif
    uint8_t *PREC;
    size_t precsz;
    uint8_t *TCELLS;                                  /* trace: where to copy each kept value's record, or NULL */
} xgp_t;
static const xgp_t xgp_init = { .PARTNER = 0 };
XGROUP(xgp_t, xgp, { .PARTNER = 0 })
#define PARTNER (XG(xgp).PARTNER)
#define NPARTNERHIT (XG(xgp).NPARTNERHIT)
#define PREC (XG(xgp).PREC)
#define precsz (XG(xgp).precsz)
#define TCELLS (XG(xgp).TCELLS)
void xe_set_trace_cells(uint8_t *buf) { XE_ENSURE(); TCELLS = buf; }
size_t xe_record_size(void) { XE_ENSURE(); return RS; }
size_t xe_record_offset(void) { return OFF; }
void xe_set_partner(int on) { XE_ENSURE(); PARTNER = on; }
void xe_set_partner_projection(int on) {
#ifdef DOM_PARTNER_PROJECTION
    XE_ENSURE();
    XG(xgp).projection_disabled = !on;
#else
    (void)on;
#endif
}
#ifdef DOM_PARTNER_PROJECTION
static inline dom_projection *active_projection(void) {
    return XG(xgp).projection_disabled ? NULL : XG(xgp).projection;
}
static void reset_projection(void) {
    if (XG(xgp).projection_disabled) return;
    if (!XG(xgp).projection) XG(xgp).projection = malloc(sizeof(dom_projection));
    dom_projection *p = XG(xgp).projection;
    if (!p) return;  /* Optional index. Exact lookup still works. */
    memset(p, 0, sizeof(*p));
    p->target = dom_project((const cell *)(TARGET + OFF), NEX);
    for (size_t i = 0; i < nval; i++) dom_project_insert(p, vcell((uint32_t)i, 0), NEX);
}
#endif
static int partner_check(uint32_t a) {
#ifdef DOM_PARTNERS
#ifdef DOM_PARTNER_PROJECTION
    dom_projection *p = active_projection();
    dom_signature signature = {0};
    /* Insert before probing because both arguments can be the same value. */
    if (p) signature = dom_project_insert(p, vcell(a, 0), NEX);
#endif
    if (precsz < RS) { free(PREC); PREC = xr(calloc(1, RS)); precsz = RS; }
    for (int k = 0; k < NPARTNER; k++) {
        int f = PARTNER_F[k], role = PARTNER_ROLE[k];
        if (RT[f] != TT || vtype(a) != (role == 0 ? T0[f] : T1[f])) continue;
#ifdef DOM_PARTNER_PROJECTION
        if (p && !dom_partner_possible(p, k, signature)) continue;
#endif
        memset(PREC, 0, RS);
        PREC[0] = (uint8_t)(role == 0 ? T1[f] : T0[f]);
        cell *pc = (cell *)(PREC + OFF);
        int ok = 1;
        for (int e = 0; e < NEX && ok; e++) ok = dom_partner(k, (const cell *)(TARGET + OFF + (size_t)e * sizeof(cell)), vcell(a, e), pc + e);
        if (!ok) continue;
        long long fb = vs_find(PREC);
        if (fb < 0 || (size_t)fb >= gcap) continue;
        uint32_t b = (uint32_t)fb, u[2 * GA + 2];
        int nu = 0;
        for (int i = 0; i < GN[a]; i++) u[nu++] = GD[a][i];
        for (int i = 0; i < GN[b]; i++) { int dup = 0; for (int j = 0; j < nu; j++) dup |= u[j] == GD[b][i]; if (!dup) u[nu++] = GD[b][i]; }
        if (nu + 1 > MAXL) continue;
        uint32_t A = role == 0 ? a : b, B = role == 0 ? b : a;
        NEXEC++;
        if (!exec_line(f, A, B, REC, 1)) continue;          /* checked on the examples, as any last line */
        GFOUND = 1; GFF = f; GFA = A; GFB = B; GLINES = nu + 1; NPARTNERHIT++;
        return 1;
    }
#else
    (void)a;
#endif
    return 0;
}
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
    if (!exec_line(f, a, b, REC, last && !MT_COUNT)) return 0;
    if (MT_COUNT) {
        int hit = mt_match(REC, lines);
        if (hit >= 0) { MT_HIT = hit; GFOUND = 1; GFF = f; GFA = a; GFB = b; GLINES = lines; return 1; }
        if (last) return 0;
    } else if (last) { GFOUND = 1; GFF = f; GFA = a; GFB = b; GLINES = lines; return 1; }
    if (MAXVALS && (long long)nval >= MAXVALS) { CAPHIT = 1; STOP = 1; return -1; }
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
    if (!MT_COUNT && !memcmp(REC, TARGET, OFF + (size_t)NFIT * sizeof(cell))) { GFOUND = 2; GFA = id; GLINES = nu; return 1; }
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
        if (keep && TN < TCAP) {
            if (TCELLS) memcpy(TCELLS + (size_t)TN * RS, REC, RS);      /* the value itself (kill-test 1) */
            memcpy(TX + (size_t)TN * width, x, (size_t)width * sizeof(float)); TY[TN++] = (int8_t)pos; if (!pos) TNNEG++;
        }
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
    if (PARTNER) return partner_check(id);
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
/* globals, group 18: AM, AC, TURN, AFIN, AQ, ABF, ADONE, AERR, YCOUNT, NSWITCH, SLICE_U0 */
typedef struct {
    pthread_mutex_t AM;
    pthread_cond_t AC;
    int TURN;
    int AFIN[2];
    int AQ[2];
    int ABF[2];
    int ADONE;
    int AERR;
    long long YCOUNT;
    long long NSWITCH;
    long long SLICE_U0;
} xg18_t;
static const xg18_t xg18_init = { .AM = PTHREAD_MUTEX_INITIALIZER, .AC = PTHREAD_COND_INITIALIZER };
XGROUP(xg18_t, xg18, { .AM = PTHREAD_MUTEX_INITIALIZER, .AC = PTHREAD_COND_INITIALIZER })
#define AM (XG(xg18).AM)
#define AC (XG(xg18).AC)
#define TURN (XG(xg18).TURN)
#define AFIN (XG(xg18).AFIN)
#define AQ (XG(xg18).AQ)
#define ABF (XG(xg18).ABF)
#define ADONE (XG(xg18).ADONE)
#define AERR (XG(xg18).AERR)
#define YCOUNT (XG(xg18).YCOUNT)
#define NSWITCH (XG(xg18).NSWITCH)
#define SLICE_U0 (XG(xg18).SLICE_U0)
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
typedef struct { xe_ctx *c; int fam; } alt_arg;
static void *alt_run(void *arg) {
    const alt_arg *A = arg;
#ifdef XE_REENTRANT
    xe_use(A->c);                                    /* the family threads work in the caller's context */
#endif
    int me = A->fam;
    volatile int q = 0, B = 1;
    jmp_buf jb;
    pthread_mutex_lock(&AM);
    if (setjmp(jb)) { AERR = 1; q = -2; goto finish; }   /* out of memory in this family: both stop */
    XJ = &jb;
    alt_wait(me);
    for (B = 1; B < MAXB; B++) {
        if (ADONE || STOP) { q = -1; break; }
        CURBF[me] = B;
        q = g_bucket(B);
        if (q) break;
    }
finish:
    XJ = NULL;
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
/* a value's position in the program: an input, or a line */
static int gpos(uint32_t id, const uint32_t *lines, int n) {
    int p = -1;
    for (int x = 0; x < NIN; x++) if (VARS[x] == id) p = x;
    for (int j = 0; j < n; j++) if (lines[j] == id) p = NIN + j;
    return p;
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
#define GPOS(id) gpos((uint32_t)(id), lines, n)
    for (int i = 0; i < n; i++) {
        uint32_t v = lines[i];
        out[8 + 3 * m] = GFN[v]; out[9 + 3 * m] = GPOS(GPA[v][0]); out[10 + 3 * m] = GPA[v][1] >= 0 ? GPOS(GPA[v][1]) : -1;
        m++;
    }
    if (GFOUND == 1) { out[8 + 3 * m] = GFF; out[9 + 3 * m] = GPOS(GFA); out[10 + 3 * m] = T1[GFF] >= 0 ? GPOS(GFB) : -1; m++; }
    out[0] = m;
#undef GPOS
}
_Static_assert(8 + 3 * GL < 40, "out[]: the program would run into out[40]");
/* out: [0] lines found (0 none), [1] executions, [2] executions at the fit, [5] stopped by a budget, [6] values stored,
 * [7] last bucket reached, [8..] the program (3 numbers a line), [40] values scored, [41] trace rows. */
int xe_search(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int maxl, const int *cost,
              int use_model, double wpen, double zref, int pmax, long long max_exec, double time_limit, const int *perm,
              int npos, const cell *pos_cells, const int8_t *pos_types, float *tx, int8_t *ty, int tcap, int tcapneg, int tstride,
              long long *out, double *cpu_out) { XE_ENSURE();
    memset(out, 0, 64 * sizeof(long long));
    *cpu_out = 0.0;
    if (nin < 0 || nin > 2 || nex < 1 || nex > MAXEX || maxl < 1 || (MT_COUNT && (MT_NEX != nex || maxl > MT_TOTAL))) { out[56] = 2; return -3; }
    MT_HIT = -1;
    jmp_buf jb;
    if (setjmp(jb)) { XJ = NULL; free_growing(); memset(out, 0, 64 * sizeof(long long)); out[56] = 1; return -2; }
    XJ = &jb;
    load(nin, in_types, in_cells, ttype, target, nex, nex, perm);
    g_fit();
    CAPHIT = 0;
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
    FAM = 0; CURBF[0] = CURBF[1] = 0; NCHEAPER = NFASTSKIP = NROOMSKIP = NDUP = NSWITCH = 0; NPARTNERHIT = 0;
    ALT = ALT_NEXT && USE_MODEL;
#ifdef DOM_PARTNER_PROJECTION
    if (PARTNER) reset_projection();
#endif
    for (int x = 0; x < NIN; x++) {
        uint32_t id = VARS[x]; GN[id] = 0; LM[id] = 0; GBA[id] = 0; GPR[id] = 0; GFN[id] = 255; GPA[id][0] = GPA[id][1] = -1;
        pool_addf(0, 0, vtype(id), id);
        if (ALT) pool_addf(1, 0, vtype(id), id);
    }
    gen_task();
    TRACE = tcap > 0; TN = TNNEG = TSEEN = 0; TCAP = tcap; TCAPNEG = tcapneg; TSTRIDE = tstride > 0 ? tstride : 1; TX = tx; TY = ty; NPOS = npos;
    if (TRACE) {
        POSREC = xr(realloc(POSREC, (size_t)(npos ? npos : 1) * RS));
        memset(POSREC, 0, (size_t)(npos ? npos : 1) * RS);
        for (int k = 0; k < npos; k++) { POSREC[(size_t)k * RS] = (uint8_t)pos_types[k]; memcpy(POSREC + (size_t)k * RS + OFF, pos_cells + (size_t)k * NEX, (size_t)NEX * sizeof(cell)); }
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
        TURN = 0; AFIN[0] = AFIN[1] = 0; ADONE = 0; AERR = 0; YCOUNT = 0;
        CURBF[0] = CURBF[1] = 1;
        alt_arg targ[2];
        for (int fm = 0; fm < 2; fm++) {
#ifdef XE_REENTRANT
            targ[fm].c = XC_CUR;
#else
            targ[fm].c = NULL;
#endif
            targ[fm].fam = fm;
            pthread_create(&th[fm], NULL, alt_run, &targ[fm]);
        }
        for (int fm = 0; fm < 2; fm++) pthread_join(th[fm], NULL);
        FAM = 0;
        if (AERR) longjmp(jb, 1);                    /* a family ran out of memory */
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
    out[57] = CAPHIT; out[58] = NPARTNERHIT;                                  /* stopped by the cap on stored values */
#ifdef DOM_PARTNER_PROJECTION
    if (PARTNER && active_projection()) {
        out[59] = active_projection()->checks;
        out[60] = active_projection()->rejections;
    }
#endif
    if (r == 1) { prog_out(out); out[2] = NEXEC; }
    if (MT_COUNT) out[61] = MT_HIT + 1;
    *cpu_out = cpu() - T0CPU;
    XJ = NULL;
    return (int)out[0];
}

/* after running out of memory: free every growing array (size counters may no longer match their arrays); the
 * next call allocates them again. The scorer's trees are kept. */
static void free_growing(void) {
    free(VAL); VAL = NULL; capval = nval = 0;
    free(HT); HT = NULL; htcap = 0;
    free(HV); HV = NULL;
    free(ST); ST = NULL; stcap = nst = 0;
    free(FITS); FITS = NULL; capfits = nfits = 0;
    free(GPR); free(GBA); free(GN); free(GFN); free(GD); free(GPA); free(LM);
    GPR = GBA = NULL; GN = GFN = NULL; GD = NULL; GPA = NULL; LM = NULL; gcap = 0;
    for (int f = 0; f < 2; f++) for (int b = 0; b < MAXB; b++) for (int t = 0; t < 2; t++) {
        free(POOLF[f][b][t]); POOLF[f][b][t] = NULL; cappoolf[f][b][t] = npoolf[f][b][t] = 0;
        for (int k = 0; k < 2; k++) { free(RPOOLF[k][f][b][t]); RPOOLF[k][f][b][t] = NULL; caprpoolf[k][f][b][t] = nrpoolf[k][f][b][t] = 0; }
    }
    free(POSREC); POSREC = NULL;
    free(TARGET); TARGET = NULL; free(REC); REC = NULL;
    free(PREC); PREC = NULL; precsz = 0;
#ifdef DOM_PARTNER_PROJECTION
    free(XG(xgp).projection); XG(xgp).projection = NULL;
#endif
}

/* ---- contexts */
struct xe_ctx {
    xgp_t gp;
    xg0_t g0;
    xg1_t g1;
    xg2_t g2;
    xg3_t g3;
    xg4_t g4;
    xg5_t g5;
    xg6_t g6;
    xg7_t g7;
    xg8_t g8;
    xg9_t g9;
    xg10_t g10;
    xg11_t g11;
    xg12_t g12;
    xg13_t g13;
    xg14_t g14;
    xg15_t g15;
    xg16_t g16;
    xg17_t g17;
    xg18_t g18;
};
xe_ctx *xe_new(void) {
    xe_ctx *c = malloc(sizeof(xe_ctx));
    if (!c) return NULL;
    c->g0 = xg0_init;
    c->g1 = xg1_init;
    c->g2 = xg2_init;
    c->g3 = xg3_init;
    c->g4 = xg4_init;
    c->g5 = xg5_init;
    c->g6 = xg6_init;
    c->g7 = xg7_init;
    c->g8 = xg8_init;
    c->g9 = xg9_init;
    c->g10 = xg10_init;
    c->g11 = xg11_init;
    c->g12 = xg12_init;
    c->g13 = xg13_init;
    c->g14 = xg14_init;
    c->g15 = xg15_init;
    c->g16 = xg16_init;
    c->g17 = xg17_init;
    c->g18 = xg18_init;
    c->gp = xgp_init;
    return c;
}
#ifdef XE_REENTRANT
void xe_use(xe_ctx *c) {
    XC_CUR = c;
    xg0_p = c ? &c->g0 : NULL;
    xg1_p = c ? &c->g1 : NULL;
    xg2_p = c ? &c->g2 : NULL;
    xg3_p = c ? &c->g3 : NULL;
    xg4_p = c ? &c->g4 : NULL;
    xg5_p = c ? &c->g5 : NULL;
    xg6_p = c ? &c->g6 : NULL;
    xg7_p = c ? &c->g7 : NULL;
    xg8_p = c ? &c->g8 : NULL;
    xg9_p = c ? &c->g9 : NULL;
    xg10_p = c ? &c->g10 : NULL;
    xg11_p = c ? &c->g11 : NULL;
    xg12_p = c ? &c->g12 : NULL;
    xg13_p = c ? &c->g13 : NULL;
    xg14_p = c ? &c->g14 : NULL;
    xg15_p = c ? &c->g15 : NULL;
    xg16_p = c ? &c->g16 : NULL;
    xg17_p = c ? &c->g17 : NULL;
    xg18_p = c ? &c->g18 : NULL;
    xgp_p = c ? &c->gp : NULL;
}
#else
void xe_use(xe_ctx *c) { (void)c; }           /* one static context in this build */
#endif
/* frees a context made by xe_new and everything it holds; the calling thread then has no context */
void xe_free(xe_ctx *c) {
#ifdef XE_REENTRANT
    if (!c) return;
    xe_ctx *was = XC_CUR;
    xe_use(c);
    free_growing();
    free(T_ROOT); free(T_FEAT); free(T_LEFT); free(T_RIGHT); free(T_LEAFOFF); free(T_THR); free(T_LEAF);
    xe_use(was == c ? NULL : was);
    if (XC_DEFAULT == c) XC_DEFAULT = NULL;
    free(c);
#else
    free(c);
#endif
}
