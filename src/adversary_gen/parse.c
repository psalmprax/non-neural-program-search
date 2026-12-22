/* Reading a problem (interface section 2) into compiled formulas. */
#include "advgen.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { TK_END, TK_LP, TK_RP, TK_ATOM };

typedef struct {
    const char *s;      /* the formula text of one line */
    int len, pos;
    int tk, ts, tl;     /* current token: kind, start, length */
    int depth;          /* parentheses currently open */
    int line;
    char *err;
    size_t errsz;
    int failed;
    const AgProblem *P;
    AgFormula *f;
    int scope[AG_MAX_VARS]; /* registers of the variables bound around here */
    int nscope;
    int temps;              /* next free temporary register in this equation */
} Parser;

static int is_alpha(int c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'); }
static int is_digit(int c) { return c >= '0' && c <= '9'; }

/* 1: a valid name; 0: not a name; -1: a name longer than AG_MAX_NAME. */
static int check_name(const char *s, int n, int allow_dash)
{
    int i;
    if (n < 1 || !(is_alpha((unsigned char)s[0]) || s[0] == '_'))
        return 0;
    for (i = 1; i < n; ++i) {
        int c = (unsigned char)s[i];
        if (!(is_alpha(c) || is_digit(c) || c == '_' || (allow_dash && c == '-')))
            return 0;
    }
    return n > AG_MAX_NAME ? -1 : 1;
}

static void put_error(char *err, size_t errsz, int line, const char *fmt, va_list ap)
{
    char msg[700];
    vsnprintf(msg, sizeof msg, fmt, ap);
    if (line > 0)
        snprintf(err, errsz, "line %d: %s", line, msg);
    else
        snprintf(err, errsz, "%s", msg);
}

static int pfail(Parser *p, const char *fmt, ...)
{
    if (!p->failed) {
        va_list ap;
        va_start(ap, fmt);
        put_error(p->err, p->errsz, p->line, fmt, ap);
        va_end(ap);
        p->failed = 1;
    }
    return -1;
}

static int lfail(char *err, size_t errsz, int line, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    put_error(err, errsz, line, fmt, ap);
    va_end(ap);
    return -1;
}

/* Quoted excerpt of a piece of text, for messages. */
static void excerpt(const char *s, int n, char *out, size_t outsz)
{
    if (n > 40)
        snprintf(out, outsz, "'%.40s...'", s);
    else
        snprintf(out, outsz, "'%.*s'", n, s);
}

static void tok_str(const Parser *p, char *out, size_t outsz)
{
    if (p->tk == TK_END)
        snprintf(out, outsz, "the end of the line");
    else
        excerpt(p->s + p->ts, p->tl, out, outsz);
}

static void next_tok(Parser *p)
{
    while (p->pos < p->len && p->s[p->pos] == ' ')
        p->pos++;
    p->ts = p->pos;
    if (p->pos >= p->len) {
        p->tk = TK_END;
        p->tl = 0;
        return;
    }
    if (p->s[p->pos] == '(' || p->s[p->pos] == ')') {
        p->tk = p->s[p->pos] == '(' ? TK_LP : TK_RP;
        p->tl = 1;
        p->pos++;
        return;
    }
    while (p->pos < p->len && p->s[p->pos] != ' ' && p->s[p->pos] != '(' && p->s[p->pos] != ')')
        p->pos++;
    p->tk = TK_ATOM;
    p->tl = p->pos - p->ts;
}

static int tok_is(const Parser *p, const char *w)
{
    size_t n = strlen(w);
    return p->tk == TK_ATOM && (size_t)p->tl == n && memcmp(p->s + p->ts, w, n) == 0;
}

static int find_symbol(const AgProblem *P, const char *s, int n)
{
    int i;
    for (i = 0; i < P->nsyms; ++i)
        if ((int)strlen(P->symname[i]) == n && memcmp(P->symname[i], s, (size_t)n) == 0)
            return i;
    return -1;
}

static int find_var(const AgFormula *f, const char *s, int n)
{
    int i;
    for (i = 0; i < f->nvars; ++i)
        if ((int)strlen(f->varname[i]) == n && memcmp(f->varname[i], s, (size_t)n) == 0)
            return i;
    return -1;
}

static int in_scope(const Parser *p, int v)
{
    int i;
    for (i = 0; i < p->nscope; ++i)
        if (p->scope[i] == v)
            return 1;
    return 0;
}

static int add_node(AgFormula *f, int kind)
{
    AgNode *nd;
    if (f->nnodes == f->cap_nodes) {
        f->cap_nodes = f->cap_nodes ? 2 * f->cap_nodes : 16;
        f->nodes = ag_realloc(f->nodes, (size_t)f->cap_nodes * sizeof *f->nodes);
    }
    nd = &f->nodes[f->nnodes];
    memset(nd, 0, sizeof *nd);
    nd->kind = kind;
    return f->nnodes++;
}

static int add_kids(AgFormula *f, const int *k, int count)
{
    int first = f->nkids;
    while (f->nkids + count > f->cap_kids) {
        f->cap_kids = f->cap_kids ? 2 * f->cap_kids : 16;
        f->kids = ag_realloc(f->kids, (size_t)f->cap_kids * sizeof *f->kids);
    }
    memcpy(f->kids + first, k, (size_t)count * sizeof *k);
    f->nkids += count;
    return first;
}

static int add_op(Parser *p, int kind, int sym, int a, int b, int c)
{
    AgFormula *f = p->f;
    AgOp *op;
    if (f->nops == f->cap_ops) {
        f->cap_ops = f->cap_ops ? 2 * f->cap_ops : 16;
        f->ops = ag_realloc(f->ops, (size_t)f->cap_ops * sizeof *f->ops);
    }
    op = &f->ops[f->nops++];
    op->kind = kind;
    op->sym = sym;
    op->a = a;
    op->b = b;
    op->c = c;
    op->dst = p->temps++;
    if (p->temps > f->nregs)
        f->nregs = p->temps;
    return op->dst;
}

/* A term; returns the register holding its value, or -1. */
static int parse_term(Parser *p)
{
    char t[80];
    if (p->tk == TK_ATOM) {
        int s = find_symbol(p->P, p->s + p->ts, p->tl), ok, v;
        if (s >= 0) {
            int ar = p->P->arity[s];
            if (ar != 0)
                return pfail(p, "symbol '%s' has arity %d and needs %d argument%s",
                             p->P->symname[s], ar, ar, ar == 1 ? "" : "s");
            next_tok(p);
            return add_op(p, OP_CONST, s, 0, 0, 0);
        }
        tok_str(p, t, sizeof t);
        ok = check_name(p->s + p->ts, p->tl, 0);
        if (ok == 0)
            return pfail(p, "expected a term, found %s", t);
        if (ok < 0)
            return pfail(p, "name %s is longer than %d characters", t, AG_MAX_NAME);
        v = find_var(p->f, p->s + p->ts, p->tl);
        if (v < 0 || !in_scope(p, v))
            return pfail(p, "%s is neither a constant nor a variable bound by an enclosing quantifier", t);
        next_tok(p);
        return v;
    }
    if (p->tk == TK_LP) {
        int s, ar, j, args[AG_MAX_ARITY] = {0, 0, 0};
        if (++p->depth > AG_MAX_DEPTH)
            return pfail(p, "nesting depth exceeds %d", AG_MAX_DEPTH);
        next_tok(p);
        tok_str(p, t, sizeof t);
        if (p->tk != TK_ATOM)
            return pfail(p, "expected a function symbol after '(', found %s", t);
        s = find_symbol(p->P, p->s + p->ts, p->tl);
        if (s < 0)
            return pfail(p, "%s is not a declared symbol", t);
        next_tok(p);
        ar = p->P->arity[s];
        for (j = 0; j < ar; ++j) {
            if (p->tk == TK_RP || p->tk == TK_END)
                return pfail(p, "symbol '%s' needs %d argument%s, found %d", p->P->symname[s], ar,
                             ar == 1 ? "" : "s", j);
            args[j] = parse_term(p);
            if (args[j] < 0)
                return -1;
        }
        if (p->tk != TK_RP) {
            tok_str(p, t, sizeof t);
            if (p->tk == TK_END)
                return pfail(p, "missing ')' after the arguments of '%s'", p->P->symname[s]);
            return pfail(p, "symbol '%s' takes %d argument%s; expected ')', found %s", p->P->symname[s],
                         ar, ar == 1 ? "" : "s", t);
        }
        p->depth--;
        next_tok(p);
        switch (ar) {
        case 0:
            return add_op(p, OP_CONST, s, 0, 0, 0);
        case 1:
            return add_op(p, OP_APP1, s, args[0], 0, 0);
        case 2:
            return add_op(p, OP_APP2, s, args[0], args[1], 0);
        default:
            return add_op(p, OP_APP3, s, args[0], args[1], args[2]);
        }
    }
    tok_str(p, t, sizeof t);
    return pfail(p, "expected a term, found %s", t);
}

static int parse_formula(Parser *p);

static int expect_close(Parser *p, const char *what)
{
    char t[80];
    if (p->tk != TK_RP) {
        tok_str(p, t, sizeof t);
        return pfail(p, "expected ')' to close %s, found %s", what, t);
    }
    p->depth--;
    next_tok(p);
    return 0;
}

static int parse_quant(Parser *p)
{
    char t[80];
    int kind = tok_is(p, "forall") ? F_FORALL : F_EXISTS;
    int vars[AG_MAX_VARS], nv = 0, body, node;
    next_tok(p);
    if (p->tk != TK_LP) {
        tok_str(p, t, sizeof t);
        return pfail(p, "expected '(' and the quantified variables, found %s", t);
    }
    if (++p->depth > AG_MAX_DEPTH)
        return pfail(p, "nesting depth exceeds %d", AG_MAX_DEPTH);
    next_tok(p);
    while (p->tk == TK_ATOM) {
        int ok, v;
        tok_str(p, t, sizeof t);
        ok = check_name(p->s + p->ts, p->tl, 0);
        if (ok == 0)
            return pfail(p, "%s is not a valid variable name", t);
        if (ok < 0)
            return pfail(p, "name %s is longer than %d characters", t, AG_MAX_NAME);
        if (find_symbol(p->P, p->s + p->ts, p->tl) >= 0)
            return pfail(p, "variable %s has the name of a declared symbol", t);
        v = find_var(p->f, p->s + p->ts, p->tl);
        if (v >= 0 && in_scope(p, v))
            return pfail(p, "variable %s is already bound by this or an enclosing quantifier", t);
        if (v < 0) {
            if (p->f->nvars == AG_MAX_VARS)
                return pfail(p, "more than %d distinct variables in one formula", AG_MAX_VARS);
            v = p->f->nvars++;
            memcpy(p->f->varname[v], p->s + p->ts, (size_t)p->tl);
            p->f->varname[v][p->tl] = '\0';
        }
        vars[nv++] = v; /* nv <= AG_MAX_VARS: each is a distinct register not yet in scope */
        p->scope[p->nscope++] = v;
        next_tok(p);
    }
    if (nv == 0) {
        tok_str(p, t, sizeof t);
        return pfail(p, "a quantifier needs at least one variable, found %s", t);
    }
    if (p->tk != TK_RP) {
        tok_str(p, t, sizeof t);
        return pfail(p, "expected a variable name or ')' in the quantified variables, found %s", t);
    }
    p->depth--;
    next_tok(p);
    body = parse_formula(p);
    if (body < 0)
        return -1;
    p->nscope -= nv;
    if (expect_close(p, kind == F_FORALL ? "forall" : "exists") < 0)
        return -1;
    node = add_node(p->f, kind);
    p->f->nodes[node].nvars = nv;
    memcpy(p->f->nodes[node].vars, vars, (size_t)nv * sizeof vars[0]);
    p->f->nodes[node].first = add_kids(p->f, &body, 1);
    p->f->nodes[node].count = 1;
    return node;
}

static int parse_eq(Parser *p)
{
    char t[80];
    int op_first, l, r, node;
    next_tok(p);
    p->temps = AG_MAX_VARS;
    op_first = p->f->nops;
    l = parse_term(p);
    if (l < 0)
        return -1;
    r = parse_term(p);
    if (r < 0)
        return -1;
    if (p->tk != TK_RP) {
        tok_str(p, t, sizeof t);
        return pfail(p, "'=' takes exactly two terms; expected ')', found %s", t);
    }
    p->depth--;
    next_tok(p);
    node = add_node(p->f, F_EQ);
    p->f->nodes[node].op_first = op_first;
    p->f->nodes[node].op_count = p->f->nops - op_first;
    p->f->nodes[node].lhs = l;
    p->f->nodes[node].rhs = r;
    return node;
}

/* not, and, or, implies */
static int parse_connective(Parser *p, int kind, const char *name)
{
    char t[80];
    int *kids = NULL, nk = 0, ck = 0, node;
    next_tok(p);
    while (p->tk != TK_RP) {
        int c;
        if (p->tk == TK_END) {
            free(kids);
            return pfail(p, "missing ')' to close %s", name);
        }
        if ((kind == F_NOT && nk == 1) || (kind == F_IMPLIES && nk == 2)) {
            free(kids);
            tok_str(p, t, sizeof t);
            return pfail(p, "%s takes exactly %d formula%s; expected ')', found %s", name,
                         kind == F_NOT ? 1 : 2, kind == F_NOT ? "" : "s", t);
        }
        c = parse_formula(p);
        if (c < 0) {
            free(kids);
            return -1;
        }
        if (nk == ck) {
            ck = ck ? 2 * ck : 4;
            kids = ag_realloc(kids, (size_t)ck * sizeof *kids);
        }
        kids[nk++] = c;
    }
    if (kind == F_NOT && nk != 1) {
        free(kids);
        return pfail(p, "not takes exactly one formula");
    }
    if (kind == F_IMPLIES && nk != 2) {
        free(kids);
        return pfail(p, "implies takes exactly two formulas, found %d", nk);
    }
    if ((kind == F_AND || kind == F_OR) && nk < 2) {
        free(kids);
        return pfail(p, "%s takes two or more formulas, found %d", name, nk);
    }
    p->depth--;
    next_tok(p);
    node = add_node(p->f, kind);
    p->f->nodes[node].first = add_kids(p->f, kids, nk);
    p->f->nodes[node].count = nk;
    free(kids);
    return node;
}

/* A formula; returns its node, or -1. */
static int parse_formula(Parser *p)
{
    char t[80];
    if (p->tk == TK_ATOM) {
        if (tok_is(p, "true")) {
            next_tok(p);
            return add_node(p->f, F_TRUE);
        }
        if (tok_is(p, "false")) {
            next_tok(p);
            return add_node(p->f, F_FALSE);
        }
    }
    if (p->tk != TK_LP) {
        tok_str(p, t, sizeof t);
        return pfail(p, "expected a formula, found %s", t);
    }
    if (++p->depth > AG_MAX_DEPTH)
        return pfail(p, "nesting depth exceeds %d", AG_MAX_DEPTH);
    next_tok(p);
    if (tok_is(p, "forall") || tok_is(p, "exists"))
        return parse_quant(p);
    if (tok_is(p, "="))
        return parse_eq(p);
    if (tok_is(p, "not"))
        return parse_connective(p, F_NOT, "not");
    if (tok_is(p, "and"))
        return parse_connective(p, F_AND, "and");
    if (tok_is(p, "or"))
        return parse_connective(p, F_OR, "or");
    if (tok_is(p, "implies"))
        return parse_connective(p, F_IMPLIES, "implies");
    tok_str(p, t, sizeof t);
    return pfail(p, "expected forall, exists, =, not, and, or or implies after '(', found %s", t);
}

static void free_formula(AgFormula *f)
{
    free(f->nodes);
    free(f->kids);
    free(f->ops);
    memset(f, 0, sizeof *f);
}

/* Parses the formula text s[0..n) of a line into f. */
static int parse_line_formula(const AgProblem *P, const char *s, int n, int line, AgFormula *f,
                              char *err, size_t errsz)
{
    Parser p;
    char t[80];
    int root;
    memset(&p, 0, sizeof p);
    p.s = s;
    p.len = n;
    p.line = line;
    p.err = err;
    p.errsz = errsz;
    p.P = P;
    p.f = f;
    f->nregs = AG_MAX_VARS;
    next_tok(&p);
    root = parse_formula(&p);
    if (root < 0)
        return -1;
    if (p.tk != TK_END) {
        tok_str(&p, t, sizeof t);
        return pfail(&p, "unexpected text after the formula: %s", t);
    }
    f->root = root;
    if (f->nodes[root].kind == F_FORALL) {
        f->outer_nvars = f->nodes[root].nvars;
        memcpy(f->outer_vars, f->nodes[root].vars, sizeof f->outer_vars);
        f->rest = f->kids[f->nodes[root].first];
    } else {
        f->outer_nvars = 0;
        f->rest = root;
    }
    return 0;
}

/* Splits off the next space-separated field of s[*k..n). */
static void field(const char *s, int n, int *k, int *fs, int *fl)
{
    while (*k < n && s[*k] == ' ')
        (*k)++;
    *fs = *k;
    while (*k < n && s[*k] != ' ')
        (*k)++;
    *fl = *k - *fs;
}

static int process_line(AgProblem *P, const char *s, int n, int line, int *state, char *err,
                        size_t errsz)
{
    char t[80];
    int k = 0, ks, kl, fs, fl, ok;
    field(s, n, &k, &ks, &kl);
    if (kl == 0)
        return 0; /* blank line */
    if (kl == 6 && memcmp(s + ks, "symbol", 6) == 0) {
        int as, al, s2;
        if (*state != 0)
            return lfail(err, errsz, line, "symbol declarations must come before the axioms and the consequence");
        field(s, n, &k, &fs, &fl);
        field(s, n, &k, &as, &al);
        while (k < n && s[k] == ' ')
            k++;
        if (fl == 0)
            return lfail(err, errsz, line, "symbol line without a name");
        excerpt(s + fs, fl, t, sizeof t);
        ok = check_name(s + fs, fl, 0);
        if (ok == 0)
            return lfail(err, errsz, line, "%s is not a valid symbol name", t);
        if (ok < 0)
            return lfail(err, errsz, line, "name %s is longer than %d characters", t, AG_MAX_NAME);
        if (find_symbol(P, s + fs, fl) >= 0)
            return lfail(err, errsz, line, "symbol %s is declared twice", t);
        if (al == 0)
            return lfail(err, errsz, line, "symbol %s has no arity", t);
        if (k < n) {
            excerpt(s + k, n - k, t, sizeof t);
            return lfail(err, errsz, line, "unexpected text after the arity: %s", t);
        }
        if (al != 1 || s[as] < '0' || s[as] > '3') {
            excerpt(s + as, al, t, sizeof t);
            return lfail(err, errsz, line, "arity must be 0, 1, 2 or 3, found %s", t);
        }
        if (P->nsyms == AG_MAX_SYMS)
            return lfail(err, errsz, line, "more than %d symbols", AG_MAX_SYMS);
        s2 = P->nsyms++;
        memcpy(P->symname[s2], s + fs, (size_t)fl);
        P->symname[s2][fl] = '\0';
        P->arity[s2] = s[as] - '0';
        return 0;
    }
    if ((kl == 5 && memcmp(s + ks, "axiom", 5) == 0) || (kl == 11 && memcmp(s + ks, "consequence", 11) == 0)) {
        int is_axiom = kl == 5;
        AgFormula f;
        if (*state == 2)
            return lfail(err, errsz, line, is_axiom ? "axiom after the consequence" : "more than one consequence");
        field(s, n, &k, &fs, &fl);
        if (fl == 0)
            return lfail(err, errsz, line, "%s line without an id", is_axiom ? "axiom" : "consequence");
        excerpt(s + fs, fl, t, sizeof t);
        ok = check_name(s + fs, fl, 1);
        if (ok == 0)
            return lfail(err, errsz, line, "%s is not a valid id", t);
        if (ok < 0)
            return lfail(err, errsz, line, "id %s is longer than %d characters", t, AG_MAX_NAME);
        while (k < n && s[k] == ' ')
            k++;
        if (k == n)
            return lfail(err, errsz, line, "%s %s has no formula", is_axiom ? "axiom" : "consequence", t);
        memset(&f, 0, sizeof f);
        if (parse_line_formula(P, s + k, n - k, line, &f, err, errsz) < 0) {
            free_formula(&f);
            return -1;
        }
        memcpy(f.id, s + fs, (size_t)fl);
        f.id[fl] = '\0';
        if (f.nregs > P->max_regs)
            P->max_regs = f.nregs;
        if (is_axiom) {
            if (P->naxioms == P->cap_axioms) {
                P->cap_axioms = P->cap_axioms ? 2 * P->cap_axioms : 8;
                P->axioms = ag_realloc(P->axioms, (size_t)P->cap_axioms * sizeof *P->axioms);
            }
            P->axioms[P->naxioms++] = f;
            *state = 1;
        } else {
            P->conseq = f;
            *state = 2;
        }
        return 0;
    }
    excerpt(s + ks, kl, t, sizeof t);
    return lfail(err, errsz, line, "unknown line type %s (expected symbol, axiom or consequence)", t);
}

int ag_parse_problem(const char *text, size_t len, AgProblem *P, char *err, size_t errsz)
{
    size_t i = 0, j;
    int line = 1, state = 0;
    memset(P, 0, sizeof *P);
    P->max_regs = AG_MAX_VARS;
    for (j = 0; j < len; ++j) {
        unsigned char c = (unsigned char)text[j];
        if (c == '\n') {
            line++;
        } else if (c < 0x20 || c > 0x7e) {
            return lfail(err, errsz, line,
                         "byte 0x%02x is not allowed (only printable ASCII, spaces and newlines)", c);
        }
    }
    line = 0;
    while (i < len) {
        size_t start = i;
        while (i < len && text[i] != '\n')
            i++;
        line++;
        if (i - start > (size_t)AG_MAX_INPUT)
            return lfail(err, errsz, line, "line too long");
        if (process_line(P, text + start, (int)(i - start), line, &state, err, errsz) < 0)
            return -1;
        if (i < len)
            i++; /* the newline */
    }
    if (state != 2)
        return lfail(err, errsz, 0, "missing consequence line");
    return 0;
}

void ag_free_problem(AgProblem *P)
{
    int i;
    for (i = 0; i < P->naxioms; ++i)
        free_formula(&P->axioms[i]);
    free(P->axioms);
    free_formula(&P->conseq);
    memset(P, 0, sizeof *P);
}
