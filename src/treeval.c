/* treeval.c - evaluate a boosted-tree ensemble for one row (study 20).
 * The trees are flattened by distsearch.flatten: node i tests x[feat[i]] <= thr[i] and goes to left[i] or
 * right[i]; a negative child c is leaf number -c - 1 of the same tree. Returns the raw score (the logit).
 * Build: gcc -O3 -shared -fPIC -o libtreeval.so treeval.c
 */
#include <stdint.h>

double trees_raw(const int32_t *feat, const double *thr, const int32_t *left, const int32_t *right, const double *leaf,
                 const int32_t *node0, const int32_t *leaf0, int n_trees, const double *x) {
    double s = 0;
    for (int t = 0; t < n_trees; t++) {
        const int32_t n0 = node0[t], l0 = leaf0[t];
        if (node0[t + 1] == n0) { s += leaf[l0]; continue; }        /* a tree that is a single leaf */
        int32_t i = 0;
        for (;;) {
            int32_t k = n0 + i;
            int32_t c = x[feat[k]] <= thr[k] ? left[k] : right[k];
            if (c < 0) { s += leaf[l0 + (-c - 1)]; break; }
            i = c;
        }
    }
    return s;
}

/* One state of the search: best = the parent's best relation per slot, last = the new variable's relations (-1 in
 * the slots that do not apply to it). Writes the child's best relations to best_out and its feature vector
 * (best, last, facts) to x; returns the raw score of the ensemble, or 0 when there are no trees. */
double state_eval(const int32_t *feat, const double *thr, const int32_t *left, const int32_t *right, const double *leaf,
                  const int32_t *node0, const int32_t *leaf0, int n_trees, const double *best, const double *last,
                  const double *facts, int nrel, int nfacts, double *best_out, double *x) {
    for (int i = 0; i < nrel; i++) {
        double b = best[i] > last[i] ? best[i] : last[i];
        best_out[i] = b; x[i] = b; x[nrel + i] = last[i];
    }
    for (int i = 0; i < nfacts; i++) x[2 * nrel + i] = facts[i];
    return n_trees > 0 ? trees_raw(feat, thr, left, right, leaf, node0, leaf0, n_trees, x) : 0.0;
}
