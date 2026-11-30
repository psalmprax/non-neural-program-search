/* oeg.c - study 26: bottom-up search ordered by cost, with or without learned guidance.
 *
 * It includes oe.c (study 25) unchanged: the same values, interpreter, value store and budgets.
 *
 * Every stored value v has a cost bucket prio(v). A line f(a, b) is tried in bucket
 *   cost(f) + prio(a) + prio(b)        (b an input or a separate value; inputs have bucket 0)
 *   cost(f) + prio(a)                  (b an input or a value that a's lines already compute: a result reused)
 * and its value c, if new, is kept with
 *   base(c) = cost(f) + base(a) [+ base(b)]       (costs of the functions only)
 *   prio(c) = max(base(c) + pen(c), bucket)       (pen: the value scorer's penalty; never below the bucket)
 * so a value's penalty is not passed on to the values built from it (the non-accumulating cost of study 20).
 * Lines are counted exactly as in oe.c's bottom-up search: the set D(v) of values v's lines compute, shared ones
 * once; programs of at most maxl lines. A line of maxl lines is only compared with the target (example 0 first).
 * The first derivation found of a value is kept.
 *
 * With every cost(f) = 1 and no scorer this is a plain bottom-up search by size (arm "plain"). The guide sets
 * cost(f) from its probabilities (arm "guide"); the value scorer (64 small boosted trees, evaluated here in C on
 * 50 relations between a new value and the target) sets pen (arm "val"); both (arm "guide+val").
 *
 * Trace mode (training the scorer): the features of every new value that equals a line of the reference
 * program, and of every stride-th other new value up to a cap, are written out with their label.
 *
 * Build: gcc -O2 -shared -fPIC -o liboeg.so oeg.c -lm
 */
#include "oe.c"
#include <math.h>

#define GL 6                                        /* most lines of a program */
#define GA 5                                        /* most lines of a value kept as an argument */
#define MAXB 512
#define NFT 50

static int GCOST[NFUN];
static int MAXL = GL;
/* value scorer: trees as flat arrays (LightGBM order: internal nodes, leaves as ~index) */
static int NT = 0;
static int *T_ROOT = NULL, *T_FEAT = NULL, *T_LEFT = NULL, *T_RIGHT = NULL, *T_LEAFOFF = NULL;
static double *T_THR = NULL;
static float *T_LEAF = NULL;
static double T_INIT = 0.0, WPEN = 0.0, ZREF = 0.0;
static int PMAX = 0, USE_MODEL = 0;
static long long NSCORED;
/* per value */
static uint16_t *GPR = NULL, *GBA = NULL;
static uint8_t *GN = NULL, *GFN = NULL;
static int32_t (*GPA)[2] = NULL;
static uint32_t (*GD)[GA] = NULL;
static size_t gcap = 0;
static uint32_t *POOL[MAXB][2];
static size_t npool[MAXB][2], cappool[MAXB][2];
static int GFOUND, GFF, GLINES;
static uint32_t GFA, GFB;
static int CURB;
/* trace */
static int TRACE = 0, NPOS = 0, TSTRIDE = 1, TCAP = 0, TCAPNEG = 0;
static uint8_t *POSREC = NULL;
static float *TX = NULL;
static int8_t *TY = NULL;
static int TN = 0, TNNEG = 0, TSEEN = 0;
/* the best input on two relations (for the progress features) */
static float INBEST7, INBEST16;

static void g_fit(void) {
    if (gcap >= capval) return;
    gcap = capval;
    GPR = xr(realloc(GPR, gcap * sizeof(uint16_t))); GBA = xr(realloc(GBA, gcap * sizeof(uint16_t)));
    GN = xr(realloc(GN, gcap)); GFN = xr(realloc(GFN, gcap));
    GD = xr(realloc(GD, gcap * sizeof(*GD)));
    GPA = xr(realloc(GPA, gcap * sizeof(*GPA)));
}
static void pool_add(int b, int t, uint32_t id) {
    if (npool[b][t] == cappool[b][t]) { cappool[b][t] = cappool[b][t] ? 2 * cappool[b][t] : 256; POOL[b][t] = xr(realloc(POOL[b][t], cappool[b][t] * sizeof(uint32_t))); }
    POOL[b][t][npool[b][t]++] = id;
}
static inline int g_in(uint32_t x, uint32_t a) { for (int i = 0; i < GN[a]; i++) if (GD[a][i] == x) return 1; return 0; }

/* ------------------------------------------------------------------------------------------- features */
static int cmp8(const void *a, const void *b) { return (int)*(const int8_t *)a - (int)*(const int8_t *)b; }
static int has(const cell *c, int x) { for (int i = 0; i < c->len; i++) if (c->v[i] == x) return 1; return 0; }
static int is_prefix(const cell *p, const cell *s) { return p->len <= s->len && !memcmp(p->v, s->v, p->len); }
static int is_suffix(const cell *p, const cell *s) { return p->len <= s->len && !memcmp(p->v, s->v + s->len - p->len, p->len); }
static int is_contig(const cell *p, const cell *s) {
    if (p->len == 0) return 1;
    for (int i = 0; i + p->len <= s->len; i++) if (!memcmp(p->v, s->v + i, p->len)) return 1;
    return 0;
}
static int is_subseq(const cell *p, const cell *s) { int j = 0; for (int i = 0; i < s->len && j < p->len; i++) if (s->v[i] == p->v[j]) j++; return j == p->len; }
static int ms_eq(const cell *a, const cell *b) {
    if (a->len != b->len) return 0;
    int8_t x[MAXLEN], y[MAXLEN];
    memcpy(x, a->v, a->len); memcpy(y, b->v, b->len);
    qsort(x, a->len, 1, cmp8); qsort(y, b->len, 1, cmp8);
    return !memcmp(x, y, a->len);
}
static int subset_set(const cell *a, const cell *b) { for (int i = 0; i < a->len; i++) if (!has(b, a->v[i])) return 0; return 1; }
static float frac_in(const cell *y, const cell *v) { if (!y->len) return 1.0f; int k = 0; for (int i = 0; i < y->len; i++) k += has(v, y->v[i]); return (float)k / y->len; }
static float align_eq(const cell *a, const cell *b) {
    int m = a->len < b->len ? a->len : b->len, M = a->len > b->len ? a->len : b->len, k = 0;
    for (int i = 0; i < m; i++) k += a->v[i] == b->v[i];
    return M ? (float)k / M : 1.0f;
}
static int red(const cell *c, int r, int *out) {      /* 0 sum 1 max 2 min 3 first 4 last */
    if (r && !c->len) return 0;
    int s = 0;
    switch (r) {
    case 0: for (int i = 0; i < c->len; i++) s += c->v[i]; break;
    case 1: s = c->v[0]; for (int i = 1; i < c->len; i++) if (c->v[i] > s) s = c->v[i]; break;
    case 2: s = c->v[0]; for (int i = 1; i < c->len; i++) if (c->v[i] < s) s = c->v[i]; break;
    case 3: s = c->v[0]; break;
    default: s = c->v[c->len - 1];
    }
    *out = s; return 1;
}

static void feats_of(int tv, const cell *(*V)(int), float *x) {
    int ty = TT, n = NEX;
    for (int i = 0; i < NFT; i++) x[i] = -1.0f;
    float acc[NFT] = {0};
    for (int e = 0; e < n; e++) {
        const cell *v = V(e), *y = (const cell *)(TARGET + 1 + (size_t)e * sizeof(cell));
        if (tv == 0 && ty == 0) {
            acc[0] += v->len == y->len; acc[1] += v->len > y->len; acc[2] += v->len < y->len;
            acc[3] += v->len == y->len && !memcmp(v->v, y->v, v->len);
            acc[4] += ms_eq(v, y); acc[5] += subset_set(y, v); acc[6] += subset_set(v, y); acc[7] += frac_in(y, v);
            acc[8] += is_prefix(y, v); acc[9] += is_suffix(y, v); acc[10] += is_contig(y, v); acc[11] += is_subseq(y, v);
            acc[12] += is_prefix(v, y); acc[13] += is_suffix(v, y); acc[14] += is_subseq(v, y);
            int rev = v->len == y->len; for (int i = 0; rev && i < v->len; i++) rev = v->v[i] == y->v[v->len - 1 - i];
            acc[15] += rev; acc[16] += align_eq(v, y);
            int L = v->len == y->len && v->len > 0;
            int off = L; for (int i = 1; off && i < v->len; i++) off = (y->v[i] - v->v[i]) == (y->v[0] - v->v[0]);
            acc[17] += off;
            int mk = 0; static const int K[4] = {-1, 2, 3, 4};
            for (int k = 0; L && k < 4 && !mk; k++) { int ok = 1; for (int i = 0; ok && i < v->len; i++) ok = y->v[i] == K[k] * v->v[i]; mk = ok; }
            acc[18] += mk;
            int dk = 0;
            for (int k = 2; L && k <= 4 && !dk; k++) { int ok = 1; for (int i = 0; ok && i < v->len; i++) ok = y->v[i] == (int)fdiv(v->v[i], k); dk = ok; }
            acc[19] += dk;
            int so = 0; if (v->len == y->len) { int8_t s[MAXLEN]; memcpy(s, v->v, v->len); qsort(s, v->len, 1, cmp8); so = !memcmp(s, y->v, v->len); }
            acc[20] += so;
            for (int r = 0; r < 5; r++) { int a, b; acc[21 + r] += red(v, r, &a) && red(y, r, &b) && a == b; }
        } else if (tv == 1 && ty == 0) {
            int a = v->v[0], s;
            acc[26] += a == y->len; acc[27] += has(y, a);
            acc[28] += red(y, 3, &s) && s == a; acc[29] += red(y, 4, &s) && s == a; acc[30] += red(y, 0, &s) && s == a;
            acc[31] += red(y, 1, &s) && s == a; acc[32] += red(y, 2, &s) && s == a;
        } else if (tv == 0 && ty == 1) {
            int b = y->v[0], s;
            acc[33] += has(v, b); acc[34] += b == v->len; acc[35] += red(v, 0, &s) && s == b; acc[36] += red(v, 1, &s) && s == b;
            acc[37] += red(v, 2, &s) && s == b; acc[38] += red(v, 3, &s) && s == b; acc[39] += red(v, 4, &s) && s == b;
        } else {
            int a = v->v[0], b = y->v[0];
            acc[40] += a == b; acc[41] += abs(a - b) <= 2; acc[42] += (a > 0) == (b > 0) && (a < 0) == (b < 0);
        }
        acc[45] += ty == 0 ? y->len : 0; acc[46] += tv == 0 ? v->len : 0;
    }
    int lo, hi;
    if (tv == 0 && ty == 0) { lo = 0; hi = 26; } else if (tv == 1 && ty == 0) { lo = 26; hi = 33; } else if (tv == 0 && ty == 1) { lo = 33; hi = 40; } else { lo = 40; hi = 43; }
    for (int i = lo; i < hi; i++) x[i] = acc[i] / n;
    x[43] = tv; x[44] = ty; x[45] = ty == 0 ? acc[45] / n : -1; x[46] = tv == 0 ? acc[46] / n : -1;
    if (tv == 0 && ty == 0) { x[48] = x[7] - INBEST7; x[49] = x[16] - INBEST16; }
}
static uint32_t FEAT_ID;
static const cell *cell_of_id(int e) { return vcell(FEAT_ID, e); }
static void feats(uint32_t id, int fn, float *x) {
    FEAT_ID = id;
    feats_of(vtype(id), cell_of_id, x);
    x[47] = (float)fn;
}
static double score(const float *x) {
    double z = T_INIT;
    for (int t = 0; t < NT; t++) {
        int node = T_ROOT[t];
        while (node >= 0) node = (double)x[T_FEAT[node]] <= T_THR[node] ? T_LEFT[node] : T_RIGHT[node];   /* in double, as LightGBM */
        z += T_LEAF[T_LEAFOFF[t] + ~node];
    }
    return z;
}

/* model: per tree its root (node index, or ~leaf for a single leaf) and leaf offset; nodes and leaves flat */
void oeg_set_model(int nt, const int *root, const int *leafoff, int nnode, const int *feat, const double *thr, const int *left, const int *right,
                   int nleaf, const float *leaf, double init) {
    NT = nt;
    T_ROOT = xr(realloc(T_ROOT, nt * sizeof(int))); memcpy(T_ROOT, root, nt * sizeof(int));
    T_LEAFOFF = xr(realloc(T_LEAFOFF, nt * sizeof(int))); memcpy(T_LEAFOFF, leafoff, nt * sizeof(int));
    T_FEAT = xr(realloc(T_FEAT, nnode * sizeof(int))); memcpy(T_FEAT, feat, nnode * sizeof(int));
    T_THR = xr(realloc(T_THR, nnode * sizeof(double))); memcpy(T_THR, thr, nnode * sizeof(double));
    T_LEFT = xr(realloc(T_LEFT, nnode * sizeof(int))); memcpy(T_LEFT, left, nnode * sizeof(int));
    T_RIGHT = xr(realloc(T_RIGHT, nnode * sizeof(int))); memcpy(T_RIGHT, right, nnode * sizeof(int));
    T_LEAF = xr(realloc(T_LEAF, nleaf * sizeof(float))); memcpy(T_LEAF, leaf, nleaf * sizeof(float));
    T_INIT = init;
}
/* for the check against LightGBM: the features and the score of a value given as cells */
static const cell *EXT;
static const cell *cell_of_ext(int e) { return EXT + e; }
double oeg_score_cells(int tv, const cell *v, float *x) { EXT = v; feats_of(tv, cell_of_ext, x); x[47] = -1; return NT ? score(x) : 0.0; }

/* ------------------------------------------------------------------------------------------- search */
static int g_try(int f, uint32_t a, uint32_t b, int binary, int reuse) {
    /* reuse: 0 two separate values; 1 b is among a's lines; 2 a is among b's lines (only the cost differs) */
    uint32_t u[2 * GA + 1]; int nu = 0;
    for (int i = 0; i < GN[a]; i++) u[nu++] = GD[a][i];
    if (binary) for (int i = 0; i < GN[b]; i++) if (!g_in(GD[b][i], a)) u[nu++] = GD[b][i];
    int lines = nu + 1;
    if (lines > MAXL) return 0;                       /* too many lines: not run, not counted */
    if (lines == MAXL && RT[f] != TT) return 0;       /* a last line must have the output's type (as in oe.c); added after
                                                         the registration: a number and a one-element list have equal cells */
    NEXEC++;
    if (over()) return -1;
    int last = lines == MAXL;
    if (!exec_line(f, a, b, REC, last)) return 0;
    if (last) { GFOUND = 1; GFF = f; GFA = a; GFB = b; GLINES = lines; return 1; }
    int isnew;
    uint32_t id = vs_intern(REC, &isnew);
    if (!isnew) return 0;
    g_fit();
    u[nu++] = id;
    GN[id] = (uint8_t)nu; for (int i = 0; i < nu; i++) GD[id][i] = u[i];
    GFN[id] = (uint8_t)f; GPA[id][0] = (int32_t)a; GPA[id][1] = binary ? (int32_t)b : -1;
    int base = GCOST[f] + (reuse == 2 ? GBA[b] : GBA[a]) + (binary && !reuse ? GBA[b] : 0);
    if (base > 65000) base = 65000;
    GBA[id] = (uint16_t)base;
    if (!memcmp(REC, TARGET, 1 + (size_t)NFIT * sizeof(cell))) { GFOUND = 2; GFA = id; GLINES = nu; return 1; }
    int pen = 0;
    float x[NFT];
    int need_x = USE_MODEL || TRACE;
    if (need_x) feats(id, f, x);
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
        if (keep && TN < TCAP) { memcpy(TX + (size_t)TN * NFT, x, sizeof(x)); TY[TN++] = (int8_t)pos; if (!pos) TNNEG++; }
    }
    int pr = base + pen;
    if (pr < CURB) pr = CURB;
    if (nu < MAXL && nu <= GA && pr < MAXB) { GPR[id] = (uint16_t)pr; pool_add(pr, RT[f], id); }
    return 0;
}

static int g_bucket(int B) {
    for (int pi = 0; pi < NFUN; pi++) {
        int f = PERM[pi], c = GCOST[f];
        if (c > B) continue;
        int r = B - c;
        if (T1[f] < 0) {
            int t = T0[f];
            for (size_t i = 0; i < npool[r][t]; i++) { int q = g_try(f, POOL[r][t][i], 0, 0, 0); if (q) return q; }
            continue;
        }
        int ta = T0[f], tb = T1[f];
        /* a result reused: b is a value a's lines compute (a itself included) */
        for (int place = 0; place < 2; place++) {
            if (COMM[f] && place == 1) break;
            int tbig = place == 0 ? ta : tb, tsmall = place == 0 ? tb : ta;
            for (size_t i = 0; i < npool[r][tbig]; i++) {
                uint32_t a = POOL[r][tbig][i];
                for (int k = 0; k < GN[a]; k++) {
                    uint32_t b = GD[a][k];
                    if (vtype(b) != tsmall) continue;
                    int q = place == 0 ? g_try(f, a, b, 1, 1) : g_try(f, b, a, 1, 2);
                    if (q) return q;
                }
            }
        }
        /* two values of buckets that add up to r, neither containing the other */
        for (int pa = 0; pa <= r; pa++) {
            int pb = r - pa;
            if (COMM[f] && pa > pb) continue;
            for (size_t i = 0; i < npool[pa][ta]; i++) {
                uint32_t a = POOL[pa][ta][i];
                for (size_t j = 0; j < npool[pb][tb]; j++) {
                    uint32_t b = POOL[pb][tb][j];
                    if (COMM[f] && pa == pb && b < a) continue;
                    if ((GN[a] && g_in(b, a)) || (GN[b] && g_in(a, b))) continue;
                    if (GN[a] + GN[b] + 1 > MAXL + 4) continue;           /* cannot fit even with shared lines */
                    int q = g_try(f, a, b, 1, 0);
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
int oeg_search(int nin, const int8_t *in_types, const cell *in_cells, int ttype, const cell *target, int nex, int maxl, const int *cost,
               int use_model, double wpen, double zref, int pmax, long long max_exec, double time_limit, const int *perm,
               int npos, const cell *pos_cells, const int8_t *pos_types, float *tx, int8_t *ty, int tcap, int tcapneg, int tstride,
               long long *out, double *cpu_out) {
    load(nin, in_types, in_cells, ttype, target, nex, nex, perm);
    g_fit();
    NEXEC = 0; MAXEXEC = max_exec; TLIM = time_limit; STOP = 0; T0CPU = cpu();
    MAXL = maxl > GL ? GL : maxl;
    for (int i = 0; i < NFUN; i++) GCOST[i] = cost ? (cost[i] < 1 ? 1 : cost[i]) : 1;
    USE_MODEL = use_model && NT > 0; WPEN = wpen; ZREF = zref; PMAX = pmax; NSCORED = 0;
    for (int b = 0; b < MAXB; b++) npool[b][0] = npool[b][1] = 0;
    for (int x = 0; x < NIN; x++) { uint32_t id = VARS[x]; GN[id] = 0; GBA[id] = 0; GPR[id] = 0; GFN[id] = 255; GPA[id][0] = GPA[id][1] = -1; pool_add(0, vtype(id), id); }
    /* the best input on relations 7 and 16 (progress features) */
    INBEST7 = INBEST16 = 0;
    if (TT == 0) for (int x = 0; x < NIN; x++) if (vtype(VARS[x]) == 0) { float f[NFT]; feats(VARS[x], -1, f); if (f[7] > INBEST7) INBEST7 = f[7]; if (f[16] > INBEST16) INBEST16 = f[16]; }
    TRACE = tcap > 0; TN = TNNEG = TSEEN = 0; TCAP = tcap; TCAPNEG = tcapneg; TSTRIDE = tstride > 0 ? tstride : 1; TX = tx; TY = ty; NPOS = npos;
    if (TRACE) {
        POSREC = xr(realloc(POSREC, (size_t)(npos ? npos : 1) * RS));
        for (int k = 0; k < npos; k++) { POSREC[(size_t)k * RS] = (uint8_t)pos_types[k]; memcpy(POSREC + (size_t)k * RS + 1, pos_cells + (size_t)k * NEX, (size_t)NEX * sizeof(cell)); }
    }
    GFOUND = 0;
    int r = 0, B;
    for (B = 1; B < MAXB; B++) {
        CURB = B;
        r = g_bucket(B);
        if (r) break;
    }
    memset(out, 0, 64 * sizeof(long long));
    out[1] = NEXEC; out[5] = STOP; out[6] = (long long)nval; out[7] = B; out[40] = NSCORED; out[41] = TN;
    if (r == 1) { prog_out(out); out[2] = NEXEC; }
    *cpu_out = cpu() - T0CPU;
    return (int)out[0];
}
