/* relkern.c - graded relations between one value and the (transformed) target, for study 22.
 *
 * The same numbers as genrel.GradedFeaturizer for relations that transform only the target:
 *   kind 0  EQ r     share of the examples in which r(T(target)) == r(x)
 *   kind 1  LT r     share of the examples in which r(T(target)) <  r(x)
 *   kind 2  CONST r  r(T(target)) - r(x) is the same in every example (1 or 0)
 *   kind 3  LREL k   share of the examples in which T(target) is equal to / a prefix / a suffix / a subsequence /
 *                    a sub-multiset / a subset of x
 *   kind 4  LENR     mean over the examples of min(len(T(target)) / len(x), 2) / 2, 0 where x is empty
 *   kind 5  given    a number computed once per task (facts about the target alone)
 * r: 0 length, 1 sum, 2 minimum, 3 maximum, 4 first, 5 last (all 0 for an empty list).
 * A list of example e is the slice off[e] .. off[e+1] of a flat int64 array; the transformed targets of all needed
 * transforms follow one another: transform t, example e -> toff[t * n_ex + e].
 * Build: gcc -O3 -shared -fPIC -o librelkern.so relkern.c
 */
#include <stdint.h>

static void reduce6(const int64_t *l, int n, int64_t *r) {
    if (n == 0) { for (int i = 0; i < 6; i++) r[i] = 0; return; }
    int64_t s = 0, mn = l[0], mx = l[0];
    for (int i = 0; i < n; i++) { s += l[i]; if (l[i] < mn) mn = l[i]; if (l[i] > mx) mx = l[i]; }
    r[0] = n; r[1] = s; r[2] = mn; r[3] = mx; r[4] = l[0]; r[5] = l[n - 1];
}

/* reducers of every list: out[6 * i] for list i */
void rk_reduce(const int64_t *vals, const int32_t *off, int n_lists, int64_t *out) {
    for (int i = 0; i < n_lists; i++) reduce6(vals + off[i], off[i + 1] - off[i], out + 6 * i);
}

static int count(const int64_t *l, int n, int64_t v) {
    int c = 0;
    for (int i = 0; i < n; i++) c += l[i] == v;
    return c;
}

/* is t (length nt) in relation k to c (length nc)? */
static int lrel(int k, const int64_t *c, int nc, const int64_t *t, int nt) {
    switch (k) {
    case 0:
        if (nc != nt) return 0;
        for (int i = 0; i < nt; i++) if (c[i] != t[i]) return 0;
        return 1;
    case 1:
        if (nt > nc) return 0;
        for (int i = 0; i < nt; i++) if (c[i] != t[i]) return 0;
        return 1;
    case 2:
        if (nt > nc) return 0;
        for (int i = 0; i < nt; i++) if (c[nc - nt + i] != t[i]) return 0;
        return 1;
    case 3: {
        int j = 0;
        for (int i = 0; i < nt; i++) {
            while (j < nc && c[j] != t[i]) j++;
            if (j == nc) return 0;
            j++;
        }
        return 1;
    }
    case 4:
        for (int i = 0; i < nt; i++) if (count(t, nt, t[i]) > count(c, nc, t[i])) return 0;
        return 1;
    default:
        for (int i = 0; i < nt; i++) if (count(c, nc, t[i]) == 0) return 0;
        return 1;
    }
}

void rk_vector(int n_ex, const int64_t *x, const int32_t *xoff, const int64_t *tvals, const int32_t *toff, const int64_t *tred,
               int n_spec, const int32_t *kind, const int32_t *a, const int32_t *ti, const double *given, double *out) {
    int64_t xr[6 * 16];
    if (n_ex > 16) n_ex = 16;
    for (int e = 0; e < n_ex; e++) reduce6(x + xoff[e], xoff[e + 1] - xoff[e], xr + 6 * e);
    for (int j = 0; j < n_spec; j++) {
        const int t = ti[j], r = a[j];
        const int64_t *tr = tred + 6 * (int64_t)t * n_ex;
        double v = 0;
        switch (kind[j]) {
        case 0: { int c = 0; for (int e = 0; e < n_ex; e++) c += tr[6 * e + r] == xr[6 * e + r]; v = (double)c / n_ex; break; }
        case 1: { int c = 0; for (int e = 0; e < n_ex; e++) c += tr[6 * e + r] < xr[6 * e + r]; v = (double)c / n_ex; break; }
        case 2: {
            const int64_t d0 = tr[r] - xr[r];
            v = 1.0;
            for (int e = 1; e < n_ex; e++) if (tr[6 * e + r] - xr[6 * e + r] != d0) { v = 0.0; break; }
            break;
        }
        case 3: {
            int c = 0;
            for (int e = 0; e < n_ex; e++) {
                const int32_t o = toff[t * n_ex + e];
                c += lrel(r, x + xoff[e], xoff[e + 1] - xoff[e], tvals + o, toff[t * n_ex + e + 1] - o);
            }
            v = (double)c / n_ex;
            break;
        }
        case 4: {
            double s = 0;
            for (int e = 0; e < n_ex; e++) {
                const int nc = xoff[e + 1] - xoff[e], nt = toff[t * n_ex + e + 1] - toff[t * n_ex + e];
                if (nc) { double q = (double)nt / nc; s += q < 2.0 ? q : 2.0; }
            }
            v = s / (2 * n_ex);
            break;
        }
        default: v = given[j];
        }
        out[j] = v;
    }
}
