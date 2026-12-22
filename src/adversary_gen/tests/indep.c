/* indep: an independent checker for advgen's output.  It shares no code with
   advgen: its own problem reader (generic S-expressions), its own evaluator
   (variables looked up by name), its own JSON reader, and a brute-force L1
   that generates every structure and decides canonicity by trying every
   permutation.

     indep witness PROBLEM OUT                re-check a WITNESS (any level)
     indep l1 PROBLEM OUT CAP MAXSIZE         recompute L1 by brute force, compare
     indep l3 PROBLEM OUT SEED RESTARTS STEPS SIZES   check an L3 result
     indep error OUT                          check an error object

   Exit status 0 when the check passes, 1 when it fails, 3 when the brute
   force would be too large or the command line is wrong. */
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void fail(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    fprintf(stdout, "indep: ");
    vfprintf(stdout, fmt, ap);
    fprintf(stdout, "\n");
    va_end(ap);
    exit(1);
}

static void *xmalloc(size_t n)
{
    void *p = malloc(n ? n : 1);
    if (!p) {
        fprintf(stdout, "indep: out of memory\n");
        exit(3);
    }
    return p;
}

static char *slurp(const char *path, size_t *len)
{
    FILE *f = fopen(path, "rb");
    size_t cap = 4096, n = 0, got;
    char *b;
    if (!f) {
        fprintf(stdout, "indep: cannot open %s\n", path);
        exit(3);
    }
    b = xmalloc(cap + 1);
    while ((got = fread(b + n, 1, cap - n, f)) > 0) {
        n += got;
        if (n == cap) {
            char *nb;
            cap *= 2;
            nb = realloc(b, cap + 1);
            if (!nb)
                exit(3);
            b = nb;
        }
    }
    fclose(f);
    b[n] = '\0';
    if (len)
        *len = n;
    return b;
}

/* ---------------- S-expressions and the problem ---------------- */

typedef struct Sx {
    char *atom; /* NULL for a list */
    struct Sx **kid;
    int nkid;
} Sx;

static Sx *sx_read(const char **pp)
{
    const char *p = *pp;
    Sx *x = xmalloc(sizeof *x);
    x->atom = NULL;
    x->kid = NULL;
    x->nkid = 0;
    while (*p == ' ')
        p++;
    if (*p == '(') {
        int cap = 0;
        p++;
        for (;;) {
            while (*p == ' ')
                p++;
            if (*p == ')') {
                p++;
                break;
            }
            if (*p == '\0' || *p == '\n')
                fail("unbalanced parentheses in the problem");
            if (x->nkid == cap) {
                cap = cap ? 2 * cap : 4;
                x->kid = realloc(x->kid, (size_t)cap * sizeof *x->kid);
                if (!x->kid)
                    exit(3);
            }
            x->kid[x->nkid++] = sx_read(&p);
        }
    } else {
        const char *s = p;
        size_t n;
        while (*p && *p != ' ' && *p != '(' && *p != ')' && *p != '\n')
            p++;
        n = (size_t)(p - s);
        if (n == 0)
            fail("empty atom in the problem");
        x->atom = xmalloc(n + 1);
        memcpy(x->atom, s, n);
        x->atom[n] = '\0';
    }
    *pp = p;
    return x;
}

#define MAXS 16
typedef struct {
    int nsym;
    char name[MAXS][100];
    int arity[MAXS];
    int nax;
    Sx *ax[512];
    Sx *con;
} Problem;

static void read_problem(const char *path, Problem *P)
{
    char *text = slurp(path, NULL), *line = text;
    memset(P, 0, sizeof *P);
    while (*line) {
        char *end = strchr(line, '\n'), kw[32];
        const char *p = line;
        int kl = 0;
        if (end)
            *end = '\0';
        while (*p == ' ')
            p++;
        while (p[kl] && p[kl] != ' ' && kl < 31) {
            kw[kl] = p[kl];
            kl++;
        }
        kw[kl] = '\0';
        p += kl;
        if (strcmp(kw, "symbol") == 0) {
            if (sscanf(p, "%99s %d", P->name[P->nsym], &P->arity[P->nsym]) != 2)
                fail("bad symbol line");
            P->nsym++;
        } else if (strcmp(kw, "axiom") == 0 || strcmp(kw, "consequence") == 0) {
            Sx *f;
            while (*p == ' ')
                p++;
            while (*p && *p != ' ') /* the id */
                p++;
            f = sx_read(&p);
            if (kw[0] == 'a')
                P->ax[P->nax++] = f;
            else
                P->con = f;
        } else if (kl != 0) {
            fail("unknown line in the problem");
        }
        if (!end)
            break;
        line = end + 1;
    }
    if (!P->con)
        fail("problem without consequence");
}

static int sym_index(const Problem *P, const char *name)
{
    int s;
    for (s = 0; s < P->nsym; ++s)
        if (strcmp(P->name[s], name) == 0)
            return s;
    return -1;
}

/* ---------------- evaluation by names ---------------- */

typedef struct {
    const Problem *P;
    int n;
    int *tab[MAXS];
    const char *bname[64];
    int bval[64];
    int nb;
} Ctx;

static int term(Ctx *c, const Sx *t)
{
    int s, j, idx = 0;
    if (t->atom) {
        s = sym_index(c->P, t->atom);
        if (s >= 0 && c->P->arity[s] == 0)
            return c->tab[s][0];
        for (j = c->nb - 1; j >= 0; --j)
            if (strcmp(c->bname[j], t->atom) == 0)
                return c->bval[j];
        fail("unbound name %s", t->atom);
    }
    if (t->nkid < 1 || !t->kid[0]->atom || (s = sym_index(c->P, t->kid[0]->atom)) < 0)
        fail("bad term");
    if (t->nkid != c->P->arity[s] + 1)
        fail("wrong number of arguments");
    for (j = 1; j < t->nkid; ++j)
        idx = idx * c->n + term(c, t->kid[j]);
    return c->tab[s][idx];
}

static int holds(Ctx *c, const Sx *f)
{
    const char *h;
    int j;
    if (f->atom) {
        if (strcmp(f->atom, "true") == 0)
            return 1;
        if (strcmp(f->atom, "false") == 0)
            return 0;
        fail("bad formula atom %s", f->atom);
    }
    if (f->nkid < 1 || !f->kid[0]->atom)
        fail("bad formula");
    h = f->kid[0]->atom;
    if (strcmp(h, "forall") == 0 || strcmp(h, "exists") == 0) {
        const Sx *vars = f->kid[1];
        int k = vars->nkid, base = c->nb, univ = h[0] == 'f', result = univ;
        for (j = 0; j < k; ++j) {
            c->bname[base + j] = vars->kid[j]->atom;
            c->bval[base + j] = 0;
        }
        c->nb += k;
        for (;;) {
            int v = holds(c, f->kid[2]);
            if (univ && !v) {
                result = 0;
                break;
            }
            if (!univ && v) {
                result = 1;
                break;
            }
            j = k - 1;
            while (j >= 0 && ++c->bval[base + j] == c->n) {
                c->bval[base + j] = 0;
                j--;
            }
            if (j < 0)
                break;
        }
        c->nb = base;
        return result;
    }
    if (strcmp(h, "=") == 0)
        return term(c, f->kid[1]) == term(c, f->kid[2]);
    if (strcmp(h, "not") == 0)
        return !holds(c, f->kid[1]);
    if (strcmp(h, "and") == 0) {
        for (j = 1; j < f->nkid; ++j)
            if (!holds(c, f->kid[j]))
                return 0;
        return 1;
    }
    if (strcmp(h, "or") == 0) {
        for (j = 1; j < f->nkid; ++j)
            if (holds(c, f->kid[j]))
                return 1;
        return 0;
    }
    if (strcmp(h, "implies") == 0)
        return !holds(c, f->kid[1]) || holds(c, f->kid[2]);
    fail("unknown connective %s", h);
    return 0;
}

static int is_forall(const Sx *f)
{
    return !f->atom && f->nkid == 3 && f->kid[0]->atom && strcmp(f->kid[0]->atom, "forall") == 0;
}

/* First tuple (row-major) of the consequence's outer forall variables under
   which its body is false; returns 0 if there is none. */
static int first_falsifying(Ctx *c, int *vals, int *k)
{
    const Sx *con = c->P->con;
    int j;
    if (!is_forall(con)) {
        *k = 0;
        return !holds(c, con);
    }
    *k = con->kid[1]->nkid;
    for (j = 0; j < *k; ++j) {
        c->bname[j] = con->kid[1]->kid[j]->atom;
        c->bval[j] = 0;
    }
    c->nb = *k;
    for (;;) {
        if (!holds(c, con->kid[2])) {
            for (j = 0; j < *k; ++j)
                vals[j] = c->bval[j];
            c->nb = 0;
            return 1;
        }
        j = *k - 1;
        while (j >= 0 && ++c->bval[j] == c->n) {
            c->bval[j] = 0;
            j--;
        }
        if (j < 0) {
            c->nb = 0;
            return 0;
        }
    }
}

/* ---------------- JSON ---------------- */

enum { J_OBJ, J_ARR, J_STR, J_NUM, J_LIT };
typedef struct Js {
    int type;
    char *text; /* string contents, number text or literal */
    struct Js **v;
    char **key;
    int n;
} Js;

static void js_ws(const char **p)
{
    while (**p == ' ' || **p == '\n' || **p == '\t' || **p == '\r')
        (*p)++;
}

static char *js_string(const char **pp)
{
    const char *p = *pp;
    char *out = xmalloc(strlen(p) + 1);
    size_t n = 0;
    if (*p != '"')
        fail("JSON: expected a string");
    p++;
    while (*p != '"') {
        if (*p == '\0')
            fail("JSON: unterminated string");
        if (*p == '\\') {
            p++;
            if (*p == 'u') {
                unsigned v = 0;
                int i;
                for (i = 1; i <= 4; ++i) {
                    char h = p[i];
                    v = v * 16 + (unsigned)(h >= 'a' ? h - 'a' + 10 : h >= 'A' ? h - 'A' + 10 : h - '0');
                }
                out[n++] = (char)v;
                p += 5;
                continue;
            }
            out[n++] = *p == 'n' ? '\n' : *p == 't' ? '\t' : *p;
            p++;
            continue;
        }
        out[n++] = *p++;
    }
    out[n] = '\0';
    *pp = p + 1;
    return out;
}

static Js *js_value(const char **pp)
{
    Js *j = xmalloc(sizeof *j);
    const char *p;
    memset(j, 0, sizeof *j);
    js_ws(pp);
    p = *pp;
    if (*p == '{' || *p == '[') {
        int obj = *p == '{', cap = 0;
        j->type = obj ? J_OBJ : J_ARR;
        p++;
        js_ws(&p);
        if (*p == (obj ? '}' : ']')) {
            *pp = p + 1;
            return j;
        }
        for (;;) {
            if (j->n == cap) {
                cap = cap ? 2 * cap : 8;
                j->v = realloc(j->v, (size_t)cap * sizeof *j->v);
                j->key = realloc(j->key, (size_t)cap * sizeof *j->key);
                if (!j->v || !j->key)
                    exit(3);
            }
            js_ws(&p);
            if (obj) {
                j->key[j->n] = js_string(&p);
                js_ws(&p);
                if (*p != ':')
                    fail("JSON: expected ':'");
                p++;
            } else {
                j->key[j->n] = NULL;
            }
            j->v[j->n] = js_value(&p);
            j->n++;
            js_ws(&p);
            if (*p == ',') {
                p++;
                continue;
            }
            if (*p == (obj ? '}' : ']')) {
                p++;
                break;
            }
            fail("JSON: expected ',' or a closing bracket");
        }
        *pp = p;
        return j;
    }
    if (*p == '"') {
        j->type = J_STR;
        j->text = js_string(&p);
        *pp = p;
        return j;
    }
    if (*p == '-' || (*p >= '0' && *p <= '9')) {
        const char *s = p;
        j->type = J_NUM;
        if (*p == '-')
            p++;
        while (*p >= '0' && *p <= '9')
            p++;
        if (*p == '.' || *p == 'e' || *p == 'E')
            fail("JSON: non-integer number");
        j->text = xmalloc((size_t)(p - s) + 1);
        memcpy(j->text, s, (size_t)(p - s));
        j->text[p - s] = '\0';
        if (j->text[0] == '0' && j->text[1] != '\0')
            fail("JSON: number with a leading zero");
        *pp = p;
        return j;
    }
    fail("JSON: unexpected character '%c'", *p);
    return NULL;
}

/* The whole output: one object on one line, no whitespace inside. */
static Js *read_output(const char *path, char **rawp)
{
    size_t len;
    char *raw = slurp(path, &len);
    const char *p = raw;
    Js *j;
    size_t i;
    if (len == 0 || raw[len - 1] != '\n')
        fail("output does not end with a newline");
    {   /* no whitespace between tokens (string contents may hold spaces) */
        int in_str = 0;
        for (i = 0; i + 1 < len; ++i) {
            if (in_str) {
                if (raw[i] == '\\')
                    i++;
                else if (raw[i] == '"')
                    in_str = 0;
                else if (raw[i] == '\n' || raw[i] == '\t' || raw[i] == '\r')
                    fail("raw control character inside a string (offset %zu)", i);
            } else if (raw[i] == '"') {
                in_str = 1;
            } else if (raw[i] == ' ' || raw[i] == '\n' || raw[i] == '\t' || raw[i] == '\r') {
                fail("output has whitespace between tokens (offset %zu)", i);
            }
        }
    }
    j = js_value(&p);
    if (j->type != J_OBJ)
        fail("output is not an object");
    if (strcmp(p, "\n") != 0)
        fail("text after the object");
    if (rawp)
        *rawp = raw;
    return j;
}

static Js *get(const Js *o, const char *key)
{
    int i;
    for (i = 0; i < o->n; ++i)
        if (strcmp(o->key[i], key) == 0)
            return o->v[i];
    return NULL;
}

static void expect_keys(const Js *o, const char *const *keys, int nk, const char *what)
{
    int i;
    if (o->type != J_OBJ || o->n != nk)
        fail("%s: expected %d keys, found %d", what, nk, o->type == J_OBJ ? o->n : -1);
    for (i = 0; i < nk; ++i)
        if (strcmp(o->key[i], keys[i]) != 0)
            fail("%s: key %d is \"%s\", expected \"%s\"", what, i, o->key[i], keys[i]);
}

static uint64_t num(const Js *j, const char *what)
{
    uint64_t v = 0;
    const char *s;
    if (!j || j->type != J_NUM || j->text[0] == '-')
        fail("%s: expected a non-negative integer", what);
    for (s = j->text; *s; ++s) {
        if (v > (UINT64_MAX - (uint64_t)(*s - '0')) / 10)
            fail("%s: integer beyond 64 bits", what);
        v = v * 10 + (uint64_t)(*s - '0');
    }
    return v;
}

static const char *str(const Js *j, const char *what)
{
    if (!j || j->type != J_STR)
        fail("%s: expected a string", what);
    return j->text;
}

/* ---------------- witness check ---------------- */

static int64_t ipow(int64_t b, int e)
{
    int64_t r = 1;
    while (e-- > 0)
        r *= b;
    return r;
}

static void check_witness(const Problem *P, const Js *o)
{
    static const char *const keys[] = {"verdict", "level", "n", "structure", "assignment", "consumed"};
    const Js *st, *as;
    Ctx c;
    int s, i, n, k;
    expect_keys(o, keys, 6, "WITNESS");
    n = (int)num(get(o, "n"), "n");
    if (n < 1 || n > 255)
        fail("n out of range");
    st = get(o, "structure");
    as = get(o, "assignment");
    if (st->type != J_OBJ || st->n != P->nsym)
        fail("structure must map each of the %d symbols", P->nsym);
    memset(&c, 0, sizeof c);
    c.P = P;
    c.n = n;
    for (s = 0; s < P->nsym; ++s) {
        const Js *arr = st->v[s];
        int64_t sz = ipow(n, P->arity[s]);
        if (strcmp(st->key[s], P->name[s]) != 0)
            fail("structure key %d is %s, expected %s", s, st->key[s], P->name[s]);
        if (arr->type != J_ARR || arr->n != sz)
            fail("table of %s must have %lld values", P->name[s], (long long)sz);
        c.tab[s] = xmalloc((size_t)sz * sizeof(int));
        for (i = 0; i < arr->n; ++i) {
            uint64_t v = num(arr->v[i], "table value");
            if (v >= (uint64_t)n)
                fail("table value out of range");
            c.tab[s][i] = (int)v;
        }
    }
    for (i = 0; i < P->nax; ++i)
        if (!holds(&c, P->ax[i]))
            fail("axiom %d is false in the reported structure", i + 1);
    if (as->type != J_OBJ)
        fail("assignment is not an object");
    if (is_forall(P->con)) {
        const Sx *vars = P->con->kid[1];
        k = vars->nkid;
        if (as->n != k)
            fail("assignment has %d variables, the outer forall has %d", as->n, k);
        for (i = 0; i < k; ++i) {
            uint64_t v = num(as->v[i], "assignment value");
            if (strcmp(as->key[i], vars->kid[i]->atom) != 0)
                fail("assignment key %d is %s, expected %s", i, as->key[i], vars->kid[i]->atom);
            if (v >= (uint64_t)n)
                fail("assignment value out of range");
            c.bname[i] = vars->kid[i]->atom;
            c.bval[i] = (int)v;
        }
        c.nb = k;
        if (holds(&c, P->con->kid[2]))
            fail("the consequence's body is true under the reported assignment");
    } else {
        if (as->n != 0)
            fail("assignment must be empty when the consequence does not begin with forall");
        if (holds(&c, P->con))
            fail("the consequence is true in the reported structure");
    }
}

/* ---------------- brute-force L1 ---------------- */

typedef struct {
    int verdict; /* 0 WITNESS, 1 EXHAUSTED */
    int n;
    int stopped_before;
    uint64_t next_classes;
    uint64_t classes, per_size[16];
    int sizes;
    uint8_t enc[256];
    int vals[16], nvals;
} Expect;

static int perms_of(int n, int *out)
{
    int a[16], used[16], cnt = 0, d = 0, i;
    memset(used, 0, sizeof used);
    a[0] = -1;
    while (d >= 0) {
        if (d == n) {
            memcpy(out + cnt * n, a, (size_t)n * sizeof(int));
            cnt++;
            d--;
            if (d >= 0)
                used[a[d]] = 0;
            continue;
        }
        for (i = a[d] + 1; i < n && used[i]; ++i)
            ;
        if (i >= n) {
            a[d] = -1;
            d--;
            if (d >= 0)
                used[a[d]] = 0;
            continue;
        }
        a[d] = i;
        used[i] = 1;
        d++;
        if (d < n)
            a[d] = -1;
    }
    return cnt;
}

static void brute_l1(const Problem *P, uint64_t cap, int maxsize, Expect *E)
{
    uint64_t examined = 0;
    int n;
    memset(E, 0, sizeof *E);
    for (n = 1; n <= maxsize; ++n) {
        int off[MAXS], N = 0, s, np, q, pos, found = 0, inv[16];
        int64_t total = 1;
        uint64_t count = 0, rank = 0;
        uint8_t S[256], T[256], W[256];
        int *perms;
        Ctx c;
        for (s = 0; s < P->nsym; ++s) {
            off[s] = N;
            N += (int)ipow(n, P->arity[s]);
        }
        for (q = 0; q < N; ++q) {
            total *= n;
            if (total > 60000000) {
                fprintf(stdout, "indep: size %d has too many structures for brute force\n", n);
                exit(3);
            }
        }
        perms = xmalloc((size_t)(ipow(n, 1) * 40320 + 1) * sizeof(int));
        np = perms_of(n, perms);
        memset(&c, 0, sizeof c);
        c.P = P;
        c.n = n;
        for (s = 0; s < P->nsym; ++s)
            c.tab[s] = xmalloc((size_t)ipow(n, P->arity[s]) * sizeof(int));
        memset(S, 0, sizeof S);
        for (;;) {
            int canon = 1;
            for (q = 0; q < np && canon; ++q) {
                const int *p = perms + q * n;
                int t;
                for (t = 0; t < n; ++t)
                    inv[p[t]] = t;
                /* T(t) = p(S(p^-1(t))) for every symbol and tuple t */
                for (s = 0; s < P->nsym && canon; ++s) {
                    int64_t sz = ipow(n, P->arity[s]), r;
                    for (r = 0; r < sz; ++r) {
                        int64_t x = r, src = 0, mul = 1;
                        int a;
                        for (a = 0; a < P->arity[s]; ++a) { /* last digit first */
                            src += mul * inv[x % n];
                            mul *= n;
                            x /= n;
                        }
                        T[off[s] + r] = (uint8_t)p[S[off[s] + src]];
                    }
                }
                if (memcmp(T, S, (size_t)N) < 0)
                    canon = 0;
            }
            if (canon) {
                count++;
                if (!found && examined + count <= cap) {
                    int ok = 1, i;
                    for (s = 0; s < P->nsym; ++s) {
                        int64_t sz = ipow(n, P->arity[s]), r;
                        for (r = 0; r < sz; ++r)
                            c.tab[s][r] = S[off[s] + r];
                    }
                    for (i = 0; i < P->nax && ok; ++i)
                        ok = holds(&c, P->ax[i]);
                    if (ok && !holds(&c, P->con)) {
                        found = 1;
                        rank = count;
                        memcpy(W, S, (size_t)N);
                        if (!first_falsifying(&c, E->vals, &E->nvals))
                            fail("internal: no falsifying tuple");
                    }
                }
            }
            pos = N - 1;
            while (pos >= 0 && ++S[pos] == n) {
                S[pos] = 0;
                pos--;
            }
            if (pos < 0)
                break;
        }
        free(perms);
        for (s = 0; s < P->nsym; ++s)
            free(c.tab[s]);
        if (examined + count > cap) {
            E->verdict = 1;
            E->n = n - 1;
            E->stopped_before = n;
            E->next_classes = count;
            E->classes = examined;
            E->sizes = n - 1;
            return;
        }
        if (found) {
            E->verdict = 0;
            E->n = n;
            memcpy(E->enc, W, (size_t)N);
            E->per_size[n] = rank;
            E->classes = examined + rank;
            E->sizes = n;
            return;
        }
        examined += count;
        E->per_size[n] = count;
    }
    E->verdict = 1;
    E->n = maxsize;
    E->classes = examined;
    E->sizes = maxsize;
}

static void check_l1_consumed(const Js *cons, const Expect *E)
{
    static const char *const ckeys[] = {"classes", "structures", "classes_per_size"};
    const Js *cps;
    int i;
    expect_keys(cons, ckeys, 3, "consumed");
    if (num(get(cons, "classes"), "classes") != E->classes)
        fail("consumed.classes %llu, brute force %llu", (unsigned long long)num(get(cons, "classes"), "classes"),
             (unsigned long long)E->classes);
    if (num(get(cons, "structures"), "structures") < E->classes)
        fail("consumed.structures below consumed.classes");
    cps = get(cons, "classes_per_size");
    if (cps->type != J_OBJ || cps->n != E->sizes)
        fail("classes_per_size must have %d keys", E->sizes);
    for (i = 0; i < E->sizes; ++i) {
        char k[16];
        snprintf(k, sizeof k, "%d", i + 1);
        if (strcmp(cps->key[i], k) != 0)
            fail("classes_per_size key %d is %s", i, cps->key[i]);
        if (num(cps->v[i], "classes_per_size") != E->per_size[i + 1])
            fail("classes_per_size[%s] = %llu, brute force %llu", k,
                 (unsigned long long)num(cps->v[i], "classes_per_size"), (unsigned long long)E->per_size[i + 1]);
    }
}

static void cmd_l1(const char *prob, const char *out, uint64_t cap, int maxsize)
{
    Problem P;
    Expect E;
    Js *o;
    const char *verdict;
    read_problem(prob, &P);
    o = read_output(out, NULL);
    brute_l1(&P, cap, maxsize, &E);
    verdict = str(get(o, "verdict"), "verdict");
    if (strcmp(str(get(o, "level"), "level"), "L1") != 0)
        fail("level is not L1");
    if (E.verdict == 0) {
        const Js *st, *as;
        int s, i, pos = 0;
        if (strcmp(verdict, "WITNESS") != 0)
            fail("brute force finds a witness at n=%d, advgen says %s", E.n, verdict);
        check_witness(&P, o);
        if ((int)num(get(o, "n"), "n") != E.n)
            fail("witness size differs");
        st = get(o, "structure");
        for (s = 0; s < P.nsym; ++s)
            for (i = 0; i < st->v[s]->n; ++i)
                if (num(st->v[s]->v[i], "value") != E.enc[pos++])
                    fail("witness is not the first canonical countermodel (symbol %s, entry %d)", P.name[s], i);
        as = get(o, "assignment");
        if (as->n != E.nvals)
            fail("assignment size differs");
        for (i = 0; i < E.nvals; ++i)
            if ((int)num(as->v[i], "value") != E.vals[i])
                fail("assignment is not the first falsifying tuple in row-major order");
        check_l1_consumed(get(o, "consumed"), &E);
    } else {
        static const char *const k4[] = {"verdict", "level", "n", "sizes_exhausted", "consumed"};
        static const char *const k6[] = {"verdict", "level", "n", "sizes_exhausted", "stopped_before",
                                         "classes_at_next_size", "consumed"};
        const Js *se;
        int i;
        if (strcmp(verdict, "EXHAUSTED") != 0)
            fail("brute force says EXHAUSTED(%d), advgen says %s", E.n, verdict);
        if (E.stopped_before)
            expect_keys(o, k6, 7, "EXHAUSTED");
        else
            expect_keys(o, k4, 5, "EXHAUSTED");
        if ((int)num(get(o, "n"), "n") != E.n)
            fail("EXHAUSTED n=%llu, brute force %d", (unsigned long long)num(get(o, "n"), "n"), E.n);
        se = get(o, "sizes_exhausted");
        if (se->type != J_ARR || se->n != E.n)
            fail("sizes_exhausted must list 1..%d", E.n);
        for (i = 0; i < se->n; ++i)
            if ((int)num(se->v[i], "size") != i + 1)
                fail("sizes_exhausted must list 1..%d", E.n);
        if (E.stopped_before) {
            if ((int)num(get(o, "stopped_before"), "stopped_before") != E.stopped_before)
                fail("stopped_before differs");
            if (num(get(o, "classes_at_next_size"), "classes_at_next_size") != E.next_classes)
                fail("classes_at_next_size %s, brute force %llu", get(o, "classes_at_next_size")->text,
                     (unsigned long long)E.next_classes);
        }
        check_l1_consumed(get(o, "consumed"), &E);
    }
}

static void cmd_witness(const char *prob, const char *out)
{
    Problem P;
    Js *o;
    read_problem(prob, &P);
    o = read_output(out, NULL);
    if (strcmp(str(get(o, "verdict"), "verdict"), "WITNESS") != 0)
        fail("not a WITNESS");
    check_witness(&P, o);
}

static void cmd_l3(const char *prob, const char *out, const char *seed, uint64_t restarts, uint64_t steps,
                   const char *sizes)
{
    static const char *const ckeys[] = {"seed", "restarts", "steps", "models"};
    Problem P;
    Js *o, *cons;
    const char *verdict;
    uint64_t r, st, m, list[64];
    int nl = 0;
    const char *p = sizes;
    read_problem(prob, &P);
    o = read_output(out, NULL);
    while (*p) {
        list[nl++] = strtoull(p, NULL, 10);
        p = strchr(p, ',');
        if (!p)
            break;
        p++;
    }
    verdict = str(get(o, "verdict"), "verdict");
    if (strcmp(str(get(o, "level"), "level"), "L3") != 0)
        fail("level is not L3");
    cons = get(o, "consumed");
    if (!cons)
        fail("no consumed");
    expect_keys(cons, ckeys, 4, "consumed");
    if (strcmp(get(cons, "seed")->text, seed) != 0)
        fail("consumed.seed %s, expected %s", get(cons, "seed")->text, seed);
    r = num(get(cons, "restarts"), "restarts");
    st = num(get(cons, "steps"), "steps");
    m = num(get(cons, "models"), "models");
    if (r > restarts || m > r || st > r * steps)
        fail("consumed out of bounds: restarts %llu steps %llu models %llu", (unsigned long long)r,
             (unsigned long long)st, (unsigned long long)m);
    if (strcmp(verdict, "BUDGET_SPENT") == 0) {
        static const char *const k[] = {"verdict", "level", "consumed"};
        expect_keys(o, k, 3, "BUDGET_SPENT");
        if (r != restarts)
            fail("BUDGET_SPENT before every restart was used");
    } else if (strcmp(verdict, "WITNESS") == 0) {
        check_witness(&P, o);
        if (r == 0 || m == 0)
            fail("a witness without a restart or a model");
        if (num(get(o, "n"), "n") != list[(r - 1) % (uint64_t)nl])
            fail("witness size is not the size of restart %llu", (unsigned long long)(r - 1));
    } else if (strcmp(verdict, "UNAVAILABLE") == 0) {
        static const char *const k[] = {"verdict", "level", "reason", "consumed"};
        expect_keys(o, k, 4, "UNAVAILABLE");
        str(get(o, "reason"), "reason");
    } else {
        fail("verdict %s is not possible at L3", verdict);
    }
}

static void cmd_error(const char *out)
{
    char *raw;
    size_t len;
    const char *p;
    Js *o;
    raw = slurp(out, &len);
    if (strncmp(raw, "{\"error\": \"", 11) != 0)
        fail("error output does not start with {\"error\": \"");
    if (len < 3 || strcmp(raw + len - 3, "\"}\n") != 0)
        fail("error output does not end with \"} and a newline");
    p = raw;
    o = js_value(&p);
    if (o->type != J_OBJ || o->n != 1 || strcmp(o->key[0], "error") != 0 || o->v[0]->type != J_STR)
        fail("error output is not {\"error\": <string>}");
    if (strcmp(p, "\n") != 0)
        fail("text after the error object");
    if (o->v[0]->text[0] == '\0')
        fail("empty error message");
}

int main(int argc, char **argv)
{
    uint64_t a, b;
    if (argc == 4 && strcmp(argv[1], "witness") == 0) {
        cmd_witness(argv[2], argv[3]);
    } else if (argc == 6 && strcmp(argv[1], "l1") == 0) {
        a = strtoull(argv[4], NULL, 10);
        cmd_l1(argv[2], argv[3], a, atoi(argv[5]));
    } else if (argc == 8 && strcmp(argv[1], "l3") == 0) {
        a = strtoull(argv[5], NULL, 10);
        b = strtoull(argv[6], NULL, 10);
        cmd_l3(argv[2], argv[3], argv[4], a, b, argv[7]);
    } else if (argc == 3 && strcmp(argv[1], "error") == 0) {
        cmd_error(argv[2]);
    } else {
        fprintf(stdout, "usage: indep witness|l1|l3|error ...\n");
        return 3;
    }
    return 0;
}
