/* Level L1: complete enumeration of sizes 1..max-size, one representative per
   isomorphism class, under the class cap (interface section 4). */
#include "advgen.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

AgL1Consumed ag_l1c;

void ag_out_consumed_l1(AgBuf *b)
{
    int n;
    ag_buf_puts(b, "\"consumed\":{\"classes\":");
    ag_buf_u64(b, ag_l1c.classes);
    ag_buf_puts(b, ",\"structures\":");
    ag_buf_u64(b, ag_l1c.structures);
    ag_buf_puts(b, ",\"classes_per_size\":{");
    for (n = 1; n <= ag_l1c.sizes_started; ++n) {
        if (n > 1)
            ag_buf_putc(b, ',');
        ag_buf_putc(b, '"');
        ag_buf_u64(b, (uint64_t)n);
        ag_buf_puts(b, "\":");
        ag_buf_u64(b, ag_l1c.per_size[n]);
    }
    ag_buf_puts(b, "}}");
}

void ag_out_witness(AgBuf *b, const AgProblem *P, int n, const uint8_t *tab, const int *symoff,
                    const int *vals)
{
    int s, j;
    ag_buf_puts(b, "\"n\":");
    ag_buf_u64(b, (uint64_t)n);
    ag_buf_puts(b, ",\"structure\":{");
    for (s = 0; s < P->nsyms; ++s) {
        int64_t sz = 1, e;
        for (j = 0; j < P->arity[s]; ++j)
            sz *= n;
        if (s)
            ag_buf_putc(b, ',');
        ag_buf_json_string(b, P->symname[s]);
        ag_buf_puts(b, ":[");
        for (e = 0; e < sz; ++e) {
            if (e)
                ag_buf_putc(b, ',');
            ag_buf_u64(b, tab[symoff[s] + e]);
        }
        ag_buf_putc(b, ']');
    }
    ag_buf_puts(b, "},\"assignment\":{");
    for (j = 0; j < P->conseq.outer_nvars; ++j) {
        if (j)
            ag_buf_putc(b, ',');
        ag_buf_json_string(b, P->conseq.varname[P->conseq.outer_vars[j]]);
        ag_buf_putc(b, ':');
        ag_buf_u64(b, (uint64_t)vals[j]);
    }
    ag_buf_putc(b, '}');
}

static void out_unavailable_l1(AgBuf *out, const char *reason)
{
    out->len = 0;
    ag_buf_puts(out, "{\"verdict\":\"UNAVAILABLE\",\"level\":\"L1\",\"reason\":");
    ag_buf_json_string(out, reason);
    ag_buf_putc(out, ',');
    ag_out_consumed_l1(out);
    ag_buf_puts(out, "}\n");
}

typedef struct {
    const AgProblem *P;
    AgEval ev;
    int *reg;
    int size;
    int64_t entries;
    int found, internal_error;
    uint8_t *wit;
    int vals[AG_MAX_VARS];
} L1Ctx;

static int l1_visit(const uint8_t *enc, void *ud)
{
    L1Ctx *c = ud;
    const AgProblem *P = c->P;
    int a;
    ag_l1c.classes++;
    ag_l1c.per_size[c->size]++;
    c->ev.tab = enc;
    for (a = 0; a < P->naxioms; ++a)
        if (!ag_eval(&c->ev, &P->axioms[a], P->axioms[a].root, c->reg))
            return 0;
    if (ag_eval(&c->ev, &P->conseq, P->conseq.root, c->reg))
        return 0;
    /* a countermodel: the first one in increasing order of encoding */
    if (!ag_find_falsifying(&c->ev, &P->conseq, c->reg, c->vals)) {
        c->internal_error = 1;
        return 1;
    }
    if (c->entries > 0)
        memcpy(c->wit, enc, (size_t)c->entries);
    c->found = 1;
    return 1;
}

void ag_run_l1(const AgProblem *P, uint64_t cap, int max_size, AgBuf *out)
{
    AgBig count;
    L1Ctx c;
    int n, exhausted = 0, stopped_before = 0;
    char err[300];

    memset(&ag_l1c, 0, sizeof ag_l1c);
    memset(&c, 0, sizeof c);
    ag_big_init(&count);
    c.P = P;
    c.reg = ag_calloc((size_t)P->max_regs, sizeof *c.reg);
    out->len = 0;

    for (n = 1; n <= max_size; ++n) {
        AgEnumStats st;
        if (ag_burnside(P->nsyms, P->arity, n, &count) != 0) {
            snprintf(err, sizeof err, "internal error: Burnside count failed at size %d", n);
            out_unavailable_l1(out, err);
            goto done;
        }
        /* the cap rule: examined so far + classes at n must not exceed --cap */
        if (ag_big_cmp_u64(&count, cap - ag_l1c.classes) > 0) {
            stopped_before = n;
            break;
        }
        ag_l1c.sizes_started = n;
        c.size = n;
        c.ev.n = n;
        c.entries = ag_layout(P, n, c.ev.symoff);
        if (c.entries < 0) {
            snprintf(err, sizeof err, "size %d: tables too large", n);
            out_unavailable_l1(out, err);
            goto done;
        }
        free(c.wit);
        c.wit = ag_malloc((size_t)(c.entries > 0 ? c.entries : 1));
        st.generated = &ag_l1c.structures;
        if (ag_enumerate(P->nsyms, P->arity, n, l1_visit, &c, &st, err, sizeof err) != 0) {
            out_unavailable_l1(out, err);
            goto done;
        }
        if (c.internal_error) {
            out_unavailable_l1(out, "internal error: no falsifying assignment for a countermodel");
            goto done;
        }
        if (c.found) {
            ag_buf_puts(out, "{\"verdict\":\"WITNESS\",\"level\":\"L1\",");
            ag_out_witness(out, P, n, c.wit, c.ev.symoff, c.vals);
            ag_buf_putc(out, ',');
            ag_out_consumed_l1(out);
            ag_buf_puts(out, "}\n");
            goto done;
        }
        if (ag_big_cmp_u64(&count, ag_l1c.per_size[n]) != 0) {
            snprintf(err, sizeof err,
                     "internal error: size %d enumerated %llu representatives, Burnside count differs", n,
                     (unsigned long long)ag_l1c.per_size[n]);
            out_unavailable_l1(out, err);
            goto done;
        }
        exhausted = n;
    }

    ag_buf_puts(out, "{\"verdict\":\"EXHAUSTED\",\"level\":\"L1\",\"n\":");
    ag_buf_u64(out, (uint64_t)exhausted);
    ag_buf_puts(out, ",\"sizes_exhausted\":[");
    for (n = 1; n <= exhausted; ++n) {
        if (n > 1)
            ag_buf_putc(out, ',');
        ag_buf_u64(out, (uint64_t)n);
    }
    ag_buf_putc(out, ']');
    if (stopped_before) {
        ag_buf_puts(out, ",\"stopped_before\":");
        ag_buf_u64(out, (uint64_t)stopped_before);
        ag_buf_puts(out, ",\"classes_at_next_size\":");
        ag_big_to_buf(&count, out);
    }
    ag_buf_putc(out, ',');
    ag_out_consumed_l1(out);
    ag_buf_puts(out, "}\n");

done:
    free(c.wit);
    free(c.reg);
    ag_big_free(&count);
}
