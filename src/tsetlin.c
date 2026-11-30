/* A small multi-label Tsetlin machine (Granmo 2018), one binary machine per label, trained together.
 *
 * Literals: the B input bits followed by their negations (M = 2B). Each label has C clauses; even clauses
 * vote for the label, odd clauses against. Each clause holds M Tsetlin automata with states 1..2N; a
 * literal is included in the clause when its automaton's state is above N. Type I feedback (boosted true
 * positives) and Type II feedback as in the original paper. Included literals are also kept as bit masks
 * so that clause outputs cost M/64 word operations.
 *
 * Build: gcc -O3 -march=native -shared -fPIC -o libtsetlin.so tsetlin.c -lm
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint64_t rs = 88172645463325252ULL;
static inline uint64_t xr(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline double ur(void) { return ((xr() >> 11) + 0.5) * (1.0 / 9007199254740992.0); }

void tm_seed(uint64_t s) { rs = s ? s : 88172645463325252ULL; for (int i = 0; i < 20; i++) xr(); }

/* states: [L][C][M] int16; inc: [L][C][W] uint64; ninc: [L][C] int32 */
static inline int clause_out(const uint64_t *inc, const uint64_t *x, int W, int ninc, int training) {
    if (ninc == 0) return training;
    for (int w = 0; w < W; w++)
        if (inc[w] & ~x[w]) return 0;
    return 1;
}

static inline void set_state(int16_t *st, uint64_t *inc, int32_t *ninc, int k, int v, int N) {
    int was = st[k] > N, now = v > N;
    st[k] = (int16_t)v;
    if (was != now) {
        if (now) { inc[k >> 6] |= 1ULL << (k & 63); (*ninc)++; }
        else { inc[k >> 6] &= ~(1ULL << (k & 63)); (*ninc)--; }
    }
}

static void type1(int16_t *st, uint64_t *inc, int32_t *ninc, const uint8_t *lv, int M, int o, double s, int N, double lg) {
    if (o) {
        for (int k = 0; k < M; k++)                     /* boosted: true literals always reinforced */
            if (lv[k] && st[k] < 2 * N) set_state(st, inc, ninc, k, st[k] + 1, N);
    }
    /* each false literal (o = 1) or every literal (o = 0) is weakened with probability 1/s: geometric skips */
    for (long k = (long)floor(log(ur()) / lg); k < M; k += 1 + (long)floor(log(ur()) / lg)) {
        if (o && lv[k]) continue;
        if (st[k] > 1) set_state(st, inc, ninc, (int)k, st[k] - 1, N);
    }
    (void)s;
}

static void type2(int16_t *st, uint64_t *inc, int32_t *ninc, const uint8_t *lv, int M, int o, int N) {
    if (!o) return;
    for (int k = 0; k < M; k++)                         /* false, excluded literals move towards inclusion */
        if (!lv[k] && st[k] <= N) set_state(st, inc, ninc, k, st[k] + 1, N);
}

/* One epoch over the samples in `order`. x: [n][W] packed literals; lv: [n][M] literal values; y: [n][L]. */
void tm_epoch(int n, const int32_t *order, const uint64_t *x, const uint8_t *lv, const uint8_t *y,
              int L, int C, int M, int W, int T, double s, int N,
              int16_t *states, uint64_t *inc, int32_t *ninc) {
    double lg = log(1.0 - 1.0 / s);
    int o[4096];
    if (C > 4096) { fprintf(stderr, "tsetlin.c: at most 4096 clauses\n"); abort(); }
    for (int ii = 0; ii < n; ii++) {
        int i = order[ii];
        const uint64_t *xi = x + (long)i * W;
        const uint8_t *li = lv + (long)i * M;
        for (int l = 0; l < L; l++) {
            int v = 0;
            for (int c = 0; c < C; c++) {
                long lc = (long)l * C + c;
                o[c] = clause_out(inc + lc * W, xi, W, ninc[lc], 1);
                v += (c & 1) ? -o[c] : o[c];
            }
            if (v > T) v = T;
            if (v < -T) v = -T;
            int yl = y[(long)i * L + l];
            double p = yl ? (T - v) / (2.0 * T) : (T + v) / (2.0 * T);
            for (int c = 0; c < C; c++) {
                if (ur() >= p) continue;
                long lc = (long)l * C + c;
                int16_t *st = states + lc * M;
                uint64_t *ic = inc + lc * W;
                int pos = !(c & 1);
                if (pos == yl) type1(st, ic, ninc + lc, li, M, o[c], s, N, lg);
                else type2(st, ic, ninc + lc, li, M, o[c], N);
            }
        }
    }
}

/* Class sums (votes) for prediction: empty clauses output 0. out: [n][L] int32 */
void tm_score(int n, const uint64_t *x, int L, int C, int W, const uint64_t *inc, const int32_t *ninc, int32_t *out) {
    for (int i = 0; i < n; i++) {
        const uint64_t *xi = x + (long)i * W;
        for (int l = 0; l < L; l++) {
            int v = 0;
            for (int c = 0; c < C; c++) {
                long lc = (long)l * C + c;
                int oc = clause_out(inc + lc * W, xi, W, ninc[lc], 0);
                v += (c & 1) ? -oc : oc;
            }
            out[(long)i * L + l] = v;
        }
    }
}
