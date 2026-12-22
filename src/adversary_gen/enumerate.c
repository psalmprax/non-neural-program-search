/* Orderly enumeration of the canonical structures of a signature at size n.

   A structure is its encoding: all tables concatenated in declared symbol
   order, each in row-major order of the argument tuple.  A permutation s of
   the carrier maps a structure S to S^s with S^s_f(t) = s(S_f(s^-1(t))).  The
   canonical structure of an orbit is its lexicographically smallest
   encoding.

   Encodings are built position by position, values in increasing order, so
   complete structures arrive in increasing lexicographic order.  For every
   permutation s that is still "undecided" (S^s and S agree on every position
   compared so far) the comparison is continued as far as the assigned prefix
   determines both S[i] and S^s[i] = s(S[src_s[i]]).  If S^s is found smaller
   at the first difference, no completion of the prefix is canonical and the
   prefix is pruned; if larger, s is dropped for the whole subtree.  At a
   complete structure every remaining comparison is finished, so the
   structure is canonical exactly when it was not pruned there. */
#include "advgen.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int next_perm(int *a, int n)
{
    int i = n - 2, j, t;
    while (i >= 0 && a[i] >= a[i + 1])
        i--;
    if (i < 0)
        return 0;
    j = n - 1;
    while (a[j] <= a[i])
        j--;
    t = a[i];
    a[i] = a[j];
    a[j] = t;
    for (i = i + 1, j = n - 1; i < j; ++i, --j) {
        t = a[i];
        a[i] = a[j];
        a[j] = t;
    }
    return 1;
}

int ag_enumerate(int nsyms, const int *arity, int n, AgEnumCb cb, void *ud, AgEnumStats *st,
                 char *err, size_t errsz)
{
    int64_t N = 0, nperm = 1, q;
    int off[AG_MAX_SYMS], s, i, k, pos;
    uint8_t *sigma = NULL, *S = NULL;
    uint16_t *src = NULL, *prog = NULL;
    uint32_t *und = NULL;
    int64_t *cnt = NULL;
    int *val = NULL;

    st->canonical = 0;
    st->stopped = 0;
    if (n < 1 || n > AG_ENUM_MAX_N) {
        snprintf(err, errsz, "size %d is outside the enumerator's range 1..%d", n, AG_ENUM_MAX_N);
        return -1;
    }
    for (s = 0; s < nsyms; ++s) {
        int64_t sz = 1;
        for (k = 0; k < arity[s]; ++k)
            sz *= n;
        off[s] = (int)N;
        N += sz;
    }
    if (N > 65535) {
        snprintf(err, errsz, "a structure of %lld table entries is too large to enumerate", (long long)N);
        return -1;
    }
    for (i = 2; i <= n; ++i)
        nperm *= i;
    nperm -= 1; /* the identity is never smaller */
    if ((double)(N + 1) * (double)nperm * 6.0 + (double)nperm * (double)(2 * N + n) > 2e9) {
        snprintf(err, errsz, "enumeration at size %d would need more than 2 GB", n);
        return -1;
    }

    S = ag_calloc((size_t)(N > 0 ? N : 1), 1);
    if (nperm > 0) {
        int perm[AG_ENUM_MAX_N], inv[AG_ENUM_MAX_N], dig[AG_MAX_ARITY];
        sigma = ag_malloc((size_t)nperm * (size_t)n);
        src = ag_malloc((size_t)nperm * (size_t)(N > 0 ? N : 1) * sizeof *src);
        for (i = 0; i < n; ++i)
            perm[i] = i;
        for (q = 0; q < nperm; ++q) {
            next_perm(perm, n);
            for (i = 0; i < n; ++i) {
                sigma[q * n + i] = (uint8_t)perm[i];
                inv[perm[i]] = i;
            }
            for (s = 0; s < nsyms; ++s) {
                int64_t sz = 1, r, r2;
                for (k = 0; k < arity[s]; ++k)
                    sz *= n;
                for (r = 0; r < sz; ++r) {
                    int64_t x = r;
                    for (k = arity[s] - 1; k >= 0; --k) {
                        dig[k] = (int)(x % n);
                        x /= n;
                    }
                    r2 = 0;
                    for (k = 0; k < arity[s]; ++k)
                        r2 = r2 * n + inv[dig[k]];
                    src[q * N + off[s] + r] = (uint16_t)(off[s] + r2);
                }
            }
        }
    }

    if (N == 0) { /* empty signature: one structure, canonical */
        (*st->generated)++;
        st->canonical++;
        if (cb(S, ud))
            st->stopped = 1;
        goto done;
    }

    und = ag_malloc((size_t)(N + 1) * (size_t)(nperm > 0 ? nperm : 1) * sizeof *und);
    prog = ag_malloc((size_t)(N + 1) * (size_t)(nperm > 0 ? nperm : 1) * sizeof *prog);
    cnt = ag_malloc((size_t)(N + 1) * sizeof *cnt);
    val = ag_malloc((size_t)N * sizeof *val);
    cnt[0] = nperm;
    for (q = 0; q < nperm; ++q) {
        und[q] = (uint32_t)q;
        prog[q] = 0;
    }
    pos = 0;
    val[0] = -1;
    while (pos >= 0) {
        const uint32_t *uin;
        const uint16_t *pin;
        uint32_t *uout;
        uint16_t *pout;
        int64_t L, c = 0, j;
        int pruned = 0;
        if (++val[pos] >= n) {
            --pos;
            continue;
        }
        S[pos] = (uint8_t)val[pos];
        L = pos + 1;
        uin = und + (size_t)pos * (size_t)nperm;
        pin = prog + (size_t)pos * (size_t)nperm;
        uout = und + (size_t)L * (size_t)nperm;
        pout = prog + (size_t)L * (size_t)nperm;
        for (j = 0; j < cnt[pos]; ++j) {
            uint32_t g = uin[j];
            int64_t p = pin[j];
            const uint16_t *sg = src + (size_t)g * (size_t)N;
            const uint8_t *sm = sigma + (size_t)g * (size_t)n;
            int drop = 0;
            while (p < L && sg[p] < L) {
                int img = sm[S[sg[p]]];
                if (img < S[p]) {
                    pruned = 1;
                    break;
                }
                if (img > S[p]) {
                    drop = 1;
                    break;
                }
                p++;
            }
            if (pruned)
                break;
            if (!drop) {
                uout[c] = g;
                pout[c] = (uint16_t)p;
                c++;
            }
        }
        if (L == N) {
            (*st->generated)++;
            if (!pruned) {
                st->canonical++;
                if (cb(S, ud)) {
                    st->stopped = 1;
                    break;
                }
            }
            continue;
        }
        if (pruned)
            continue;
        cnt[L] = c;
        pos = (int)L;
        val[pos] = -1;
    }

done:
    free(S);
    free(sigma);
    free(src);
    free(und);
    free(prog);
    free(cnt);
    free(val);
    return 0;
}
