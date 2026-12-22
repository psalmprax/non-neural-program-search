/* Evaluation of compiled formulas over one structure. */
#include "advgen.h"

#include <string.h>

/* Offsets of the symbols' tables in the encoding; returns the total number of
   entries, or -1 if it does not fit in 31 bits. */
int64_t ag_layout(const AgProblem *P, int n, int *symoff)
{
    int64_t off = 0;
    int s, k;
    if (n < 1 || n > 65535)
        return -1;
    for (s = 0; s < P->nsyms; ++s) {
        int64_t sz = 1;
        for (k = 0; k < P->arity[s]; ++k)
            sz *= n;
        if (off > INT32_MAX)
            return -1;
        symoff[s] = (int)off;
        off += sz;
    }
    return off > INT32_MAX ? -1 : off;
}

static inline uint32_t op_index(const AgEval *ev, const AgOp *op, const int *reg)
{
    uint32_t base = (uint32_t)ev->symoff[op->sym];
    switch (op->kind) {
    case OP_CONST:
        return base;
    case OP_APP1:
        return base + (uint32_t)reg[op->a];
    case OP_APP2:
        return base + (uint32_t)(reg[op->a] * ev->n + reg[op->b]);
    default:
        return base + (uint32_t)((reg[op->a] * ev->n + reg[op->b]) * ev->n + reg[op->c]);
    }
}

int ag_eval(const AgEval *ev, const AgFormula *f, int node, int *reg)
{
    const AgNode *nd = &f->nodes[node];
    int i;
    switch (nd->kind) {
    case F_TRUE:
        return 1;
    case F_FALSE:
        return 0;
    case F_EQ: {
        const AgOp *op = f->ops + nd->op_first, *end = op + nd->op_count;
        for (; op < end; ++op)
            reg[op->dst] = ev->tab[op_index(ev, op, reg)];
        return reg[nd->lhs] == reg[nd->rhs];
    }
    case F_NOT:
        return !ag_eval(ev, f, f->kids[nd->first], reg);
    case F_AND:
        for (i = 0; i < nd->count; ++i)
            if (!ag_eval(ev, f, f->kids[nd->first + i], reg))
                return 0;
        return 1;
    case F_OR:
        for (i = 0; i < nd->count; ++i)
            if (ag_eval(ev, f, f->kids[nd->first + i], reg))
                return 1;
        return 0;
    case F_IMPLIES:
        if (!ag_eval(ev, f, f->kids[nd->first], reg))
            return 1;
        return ag_eval(ev, f, f->kids[nd->first + 1], reg);
    default: { /* F_FORALL, F_EXISTS: odometer, last variable fastest */
        const int want = nd->kind == F_EXISTS, body = f->kids[nd->first], k = nd->nvars, n = ev->n;
        for (i = 0; i < k; ++i)
            reg[nd->vars[i]] = 0;
        for (;;) {
            if (ag_eval(ev, f, body, reg) == want)
                return want;
            i = k - 1;
            while (i >= 0 && ++reg[nd->vars[i]] == n) {
                reg[nd->vars[i]] = 0;
                --i;
            }
            if (i < 0)
                return !want;
        }
    }
    }
}

/* Same value as ag_eval; also appends every distinct table entry read to
   ev->rec (the caller resets rec_len and advances cur). */
int ag_eval_rec(AgEval *ev, const AgFormula *f, int node, int *reg)
{
    const AgNode *nd = &f->nodes[node];
    int i;
    switch (nd->kind) {
    case F_TRUE:
        return 1;
    case F_FALSE:
        return 0;
    case F_EQ: {
        const AgOp *op = f->ops + nd->op_first, *end = op + nd->op_count;
        for (; op < end; ++op) {
            uint32_t idx = op_index(ev, op, reg);
            if (ev->stamp[idx] != ev->cur) {
                ev->stamp[idx] = ev->cur;
                ev->rec[ev->rec_len++] = idx;
            }
            reg[op->dst] = ev->tab[idx];
        }
        return reg[nd->lhs] == reg[nd->rhs];
    }
    case F_NOT:
        return !ag_eval_rec(ev, f, f->kids[nd->first], reg);
    case F_AND:
        for (i = 0; i < nd->count; ++i)
            if (!ag_eval_rec(ev, f, f->kids[nd->first + i], reg))
                return 0;
        return 1;
    case F_OR:
        for (i = 0; i < nd->count; ++i)
            if (ag_eval_rec(ev, f, f->kids[nd->first + i], reg))
                return 1;
        return 0;
    case F_IMPLIES:
        if (!ag_eval_rec(ev, f, f->kids[nd->first], reg))
            return 1;
        return ag_eval_rec(ev, f, f->kids[nd->first + 1], reg);
    default: {
        const int want = nd->kind == F_EXISTS, body = f->kids[nd->first], k = nd->nvars, n = ev->n;
        for (i = 0; i < k; ++i)
            reg[nd->vars[i]] = 0;
        for (;;) {
            if (ag_eval_rec(ev, f, body, reg) == want)
                return want;
            i = k - 1;
            while (i >= 0 && ++reg[nd->vars[i]] == n) {
                reg[nd->vars[i]] = 0;
                --i;
            }
            if (i < 0)
                return !want;
        }
    }
    }
}

/* The falsifying assignment reported with a witness: the first tuple of
   values of the outermost forall's variables, in row-major order (first
   variable most significant), under which the rest of f is false.  For a
   formula that does not begin with forall, returns whether f is false.
   Returns 1 when found (vals filled), 0 when f is true. */
int ag_find_falsifying(const AgEval *ev, const AgFormula *f, int *reg, int *vals)
{
    int k = f->outer_nvars, i, cur[AG_MAX_VARS];
    if (k == 0)
        return !ag_eval(ev, f, f->root, reg);
    memset(cur, 0, sizeof cur);
    for (;;) {
        for (i = 0; i < k; ++i)
            reg[f->outer_vars[i]] = cur[i];
        if (!ag_eval(ev, f, f->rest, reg)) {
            for (i = 0; i < k; ++i)
                vals[i] = cur[i];
            return 1;
        }
        i = k - 1;
        while (i >= 0 && ++cur[i] == ev->n) {
            cur[i] = 0;
            --i;
        }
        if (i < 0)
            return 0;
    }
}
