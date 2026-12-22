/* Exact number of isomorphism classes of structures of a signature at size n,
   by Burnside's lemma: classes = (1/n!) * sum over permutations s of Fix(s).

   Fix(s) depends only on the cycle type of s.  A symbol of arity k >= 1 is
   fixed by s when f(s(t)) = s(f(t)) for every argument tuple t.  The diagonal
   action of s on k-tuples splits a product of cycles of lengths l1..lk into
   (l1*...*lk)/L orbits of length L = lcm(l1..lk); on each orbit f is fixed by
   its value at one tuple, which must lie on a cycle whose length divides L:
   sum of the lengths of those cycles choices.  A constant (k = 0) must be a
   fixed point of s: m1 choices, m1 the number of 1-cycles. */
#include "advgen.h"

#include <string.h>

typedef struct {
    int n, nsyms;
    const int *arity;
    int parts[AG_BURNSIDE_MAX_N];
    int nparts;
    uint64_t nfact;
    AgBig total, term;
} BCtx;

static uint64_t gcd_u64(uint64_t a, uint64_t b)
{
    while (b) {
        uint64_t t = a % b;
        a = b;
        b = t;
    }
    return a;
}

/* Exponents ex[base] contributed by one symbol of arity k (k >= 1). */
static void arity_exponents(const int *cl, int m, int k, uint64_t *ex)
{
    int idx[AG_MAX_ARITY] = {0, 0, 0}, q, j;
    for (;;) {
        uint64_t L = 1, prod = 1, base = 0;
        for (q = 0; q < k; ++q) {
            uint64_t len = (uint64_t)cl[idx[q]];
            L = L / gcd_u64(L, len) * len;
            prod *= len;
        }
        for (j = 0; j < m; ++j)
            if (L % (uint64_t)cl[j] == 0)
                base += (uint64_t)cl[j];
        ex[base] += prod / L;
        q = k - 1;
        while (q >= 0 && ++idx[q] == m) {
            idx[q] = 0;
            --q;
        }
        if (q < 0)
            return;
    }
}

static void process_partition(BCtx *c)
{
    const int n = c->n, m = c->nparts, *cl = c->parts;
    int mult[AG_BURNSIDE_MAX_N + 1], j, t, s, k;
    uint64_t count = c->nfact, ex[AG_BURNSIDE_MAX_N + 1], exk[AG_MAX_ARITY + 1][AG_BURNSIDE_MAX_N + 1];
    int have[AG_MAX_ARITY + 1] = {0, 0, 0, 0};

    memset(mult, 0, sizeof mult);
    for (j = 0; j < m; ++j)
        mult[cl[j]]++;
    /* permutations of this cycle type: n! / prod_j (j^m_j * m_j!) */
    for (j = 1; j <= n; ++j) {
        for (t = 0; t < mult[j]; ++t)
            count /= (uint64_t)j;
        for (t = 2; t <= mult[j]; ++t)
            count /= (uint64_t)t;
    }
    memset(ex, 0, sizeof ex);
    for (s = 0; s < c->nsyms; ++s) {
        k = c->arity[s];
        if (k == 0) {
            if (mult[1] == 0)
                return; /* no fixed point: no fixed constant, the term is zero */
            ex[mult[1]] += 1;
            continue;
        }
        if (!have[k]) {
            memset(exk[k], 0, sizeof exk[k]);
            arity_exponents(cl, m, k, exk[k]);
            have[k] = 1;
        }
        for (j = 1; j <= n; ++j)
            ex[j] += exk[k][j];
    }
    /* term = count * prod_base base^ex[base] */
    ag_big_set_u64(&c->term, count);
    for (j = 2; j <= n; ++j) {
        uint64_t e = ex[j];
        uint32_t pw = (uint32_t)j;
        uint64_t per = 1;
        while ((uint64_t)pw * (uint64_t)j <= UINT32_MAX) {
            pw *= (uint32_t)j;
            per++;
        }
        while (e >= per) {
            ag_big_mul_u32(&c->term, pw);
            e -= per;
        }
        while (e-- > 0)
            ag_big_mul_u32(&c->term, (uint32_t)j);
    }
    ag_big_add(&c->total, &c->term);
}

static void partitions(BCtx *c, int remaining, int maxpart)
{
    int p;
    if (remaining == 0) {
        process_partition(c);
        return;
    }
    for (p = remaining < maxpart ? remaining : maxpart; p >= 1; --p) {
        c->parts[c->nparts++] = p;
        partitions(c, remaining - p, p);
        c->nparts--;
    }
}

/* Returns 0 and the class count in out, or -1 (n out of range, or the sum not
   divisible by n!, which would be a bug). */
int ag_burnside(int nsyms, const int *arity, int n, AgBig *out)
{
    BCtx c;
    int d, ok = 0;
    if (n < 1 || n > AG_BURNSIDE_MAX_N)
        return -1;
    memset(&c, 0, sizeof c);
    c.n = n;
    c.nsyms = nsyms;
    c.arity = arity;
    c.nfact = 1;
    for (d = 2; d <= n; ++d)
        c.nfact *= (uint64_t)d;
    ag_big_init(&c.total);
    ag_big_init(&c.term);
    partitions(&c, n, n);
    for (d = 2; d <= n; ++d)
        if (ag_big_divmod_u32(&c.total, (uint32_t)d) != 0)
            ok = -1;
    ag_big_copy(out, &c.total);
    ag_big_free(&c.total);
    ag_big_free(&c.term);
    return ok;
}
