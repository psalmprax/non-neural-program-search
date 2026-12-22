/* Level L3: seeded local search toward models of the axioms (interface
   section 5).

   An instance of an axiom is a tuple of values of its outermost forall's
   variables (one instance if it has no outer forall); it is violated when the
   rest of the axiom is false there.  For every instance the search keeps
   whether it is violated and the set of table entries its last evaluation
   read, and for every entry the instances that read it.  Changing one entry
   can only change the instances that read it (an evaluation that read other
   entries only follows the same path), so a change is scored and applied by
   re-evaluating exactly those instances.

   Move rule: min-conflicts with tabu and a fixed share of random moves.  Pick
   a violated instance uniformly.  With probability AG_L3_NOISE_PERCENT/100 make
   a random move: one of the entries that instance read (uniform) gets one of
   the other values (uniform).  Otherwise make the greedy move: among every
   entry the instance read and every other value, the change that leaves the
   fewest violated axiom instances in total, ties broken uniformly; a change
   that gives an entry back a value it lost in the last TENURE + uniform{0..RAND}
   steps is tabu unless it reaches fewer violated instances than any structure
   of this restart so far (if every candidate is tabu, a random move is made).
   Each restart starts from uniform tables; at a model the consequence is
   tested, and if it holds the next restart begins. */
#include "advgen.h"

#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

AgL3Consumed ag_l3c;

typedef struct {
    int32_t inst, slot;
} RRef;

typedef struct {
    int n;
    int64_t E;
    int symoff[AG_MAX_SYMS];
    uint8_t *tab;
    int ninst;
    int *ax_base, *ax_k, *ax_cap;
    uint8_t **ax_tup;
    int *inst_ax;
    uint32_t *inst_rbase;
    int *nreads;
    uint8_t *viol;
    uint32_t *rd_entry;
    int32_t *rd_pos;
    RRef **rl;
    int32_t *rl_len, *rl_cap;
    int32_t *vlist, *vpos;
    int vcount;
    uint32_t *rec, *stamp;
    int32_t *tmp_inst;
    uint64_t *tabu;     /* per (entry, value): the value is tabu while now < tabu */
    uint64_t now;       /* step clock; jumps past every mark at each restart */
    int best_seen;      /* fewest violated instances in this restart */
    AgEval ev;
    int *reg;
} Work;

void ag_out_consumed_l3(AgBuf *b)
{
    ag_buf_puts(b, "\"consumed\":{\"seed\":");
    ag_buf_u64(b, ag_l3c.seed);
    ag_buf_puts(b, ",\"restarts\":");
    ag_buf_u64(b, ag_l3c.restarts);
    ag_buf_puts(b, ",\"steps\":");
    ag_buf_u64(b, ag_l3c.steps);
    ag_buf_puts(b, ",\"models\":");
    ag_buf_u64(b, ag_l3c.models);
    ag_buf_puts(b, "}");
}

static void out_unavailable_l3(AgBuf *out, const char *reason)
{
    out->len = 0;
    ag_buf_puts(out, "{\"verdict\":\"UNAVAILABLE\",\"level\":\"L3\",\"reason\":");
    ag_buf_json_string(out, reason);
    ag_buf_putc(out, ',');
    ag_out_consumed_l3(out);
    ag_buf_puts(out, "}\n");
}

static int64_t sat_mul(int64_t a, int64_t b, int64_t cap)
{
    if (a == 0 || b == 0)
        return 0;
    if (a > cap / b)
        return cap;
    return a * b < cap ? a * b : cap;
}

static int64_t ipow_sat(int64_t n, int k, int64_t cap)
{
    int64_t r = 1;
    int i;
    for (i = 0; i < k; ++i)
        r = sat_mul(r, n, cap);
    return r;
}

/* Upper bound on the distinct entries one evaluation of a node can read. */
static int64_t read_bound(const AgFormula *f, int node, int64_t n, int64_t cap)
{
    const AgNode *nd = &f->nodes[node];
    int64_t sum = 0;
    int i;
    switch (nd->kind) {
    case F_TRUE:
    case F_FALSE:
        return 0;
    case F_EQ:
        return nd->op_count < cap ? nd->op_count : cap;
    case F_NOT:
    case F_AND:
    case F_OR:
    case F_IMPLIES:
        for (i = 0; i < nd->count; ++i) {
            sum += read_bound(f, f->kids[nd->first + i], n, cap);
            if (sum >= cap)
                return cap;
        }
        return sum;
    default:
        return sat_mul(ipow_sat(n, nd->nvars, cap), read_bound(f, f->kids[nd->first], n, cap), cap);
    }
}

/* NULL if size n fits the limits, else the reason (in buf). */
static const char *infeasible(const AgProblem *P, uint64_t size, char *buf, size_t bufsz)
{
    int sym[AG_MAX_SYMS], a;
    int64_t E, inst = 0, reads = 0, n;
    if (size > AG_L3_MAX_N) {
        snprintf(buf, bufsz, "size %llu exceeds the largest supported size %d", (unsigned long long)size,
                 AG_L3_MAX_N);
        return buf;
    }
    n = (int64_t)size;
    E = ag_layout(P, (int)n, sym);
    if (E < 0 || E > AG_L3_MAX_ENTRIES) {
        snprintf(buf, bufsz, "size %d: the tables would have more than %ld entries", (int)n, AG_L3_MAX_ENTRIES);
        return buf;
    }
    for (a = 0; a < P->naxioms; ++a) {
        const AgFormula *f = &P->axioms[a];
        int64_t cnt = ipow_sat(n, f->outer_nvars, INT64_MAX / 4);
        int64_t cap = read_bound(f, f->rest, n, E);
        inst += cnt;
        if (inst > AG_L3_MAX_INSTANCES) {
            snprintf(buf, bufsz, "size %d: more than %ld axiom instances", (int)n, AG_L3_MAX_INSTANCES);
            return buf;
        }
        reads += sat_mul(cnt, cap, INT64_MAX / 4);
        if (reads > AG_L3_MAX_READS) {
            snprintf(buf, bufsz, "size %d: the read sets would need more than %ld slots", (int)n, AG_L3_MAX_READS);
            return buf;
        }
    }
    return NULL;
}

static Work *new_work(const AgProblem *P, int n)
{
    Work *W = ag_calloc(1, sizeof *W);
    int a, k, j;
    int64_t i, base = 0, rb = 0;
    W->n = n;
    W->E = ag_layout(P, n, W->symoff);
    W->tab = ag_calloc((size_t)W->E + 1, 1);
    W->ax_base = ag_calloc((size_t)P->naxioms + 1, sizeof(int));
    W->ax_k = ag_calloc((size_t)P->naxioms + 1, sizeof(int));
    W->ax_cap = ag_calloc((size_t)P->naxioms + 1, sizeof(int));
    W->ax_tup = ag_calloc((size_t)P->naxioms + 1, sizeof(uint8_t *));
    for (a = 0; a < P->naxioms; ++a) {
        const AgFormula *f = &P->axioms[a];
        int64_t cnt = ipow_sat(n, f->outer_nvars, INT64_MAX / 4);
        W->ax_base[a] = (int)base;
        W->ax_k[a] = f->outer_nvars;
        W->ax_cap[a] = (int)read_bound(f, f->rest, n, W->E);
        W->ax_tup[a] = ag_malloc((size_t)(cnt * f->outer_nvars) + 1);
        for (i = 0; i < cnt; ++i) { /* row-major tuples, first variable most significant */
            int64_t x = i;
            for (k = f->outer_nvars - 1; k >= 0; --k) {
                W->ax_tup[a][i * f->outer_nvars + k] = (uint8_t)(x % n);
                x /= n;
            }
        }
        base += cnt;
    }
    W->ninst = (int)base;
    W->inst_ax = ag_malloc((size_t)W->ninst * sizeof(int) + 1);
    W->inst_rbase = ag_malloc((size_t)W->ninst * sizeof(uint32_t) + 1);
    for (a = 0; a < P->naxioms; ++a) {
        int64_t cnt = ipow_sat(n, P->axioms[a].outer_nvars, INT64_MAX / 4);
        for (i = 0; i < cnt; ++i) {
            W->inst_ax[W->ax_base[a] + i] = a;
            W->inst_rbase[W->ax_base[a] + i] = (uint32_t)rb;
            rb += W->ax_cap[a];
        }
    }
    W->nreads = ag_calloc((size_t)W->ninst + 1, sizeof(int));
    W->viol = ag_calloc((size_t)W->ninst + 1, 1);
    W->rd_entry = ag_malloc((size_t)rb * sizeof(uint32_t) + 1);
    W->rd_pos = ag_malloc((size_t)rb * sizeof(int32_t) + 1);
    W->rl = ag_calloc((size_t)W->E + 1, sizeof(RRef *));
    W->rl_len = ag_calloc((size_t)W->E + 1, sizeof(int32_t));
    W->rl_cap = ag_calloc((size_t)W->E + 1, sizeof(int32_t));
    W->vlist = ag_malloc((size_t)W->ninst * sizeof(int32_t) + 1);
    W->vpos = ag_malloc((size_t)W->ninst * sizeof(int32_t) + 1);
    W->rec = ag_malloc((size_t)W->E * sizeof(uint32_t) + 1);
    W->stamp = ag_calloc((size_t)W->E + 1, sizeof(uint32_t));
    W->tmp_inst = ag_malloc((size_t)W->ninst * sizeof(int32_t) + 1);
    W->tabu = ag_calloc((size_t)W->E * (size_t)n + 1, sizeof(uint64_t));
    W->now = 0;
    W->reg = ag_calloc((size_t)P->max_regs, sizeof(int));
    W->ev.n = n;
    for (j = 0; j < AG_MAX_SYMS; ++j)
        W->ev.symoff[j] = W->symoff[j];
    W->ev.tab = W->tab;
    W->ev.rec = W->rec;
    W->ev.stamp = W->stamp;
    W->ev.cur = 0;
    return W;
}

static void free_work(Work *W, int naxioms)
{
    int64_t e;
    int a;
    if (!W)
        return;
    for (e = 0; e < W->E; ++e)
        free(W->rl[e]);
    for (a = 0; a < naxioms; ++a)
        free(W->ax_tup[a]);
    free(W->tab);
    free(W->ax_base);
    free(W->ax_k);
    free(W->ax_cap);
    free(W->ax_tup);
    free(W->inst_ax);
    free(W->inst_rbase);
    free(W->nreads);
    free(W->viol);
    free(W->rd_entry);
    free(W->rd_pos);
    free(W->rl);
    free(W->rl_len);
    free(W->rl_cap);
    free(W->vlist);
    free(W->vpos);
    free(W->rec);
    free(W->stamp);
    free(W->tmp_inst);
    free(W->tabu);
    free(W->reg);
    free(W);
}

static inline const AgFormula *load_inst(Work *W, const AgProblem *P, int i)
{
    int a = W->inst_ax[i], k = W->ax_k[a], j;
    const AgFormula *f = &P->axioms[a];
    const uint8_t *tv = W->ax_tup[a] + (size_t)(i - W->ax_base[a]) * (size_t)k;
    for (j = 0; j < k; ++j)
        W->reg[f->outer_vars[j]] = tv[j];
    return f;
}

static inline int eval_inst(Work *W, const AgProblem *P, int i)
{
    const AgFormula *f = load_inst(W, P, i);
    return ag_eval(&W->ev, f, f->rest, W->reg);
}

static int eval_inst_rec(Work *W, const AgProblem *P, int i)
{
    const AgFormula *f = load_inst(W, P, i);
    W->ev.rec_len = 0;
    if (++W->ev.cur == 0) {
        memset(W->stamp, 0, (size_t)W->E * sizeof *W->stamp);
        W->ev.cur = 1;
    }
    return ag_eval_rec(&W->ev, f, f->rest, W->reg);
}

static int32_t rl_push(Work *W, uint32_t e, int32_t inst, int32_t slot)
{
    int32_t p;
    if (W->rl_len[e] == W->rl_cap[e]) {
        int32_t nc = W->rl_cap[e] ? 2 * W->rl_cap[e] : 8;
        W->rl[e] = ag_realloc(W->rl[e], (size_t)nc * sizeof(RRef));
        W->rl_cap[e] = nc;
    }
    p = W->rl_len[e]++;
    W->rl[e][p].inst = inst;
    W->rl[e][p].slot = slot;
    return p;
}

static void rl_remove(Work *W, uint32_t e, int32_t p)
{
    int32_t last = --W->rl_len[e];
    if (p != last) {
        RRef m = W->rl[e][last];
        W->rl[e][p] = m;
        W->rd_pos[W->inst_rbase[m.inst] + (uint32_t)m.slot] = p;
    }
}

static void set_viol(Work *W, int i, int v)
{
    if (W->viol[i] == v)
        return;
    W->viol[i] = (uint8_t)v;
    if (v) {
        W->vpos[i] = W->vcount;
        W->vlist[W->vcount++] = i;
    } else {
        int32_t p = W->vpos[i], last = W->vlist[--W->vcount];
        W->vlist[p] = last;
        W->vpos[last] = p;
        W->vpos[i] = -1;
    }
}

static int store_reads(Work *W, int i)
{
    int a = W->inst_ax[i], cnt = W->ev.rec_len, s;
    uint32_t base = W->inst_rbase[i];
    if (cnt > W->ax_cap[a])
        return -1;
    for (s = 0; s < cnt; ++s) {
        uint32_t e = W->rec[s];
        W->rd_entry[base + (uint32_t)s] = e;
        W->rd_pos[base + (uint32_t)s] = rl_push(W, e, i, s);
    }
    W->nreads[i] = cnt;
    return 0;
}

static void drop_reads(Work *W, int i)
{
    uint32_t base = W->inst_rbase[i];
    int s;
    for (s = 0; s < W->nreads[i]; ++s)
        rl_remove(W, W->rd_entry[base + (uint32_t)s], W->rd_pos[base + (uint32_t)s]);
    W->nreads[i] = 0;
}

static int restart_init(Work *W, const AgProblem *P, AgRng *rng)
{
    int64_t e;
    int i;
    for (e = 0; e < W->E; ++e) /* symbols in declared order, each table row-major */
        W->tab[e] = (uint8_t)ag_rng_below(rng, (uint64_t)W->n);
    for (e = 0; e < W->E; ++e)
        W->rl_len[e] = 0;
    W->vcount = 0;
    for (i = 0; i < W->ninst; ++i) {
        int ok;
        W->viol[i] = 0;
        W->vpos[i] = -1;
        W->nreads[i] = 0;
        ok = eval_inst_rec(W, P, i);
        if (store_reads(W, i) < 0)
            return -1;
        set_viol(W, i, !ok);
    }
    W->now += AG_L3_TABU_TENURE + AG_L3_TABU_RAND + 1; /* every earlier mark expires */
    W->best_seen = W->vcount;
    return 0;
}

/* Change in the number of violated instances if entry e took value v; vr is
   the number of violated instances among the readers of e.  When the change
   is certainly larger than bound (the instances still to evaluate can lower
   it by at most the violated ones among them), evaluation stops and bound + 1
   is returned: such a candidate can neither win nor tie, so the choice and
   the PRNG draws are the same as with the full count. */
static int delta(Work *W, const AgProblem *P, uint32_t e, int v, int bound, int vr)
{
    uint8_t old = W->tab[e];
    const RRef *r = W->rl[e];
    int m = W->rl_len[e], j, d = 0, rem = vr;
    W->tab[e] = (uint8_t)v;
    for (j = 0; j < m; ++j) {
        int i = r[j].inst, was = W->viol[i];
        d += !eval_inst(W, P, i) - was;
        rem -= was;
        if (d - rem > bound) {
            d = bound + 1;
            break;
        }
    }
    W->tab[e] = old;
    return d;
}

static int commit(Work *W, const AgProblem *P, uint32_t e, int v)
{
    int m = W->rl_len[e], j;
    W->tab[e] = (uint8_t)v;
    for (j = 0; j < m; ++j)
        W->tmp_inst[j] = W->rl[e][j].inst;
    for (j = 0; j < m; ++j) {
        int i = W->tmp_inst[j], ok;
        drop_reads(W, i);
        ok = eval_inst_rec(W, P, i);
        if (store_reads(W, i) < 0)
            return -1;
        set_viol(W, i, !ok);
    }
    return 0;
}

/* One step; returns 1 if a change was made, 0 if none is possible, -1 on an
   internal error.  PRNG draws, in order: the move kind (below 100); the
   violated instance (below the number violated); for a greedy move one draw
   per tied candidate after the first (below the number of ties so far); for a
   random move the entry (below the number read) and the value (below n - 1);
   finally the tabu tenure's extra (below AG_L3_TABU_RAND + 1). */
static int step(Work *W, const AgProblem *P, AgRng *rng)
{
    const int n = W->n;
    uint64_t u = ag_rng_below(rng, 100);
    int i = W->vlist[ag_rng_below(rng, (uint64_t)W->vcount)];
    int k = W->nreads[i], j, v, bv = 0, best = INT_MAX;
    const uint32_t *ent = W->rd_entry + W->inst_rbase[i];
    uint32_t be = 0;
    uint64_t ties = 0;
    if (k == 0 || n < 2)
        return 0;
    if ((int)u >= AG_L3_NOISE_PERCENT) {
        for (j = 0; j < k; ++j) {
            uint32_t e = ent[j];
            int cur = W->tab[e], vr = 0, q;
            for (q = 0; q < W->rl_len[e]; ++q)
                vr += W->viol[W->rl[e][q].inst];
            for (v = 0; v < n; ++v) {
                int d, tabu, bound;
                if (v == cur)
                    continue;
                tabu = W->tabu[(size_t)e * (size_t)n + (size_t)v] > W->now;
                bound = best;
                if (tabu && W->best_seen - W->vcount - 1 < bound)
                    bound = W->best_seen - W->vcount - 1; /* aspiration needs vcount + d < best_seen */
                d = delta(W, P, e, v, bound, vr);
                if (tabu && W->vcount + d >= W->best_seen)
                    continue; /* tabu, and no new best for this restart */
                if (d < best) {
                    best = d;
                    be = e;
                    bv = v;
                    ties = 1;
                } else if (d == best) {
                    ties++;
                    if (ag_rng_below(rng, ties) == 0) {
                        be = e;
                        bv = v;
                    }
                }
            }
        }
    }
    if (ties == 0) { /* random move: the random share, or every candidate tabu */
        int r;
        be = ent[ag_rng_below(rng, (uint64_t)k)];
        r = (int)ag_rng_below(rng, (uint64_t)(n - 1));
        bv = r >= W->tab[be] ? r + 1 : r;
    }
    W->tabu[(size_t)be * (size_t)n + W->tab[be]] =
        W->now + AG_L3_TABU_TENURE + ag_rng_below(rng, AG_L3_TABU_RAND + 1);
    W->now++;
    if (commit(W, P, be, bv) < 0)
        return -1;
    if (W->vcount < W->best_seen)
        W->best_seen = W->vcount;
    return 1;
}

void ag_run_l3(const AgProblem *P, const AgL3Args *A, AgBuf *out)
{
    Work *works[AG_L3_MAX_SIZES];
    int nworks = 0, q, vals[AG_MAX_VARS];
    uint64_t r, used;
    char reason[200];
    AgRng rng;

    memset(&ag_l3c, 0, sizeof ag_l3c);
    ag_l3c.seed = A->seed;
    out->len = 0;
    used = A->restarts < (uint64_t)A->nsizes ? A->restarts : (uint64_t)A->nsizes;
    for (q = 0; (uint64_t)q < used; ++q) {
        if (infeasible(P, A->sizes[q], reason, sizeof reason)) {
            out_unavailable_l3(out, reason);
            return;
        }
    }
    rng.state = A->seed;
    for (r = 0; r < A->restarts; ++r) {
        int n = (int)A->sizes[r % (uint64_t)A->nsizes], dead = 0, res;
        Work *W = NULL;
        uint64_t s = 0;
        for (q = 0; q < nworks; ++q)
            if (works[q]->n == n)
                W = works[q];
        if (!W) {
            W = new_work(P, n);
            works[nworks++] = W;
        }
        ag_l3c.restarts++;
        if (restart_init(W, P, &rng) < 0) {
            out_unavailable_l3(out, "internal error: read set larger than its bound");
            goto done;
        }
        /* A violated instance that read no entry is violated in every structure
           of this size; with n = 1 no entry can change. */
        for (q = 0; q < W->vcount; ++q)
            if (W->nreads[W->vlist[q]] == 0)
                dead = 1;
        if (n == 1 && W->vcount > 0)
            dead = 1;
        for (;;) {
            if (W->vcount == 0) { /* a model */
                ag_l3c.models++;
                if (ag_find_falsifying(&W->ev, &P->conseq, W->reg, vals)) {
                    ag_buf_puts(out, "{\"verdict\":\"WITNESS\",\"level\":\"L3\",");
                    ag_out_witness(out, P, n, W->tab, W->symoff, vals);
                    ag_buf_putc(out, ',');
                    ag_out_consumed_l3(out);
                    ag_buf_puts(out, "}\n");
                    goto done;
                }
                break; /* the consequence holds: next restart */
            }
            if (dead || s == A->steps)
                break;
            res = step(W, P, &rng);
            if (res < 0) {
                out_unavailable_l3(out, "internal error: read set larger than its bound");
                goto done;
            }
            if (res == 0)
                break;
            s++;
            ag_l3c.steps++;
        }
    }
    ag_buf_puts(out, "{\"verdict\":\"BUDGET_SPENT\",\"level\":\"L3\",");
    ag_out_consumed_l3(out);
    ag_buf_puts(out, "}\n");

done:
    for (q = 0; q < nworks; ++q)
        free_work(works[q], P->naxioms);
}
