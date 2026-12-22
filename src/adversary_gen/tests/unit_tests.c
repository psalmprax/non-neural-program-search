/* Unit tests for advgen's modules: PRNG, Burnside counts, the orderly
   enumerator (against brute force written here), the parser's acceptance and
   refusals, and the evaluator.  The brute force in this file does not use the
   enumerator's code: it applies permutations by pushing entries forward and
   compares whole encodings. */
#include "advgen.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_pass, g_fail;

#define CHECK(cond, ...)                                                                           \
    do {                                                                                           \
        if (cond) {                                                                                \
            g_pass++;                                                                              \
        } else {                                                                                   \
            g_fail++;                                                                              \
            printf("  FAIL %s:%d: ", __FILE__, __LINE__);                                          \
            printf(__VA_ARGS__);                                                                   \
            printf("\n");                                                                          \
        }                                                                                          \
    } while (0)

/* ---- PRNG ---- */

static void test_rng(void)
{
    static const struct {
        uint64_t seed, v[3];
    } kv[] = {
        /* reference values computed by a separate Python implementation of the
           interface's formula; seed 0 is also the published splitmix64 vector */
        {0, {0xe220a8397b1dcdafULL, 0x6e789e6aa1b965f4ULL, 0x06c45d188009454fULL}},
        {1, {0x910a2dec89025cc1ULL, 0xbeeb8da1658eec67ULL, 0xf893a2eefb32555eULL}},
        {18446744073709551615ULL, {0xe4d971771b652c20ULL, 0xe99ff867dbf682c9ULL, 0x382ff84cb27281e9ULL}},
    };
    size_t t;
    int i, m;
    for (t = 0; t < sizeof kv / sizeof kv[0]; ++t) {
        AgRng r = {kv[t].seed};
        for (i = 0; i < 3; ++i) {
            uint64_t x = ag_rng_next(&r);
            CHECK(x == kv[t].v[i], "splitmix64 seed %llu draw %d = %016llx", (unsigned long long)kv[t].seed, i,
                  (unsigned long long)x);
        }
    }
    /* below(m): in range, rough uniformity, and below(1) == 0 */
    for (m = 1; m <= 7; ++m) {
        AgRng r = {42};
        long cnt[7] = {0, 0, 0, 0, 0, 0, 0};
        int ok = 1, j;
        for (i = 0; i < 70000; ++i) {
            uint64_t x = ag_rng_below(&r, (uint64_t)m);
            if (x >= (uint64_t)m)
                ok = 0;
            else
                cnt[x]++;
        }
        CHECK(ok, "below(%d) out of range", m);
        for (j = 0; j < m; ++j)
            CHECK(cnt[j] > 70000 / m * 9 / 10 && cnt[j] < 70000 / m * 11 / 10, "below(%d) value %d count %ld", m,
                  j, cnt[j]);
    }
    /* rejection: below(m) draws again exactly when the draw is < 2^64 mod m */
    {
        AgRng a = {0}, b = {0};
        uint64_t x = ag_rng_below(&a, 3), raw = ag_rng_next(&b);
        CHECK(raw >= 1 && x == raw % 3 && a.state == b.state, "below(3) from the first draw");
    }
}

/* ---- Burnside ---- */

static uint64_t burnside_u64(int nsyms, const int *ar, int n)
{
    AgBig b;
    uint64_t v = 0;
    int i;
    ag_big_init(&b);
    if (ag_burnside(nsyms, ar, n, &b) != 0)
        v = UINT64_MAX;
    else if (b.len > 2)
        v = UINT64_MAX - 1;
    else
        for (i = b.len - 1; i >= 0; --i)
            v = (v << 32) | b.d[i];
    ag_big_free(&b);
    return v;
}

static void big_dec(int nsyms, const int *ar, int n, char *out, size_t outsz)
{
    AgBig b;
    AgBuf s = {NULL, 0, 0};
    ag_big_init(&b);
    ag_burnside(nsyms, ar, n, &b);
    ag_big_to_buf(&b, &s);
    snprintf(out, outsz, "%s", s.s);
    ag_buf_free(&s);
    ag_big_free(&b);
}

static void test_burnside_known(void)
{
    static const int bin[1] = {2}, un[1] = {1}, con[1] = {0}, con2[2] = {0, 0}, ter[1] = {3}, bin2[2] = {2, 2},
                     grp[3] = {2, 0, 1};
    static const uint64_t bin_c[4] = {1, 10, 3330, 178981952ULL};
    static const uint64_t un_c[8] = {1, 3, 7, 19, 47, 130, 343, 951};
    char dec[200];
    int n;
    for (n = 1; n <= 4; ++n)
        CHECK(burnside_u64(1, bin, n) == bin_c[n - 1], "binary n=%d: %llu", n,
              (unsigned long long)burnside_u64(1, bin, n));
    for (n = 1; n <= 8; ++n)
        CHECK(burnside_u64(1, un, n) == un_c[n - 1], "unary n=%d: %llu", n, (unsigned long long)burnside_u64(1, un, n));
    for (n = 1; n <= 8; ++n) {
        CHECK(burnside_u64(1, con, n) == 1, "constant n=%d", n);
        CHECK(burnside_u64(2, con2, n) == (n == 1 ? 1u : 2u), "two constants n=%d", n);
        CHECK(burnside_u64(0, con, n) == 1, "empty signature n=%d", n);
    }
    CHECK(burnside_u64(1, ter, 2) == 136, "ternary n=2");
    CHECK(burnside_u64(2, bin2, 2) == 136, "two binary n=2");
    /* two binary operations at n = 3: (3^18 + 3*81^2 + 2*27^2)/6, "about 6.5e7" */
    CHECK(burnside_u64(2, bin2, 3) == 64573605ULL, "two binary n=3: %llu", (unsigned long long)burnside_u64(2, bin2, 3));
    /* group signature (binary, constant, unary): 64 at n=2, (3^13 + 3*243)/6 at n=3 */
    CHECK(burnside_u64(3, grp, 2) == 64, "group signature n=2");
    CHECK(burnside_u64(3, grp, 3) == 265842, "group signature n=3");
    /* one ternary operation at n=3: (3^27 + 3*3^13 + 2*3^9)/6 by hand, and
       confirmed by a separate Python computation of the orbits on tuples */
    big_dec(1, ter, 3, dec, sizeof dec);
    CHECK(strcmp(dec, "1270933717887") == 0, "ternary n=3: %s", dec);
    {
        int many[8] = {3, 3, 3, 3, 3, 3, 3, 3};
        big_dec(8, many, 3, dec, sizeof dec);
        CHECK(strlen(dec) > 60, "eight ternary n=3 is a big number: %s", dec);
    }
}

/* ---- brute force: all structures, canonical = lexicographically smallest ---- */

typedef struct {
    int nsyms;
    int arity[AG_MAX_SYMS];
} Sig;

static int sig_layout(const Sig *g, int n, int *off)
{
    int s, k, N = 0;
    for (s = 0; s < g->nsyms; ++s) {
        int sz = 1;
        for (k = 0; k < g->arity[s]; ++k)
            sz *= n;
        off[s] = N;
        N += sz;
    }
    return N;
}

static int all_perms(int n, int *out) /* out: n! rows of n */
{
    int cnt = 0, a[AG_ENUM_MAX_N], c[AG_ENUM_MAX_N], i = 0, t;
    for (t = 0; t < n; ++t) {
        a[t] = t;
        c[t] = 0;
    }
    memcpy(out, a, (size_t)n * sizeof(int));
    cnt = 1;
    while (i < n) { /* Heap's algorithm */
        if (c[i] < i) {
            if (i % 2 == 0) {
                t = a[0];
                a[0] = a[i];
                a[i] = t;
            } else {
                t = a[c[i]];
                a[c[i]] = a[i];
                a[i] = t;
            }
            memcpy(out + cnt * n, a, (size_t)n * sizeof(int));
            cnt++;
            c[i]++;
            i = 0;
        } else {
            c[i] = 0;
            i++;
        }
    }
    return cnt;
}

/* image of S under p, pushing each entry forward: T(p(t)) = p(S(t)) */
static void push_forward(const Sig *g, int n, const int *off, const int *p, const uint8_t *S, uint8_t *T)
{
    int s, k;
    for (s = 0; s < g->nsyms; ++s) {
        int sz = 1, r;
        for (k = 0; k < g->arity[s]; ++k)
            sz *= n;
        for (r = 0; r < sz; ++r) {
            int x = r, d[AG_MAX_ARITY], r2 = 0;
            for (k = g->arity[s] - 1; k >= 0; --k) {
                d[k] = x % n;
                x /= n;
            }
            for (k = 0; k < g->arity[s]; ++k)
                r2 = r2 * n + p[d[k]];
            T[off[s] + r2] = (uint8_t)p[S[off[s] + r]];
        }
    }
}

typedef struct {
    uint8_t *data;
    size_t count, cap, width;
} EncList;

static void enc_push(EncList *L, const uint8_t *e)
{
    if (L->count == L->cap) {
        L->cap = L->cap ? 2 * L->cap : 64;
        L->data = realloc(L->data, L->cap * (L->width ? L->width : 1));
        if (!L->data)
            abort();
    }
    if (L->width)
        memcpy(L->data + L->count * L->width, e, L->width);
    L->count++;
}

static void brute_canonical(const Sig *g, int n, EncList *out)
{
    int off[AG_MAX_SYMS], N = sig_layout(g, n, off), np, q, pos;
    static int perms[5040 * 7]; /* n <= 7 */
    uint8_t S[64], T[64];
    np = all_perms(n, perms);
    memset(S, 0, sizeof S);
    out->width = (size_t)N;
    for (;;) {
        int canon = 1;
        for (q = 1; q < np && canon; ++q) { /* row 0 is the identity */
            push_forward(g, n, off, perms + q * n, S, T);
            if (memcmp(T, S, (size_t)N) < 0)
                canon = 0;
        }
        if (canon)
            enc_push(out, S);
        pos = N - 1; /* next encoding in lexicographic order */
        while (pos >= 0 && ++S[pos] == n) {
            S[pos] = 0;
            pos--;
        }
        if (pos < 0)
            break;
    }
}

static int collect_cb(const uint8_t *enc, void *ud)
{
    enc_push((EncList *)ud, enc);
    return 0;
}

static void test_enumerator_vs_brute(void)
{
    static const struct {
        Sig g;
        int maxn;
    } cases[] = {
        {{1, {2}}, 3},
        {{1, {1}}, 6},
        {{1, {0}}, 4},
        {{2, {0, 0}}, 4},
        {{0, {0}}, 3},
        {{2, {1, 1}}, 4},
        {{2, {2, 0}}, 3},
        {{2, {0, 2}}, 3},
        {{2, {2, 1}}, 3},
        {{2, {1, 2}}, 3},
        {{3, {2, 0, 1}}, 3},
        {{2, {1, 0}}, 4},
        {{1, {3}}, 2},
        {{2, {2, 2}}, 2},
        {{4, {0, 1, 2, 3}}, 2},
        {{3, {0, 0, 0}}, 4},
        {{2, {3, 0}}, 2},
        {{3, {0, 1, 0}}, 5},
    };
    size_t c;
    for (c = 0; c < sizeof cases / sizeof cases[0]; ++c) {
        int n;
        for (n = 1; n <= cases[c].maxn; ++n) {
            EncList bl = {NULL, 0, 0, 0}, el = {NULL, 0, 0, 0};
            AgEnumStats st;
            uint64_t gen = 0, bc;
            char err[200];
            int off[AG_MAX_SYMS], N = sig_layout(&cases[c].g, n, off), rc;
            brute_canonical(&cases[c].g, n, &bl);
            el.width = (size_t)N;
            st.generated = &gen;
            rc = ag_enumerate(cases[c].g.nsyms, cases[c].g.arity, n, collect_cb, &el, &st, err, sizeof err);
            bc = burnside_u64(cases[c].g.nsyms, cases[c].g.arity, n);
            CHECK(rc == 0, "case %zu n=%d enumerate failed: %s", c, n, err);
            CHECK(bl.count == bc, "case %zu n=%d brute %zu vs Burnside %llu", c, n, bl.count, (unsigned long long)bc);
            CHECK(el.count == bl.count && st.canonical == bl.count, "case %zu n=%d enumerated %zu vs brute %zu", c,
                  n, el.count, bl.count);
            CHECK(el.count == bl.count && (N == 0 || memcmp(el.data, bl.data, el.count * (size_t)N) == 0),
                  "case %zu n=%d representatives or their order differ", c, n);
            CHECK(gen >= el.count, "case %zu n=%d generated %llu < canonical", c, n, (unsigned long long)gen);
            free(bl.data);
            free(el.data);
        }
    }
}

/* ---- parser ---- */

static int parse_ok(const char *text, char *err, size_t errsz)
{
    AgProblem P;
    int r = ag_parse_problem(text, strlen(text), &P, err, errsz);
    ag_free_problem(&P);
    return r == 0;
}

static void test_parser(void)
{
    static const char *valid[] = {
        "consequence c true\n",
        "consequence c false",                                          /* no final newline */
        "\n   \nsymbol f 1\n\n  axiom a1 (forall (x) (= (f x) x))  \n\nconsequence c-1 true\n\n",
        "symbol mul 2\nconsequence c (forall(x y)(=(mul x y)(mul y x)))\n", /* parentheses need no spaces */
        "symbol mul 2\nconsequence c ( forall ( x y ) ( = ( mul x y ) ( mul y x ) ) )\n",
        "symbol e 0\nsymbol f 1\nconsequence c (forall (x) (= (f (e)) e))\n", /* (e) is the constant e */
        "symbol and 2\nsymbol not 1\nconsequence c (forall (or) (= (and or or) (not or)))\n", /* keywords as names */
        "symbol f 1\nconsequence c (forall (true) (= true (f true)))\n",
        "symbol f 2\nconsequence c (and (forall (x) (= x x)) (forall (x) (= (f x x) x)))\n", /* sibling reuse */
        "consequence c (forall (a b c d e f g h) (= a h))\n",              /* 8 variables */
        ("symbol a 0\nsymbol b 1\nsymbol c 2\nsymbol d 3\nsymbol e 0\nsymbol f 1\nsymbol g 2\nsymbol h 3\n"
         "consequence c (= (d a a a) (h e e e))\n"),                     /* 8 symbols */
        "consequence c (or false (implies true (not false)))\n",
        "consequence c (exists (x) (forall (y) (exists (z) (or (= x y) (= y z)))))\n",
        "axiom _a (forall (x) true)\naxiom _a (forall (x) true)\nconsequence c true\n", /* ids may repeat */
    };
    static const char *invalid[] = {
        "",
        "symbol f 1\n",
        "consequence c true\nconsequence d true\n",
        "consequence c true\naxiom a true\n",
        "axiom a true\nsymbol f 1\nconsequence c true\n",
        "symbol f 4\nconsequence c true\n",
        "symbol f 01\nconsequence c true\n",
        "symbol f -1\nconsequence c true\n",
        "symbol f\nconsequence c true\n",
        "symbol f 1 2\nconsequence c true\n",
        "symbol f 1\nsymbol f 2\nconsequence c true\n",
        ("symbol a 0\nsymbol b 0\nsymbol c 0\nsymbol d 0\nsymbol e 0\nsymbol f 0\nsymbol g 0\nsymbol h 0\nsymbol i 0\n"
         "consequence c true\n"),
        "symbol f-g 1\nconsequence c true\n",
        "symbol 1f 1\nconsequence c true\n",
        "symbol a2345678901234567890123456789012345678901234567890123456789012345 0\nconsequence c true\n",
        "consequence a.b true\n",
        "consequence a234567890123456789012345678901234567890123456789012345678901234x true\n",
        "axion a true\nconsequence c true\n",
        "consequence c\ttrue\n",
        "consequence c true\r\n",
        "consequence c tru\xc3\xa9\n",
        "symbol mul 2\nconsequence c (forall (x y) (= (mul x y) (mul y x))\n",
        "symbol mul 2\nconsequence c (forall (x y) (= (mul x y) (mul y x))))\n",
        "consequence c true true\n",
        "symbol f 1\nconsequence c (forall (x) (= (f y) x))\n",
        "symbol f 1\nconsequence c (forall (f) (= f f))\n",
        "consequence c (forall (x) (exists (x) (= x x)))\n",
        "consequence c (forall (x x) (= x x))\n",
        "consequence c (forall (a b c d e f g h) (exists (i) (= a i)))\n",
        "consequence c (forall () true)\n",
        "consequence c (forall x (= x x))\n",
        "consequence c (forall (x-1) (= x-1 x-1))\n",
        "symbol mul 2\nconsequence c (forall (x) (= (mul x) x))\n",
        "symbol mul 2\nconsequence c (forall (x) (= (mul x x x) x))\n",
        "symbol f 1\nconsequence c (forall (x) (= f x))\n",
        "symbol e 0\nconsequence c (forall (x) (= (e x) x))\n",
        "consequence c (forall (x) (= (g x) x))\n",
        "consequence c (forall (x) (= x x x))\n",
        "consequence c (forall (x) (= x))\n",
        "consequence c (not true false)\n",
        "consequence c (and true)\n",
        "consequence c (or)\n",
        "consequence c (implies true true true)\n",
        "consequence c (implies true)\n",
        "consequence c x\n",
        "symbol mul 2\nconsequence c (mul x x)\n",
        "consequence c (forall (x) (= (= x x) x))\n",
        "axiom a\nconsequence c true\n",
        "axiom\nconsequence c true\n",
        "consequence c (forall (x) (= x true))\n",
        "consequence c (forall (x) (= x 0))\n",
        "consequence c (true)\n",
        "consequence c ()\n",
        "consequence c (forall (x) (== x x))\n",
        "# comment\nconsequence c true\n",
        "symbol f 1\naxiom a1 (forall (x) (= (f x) x))\naxiom a2 (= x_ x_)\nconsequence c true\n",
    };
    char err[1024], buf[4096];
    size_t i;
    int d;
    printf("  %zu inputs that must parse, %zu that must be refused (plus NUL, depth and name-length cases)\n",
           sizeof valid / sizeof valid[0], sizeof invalid / sizeof invalid[0]);
    for (i = 0; i < sizeof valid / sizeof valid[0]; ++i)
        CHECK(parse_ok(valid[i], err, sizeof err), "valid input %zu refused: %s", i, err);
    for (i = 0; i < sizeof invalid / sizeof invalid[0]; ++i) {
        int ok = parse_ok(invalid[i], err, sizeof err);
        CHECK(!ok, "invalid input %zu accepted", i);
    }
    {   /* NUL byte inside the input */
        AgProblem P;
        static const char nul[] = "consequence c true\n\0\n";
        CHECK(ag_parse_problem(nul, sizeof nul - 1, &P, err, sizeof err) != 0, "NUL byte accepted");
        ag_free_problem(&P);
    }
    /* nesting depth: 64 open parentheses accepted, 65 refused */
    for (d = 64; d <= 65; ++d) {
        int k, len = 0;
        len += sprintf(buf + len, "consequence c ");
        for (k = 0; k < d; ++k)
            len += sprintf(buf + len, "(not ");
        len += sprintf(buf + len, "true");
        for (k = 0; k < d; ++k)
            len += sprintf(buf + len, ")");
        sprintf(buf + len, "\n");
        CHECK(parse_ok(buf, err, sizeof err) == (d == 64), "depth %d", d);
    }
    /* a 64-character name is accepted */
    CHECK(parse_ok("symbol a234567890123456789012345678901234567890123456789012345678901234 0\nconsequence "
                   "a23456789012345678901234567890123456789012345678901234567890123- true\n",
                   err, sizeof err),
          "64-character names refused: %s", err);
    /* structure of a parsed problem */
    {
        AgProblem P;
        const char *t = "symbol mul 2\nsymbol e 0\naxiom assoc (forall (x y z) (= (mul (mul x y) z) (mul x (mul y z))))\n"
                        "consequence c (forall (y x) (forall (z) (= (mul x e) y)))\n";
        int r = ag_parse_problem(t, strlen(t), &P, err, sizeof err);
        CHECK(r == 0, "parse: %s", err);
        if (r == 0) {
            CHECK(P.nsyms == 2 && P.arity[0] == 2 && P.arity[1] == 0, "symbols");
            CHECK(P.naxioms == 1 && P.axioms[0].outer_nvars == 3, "outer forall of the axiom");
            CHECK(P.conseq.outer_nvars == 2 && strcmp(P.conseq.varname[P.conseq.outer_vars[0]], "y") == 0 &&
                      strcmp(P.conseq.varname[P.conseq.outer_vars[1]], "x") == 0,
                  "outer forall variables in written order");
            CHECK(P.conseq.nodes[P.conseq.rest].kind == F_FORALL, "nested forall is part of the rest");
            CHECK(strcmp(P.axioms[0].id, "assoc") == 0 && strcmp(P.conseq.id, "c") == 0, "ids");
        }
        ag_free_problem(&P);
    }
}

/* ---- evaluator ---- */

static int eval_text(const char *text, int n, const uint8_t *tab, int which /* -1 conseq */)
{
    AgProblem P;
    AgEval ev;
    char err[512];
    int reg[64], r;
    if (ag_parse_problem(text, strlen(text), &P, err, sizeof err) != 0) {
        printf("  parse error in test: %s\n", err);
        return -1;
    }
    memset(&ev, 0, sizeof ev);
    ev.n = n;
    ag_layout(&P, n, ev.symoff);
    ev.tab = tab;
    if (which < 0)
        r = ag_eval(&ev, &P.conseq, P.conseq.root, reg);
    else
        r = ag_eval(&ev, &P.axioms[which], P.axioms[which].root, reg);
    ag_free_problem(&P);
    return r;
}

static void test_eval(void)
{
    /* left-zero semigroup on {0,1}: x*y = x */
    static const uint8_t lz[4] = {0, 0, 1, 1};
    /* Z3 addition with constant 0 and negation: tables mul(9), e(1), inv(3) */
    static const uint8_t z3[13] = {0, 1, 2, 1, 2, 0, 2, 0, 1, 0, 0, 2, 1};
    const char *sig2 = "symbol mul 2\n";
    char t[600];
#define F2(f) (snprintf(t, sizeof t, "%sconsequence c %s\n", sig2, f), t)
    CHECK(eval_text(F2("(forall (x y z) (= (mul (mul x y) z) (mul x (mul y z))))"), 2, lz, -1) == 1, "LZ associative");
    CHECK(eval_text(F2("(forall (x y) (= (mul x y) (mul y x)))"), 2, lz, -1) == 0, "LZ not commutative");
    CHECK(eval_text(F2("(forall (x) (exists (y) (= (mul y x) x)))"), 2, lz, -1) == 1, "LZ: y = x works");
    CHECK(eval_text(F2("(exists (x) (forall (y) (= (mul y x) y)))"), 2, lz, -1) == 1, "LZ: every x is a right identity");
    CHECK(eval_text(F2("(exists (x) (forall (y) (= (mul x y) y)))"), 2, lz, -1) == 0, "LZ: no left identity");
    CHECK(eval_text(F2("(forall (x y) (implies (= (mul x y) (mul y x)) (= x y)))"), 2, lz, -1) == 1, "implies");
    CHECK(eval_text(F2("(forall (x y) (or (= x y) (not (= (mul x y) (mul y x)))))"), 2, lz, -1) == 1, "or/not");
    CHECK(eval_text(F2("(and (forall (x) (= (mul x x) x)) (exists (x y) (not (= x y))))"), 2, lz, -1) == 1, "and");
    CHECK(eval_text(F2("(forall (x y) (= (mul (mul x x) (mul y y)) (mul (mul y y) (mul x x))))"), 2, lz, -1) == 0,
          "squares do not commute in LZ");
    {
        const char *g = "symbol mul 2\nsymbol e 0\nsymbol inv 1\n"
                        "axiom assoc (forall (x y z) (= (mul (mul x y) z) (mul x (mul y z))))\n"
                        "axiom lid (forall (x) (= (mul e x) x))\n"
                        "axiom linv (forall (x) (= (mul (inv x) x) e))\n"
                        "consequence comm (forall (x y) (= (mul x y) (mul y x)))\n";
        CHECK(eval_text(g, 3, z3, 0) == 1 && eval_text(g, 3, z3, 1) == 1 && eval_text(g, 3, z3, 2) == 1,
              "Z3 is a group");
        CHECK(eval_text(g, 3, z3, -1) == 1, "Z3 is commutative");
    }
    {   /* ternary majority on {0,1}: m(x,y,z) = majority */
        uint8_t maj[8];
        int a, b, c;
        for (a = 0; a < 2; ++a)
            for (b = 0; b < 2; ++b)
                for (c = 0; c < 2; ++c)
                    maj[a * 4 + b * 2 + c] = (uint8_t)(a + b + c >= 2);
        CHECK(eval_text("symbol m 3\nconsequence c (forall (x y) (= (m x x y) x))\n", 2, maj, -1) == 1, "majority");
        CHECK(eval_text("symbol m 3\nconsequence c (forall (x y z) (= (m x y z) x))\n", 2, maj, -1) == 0,
              "majority is not a projection");
    }
    /* find_falsifying returns the first tuple in row-major order */
    {
        AgProblem P;
        AgEval ev;
        char err[256];
        int reg[64], vals[8] = {9, 9, 9, 9, 9, 9, 9, 9}, r;
        const char *txt = "symbol mul 2\nconsequence c (forall (y x) (= (mul x y) x))\n";
        static const uint8_t tab[9] = {0, 0, 0, 1, 1, 1, 2, 2, 1}; /* x*y = x except 2*2 = 1 */
        ag_parse_problem(txt, strlen(txt), &P, err, sizeof err);
        memset(&ev, 0, sizeof ev);
        ev.n = 3;
        ag_layout(&P, 3, ev.symoff);
        ev.tab = tab;
        r = ag_find_falsifying(&ev, &P.conseq, reg, vals);
        CHECK(r == 1 && vals[0] == 2 && vals[1] == 2, "falsifying tuple (y=2, x=2), got %d %d %d", r, vals[0], vals[1]);
        ag_free_problem(&P);
    }
    /* recorded reads: distinct entries in first-read order */
    {
        AgProblem P;
        AgEval ev;
        char err[256];
        int reg[64], r;
        uint32_t rec[16], stamp[16];
        const char *txt = "symbol mul 2\nconsequence c (forall (x y) (= (mul (mul x x) (mul y y)) (mul (mul y y) (mul x x))))\n";
        ag_parse_problem(txt, strlen(txt), &P, err, sizeof err);
        memset(&ev, 0, sizeof ev);
        memset(stamp, 0, sizeof stamp);
        ev.n = 2;
        ag_layout(&P, 2, ev.symoff);
        ev.tab = lz;
        ev.rec = rec;
        ev.stamp = stamp;
        ev.cur = 1;
        reg[P.conseq.outer_vars[0]] = 0; /* x */
        reg[P.conseq.outer_vars[1]] = 1; /* y */
        r = ag_eval_rec(&ev, &P.conseq, P.conseq.rest, reg);
        /* x*x = (0,0) -> 0, y*y = (1,1) -> 1, (0)*(1) = (0,1); then y*y, x*x again, (1)*(0) = (1,0) */
        CHECK(r == 0 && ev.rec_len == 4 && rec[0] == 0 && rec[1] == 3 && rec[2] == 1 && rec[3] == 2,
              "read set: r=%d len=%d", r, ev.rec_len);
        ag_free_problem(&P);
    }
#undef F2
}

int main(void)
{
    printf("unit: PRNG\n");
    test_rng();
    printf("unit: Burnside counts\n");
    test_burnside_known();
    printf("unit: enumerator against brute force\n");
    test_enumerator_vs_brute();
    printf("unit: parser\n");
    test_parser();
    printf("unit: evaluator\n");
    test_eval();
    printf("unit: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail ? 1 : 0;
}
