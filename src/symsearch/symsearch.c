/* Exhaustive or randomized search for a finite magma with an assumed automorphism.

   symsearch n cycles checks seed latin_rows latin_cols conclusion|- premise...

   A magma is an n x n table. `cycles` (such as 1,16) fixes a permutation s of 0..n-1 with those cycle lengths, on consecutive
   elements; only tables with s(a*b) = s(a)*s(b) are looked for, so one choice fills a whole orbit of cells. `1,1,...,1` assumes
   nothing. A law is prefix text: x=*y*zx is x = y*(z*x). latin_rows (latin_cols) 1 adds that every row (column) is a permutation;
   the caller may only ask for it when the premises force it in every finite magma. seed 0 tries values in order; any other seed
   shuffles them. Depth-first over the orbit with the fewest values left, with forced cells followed. The budget is a number of
   checks (one law evaluated at one assignment), never time, so an answer does not depend on the machine.

   Prints FOUND and the table, EXHAUSTED (no such table with this automorphism), LIMIT, or TOO_LARGE (more than MAXASSIGN
   assignments to go through before the search), then the checks used. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXN 64
#define MAXLAWS 8
#define MAXVARS 6
#define MAXTERM 64
#define MAXASSIGN 3000000

typedef struct { int left, right, var; } Node;              /* var >= 0: a variable */
typedef struct { Node node[MAXTERM]; int count, lhs, rhs, vars; char name[MAXVARS]; } Law;
typedef struct { uint8_t val[MAXVARS]; uint8_t law; } Inst;
typedef struct { int inst, next; } Watch;

static int n, order_, sig[MAXN], T[MAXN * MAXN], orbit[MAXN * MAXN], orblen[MAXN * MAXN], reps[MAXN * MAXN], nreps;
static int (*powv)[MAXN];                                   /* powv[k][v] = s^k(v) */
static int latr, latc, nlaws, has_goal;
static uint64_t rowm[MAXN], colm[MAXN], okval[MAXN * MAXN]; /* okval[rep]: values whose period divides the orbit's length */
static Law laws[MAXLAWS + 1];
static Inst *inst; static long ninst;
static Watch *pool; static long npool, cpool; static int head[MAXN * MAXN], nwatch[MAXN * MAXN];
static int trail[MAXN * MAXN], ntrail, queue[MAXN * MAXN], qh, qt;
static int *wtrail;                    /* orbit of each pushed watch, same index as pool */
static uint64_t checks, budget, rng;

static void die(const char *m) { fprintf(stderr, "symsearch: %s\n", m); exit(2); }
static uint64_t rnd(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }

static int parse_term(Law *L, const char **p) {
    if (L->count >= MAXTERM) die("term too long");
    int k = L->count++;
    char c = *(*p)++;
    if (c == '*') { int a = parse_term(L, p), b = parse_term(L, p); L->node[k] = (Node){a, b, -1}; return k; }
    if (c < 'a' || c > 'z') die("bad term");
    for (int i = 0; i < L->vars; i++) if (L->name[i] == c) { L->node[k] = (Node){0, 0, i}; return k; }
    if (L->vars == MAXVARS) die("too many variables");
    L->name[L->vars] = c; L->node[k] = (Node){0, 0, L->vars++}; return k;
}
static void parse_law(Law *L, const char *s) {
    memset(L, 0, sizeof *L);
    L->lhs = parse_term(L, &s);
    if (*s++ != '=') die("bad law");
    L->rhs = parse_term(L, &s);
    if (*s) die("bad law");
}

static int blocked, top;                                    /* set by eval when it returns -1 */
static int eval(const Law *L, int k, const uint8_t *v, int root) {
    const Node *N = &L->node[k];
    if (N->var >= 0) return v[N->var];
    int a = eval(L, N->left, v, 0); if (a < 0) { top = 0; return -1; }
    int b = eval(L, N->right, v, 0); if (b < 0) { top = 0; return -1; }
    int r = T[a * n + b];
    if (r < 0) { blocked = a * n + b; top = root; }
    return r;
}

static void watch(int cell, int i) {
    int o = orbit[cell];
    if (npool == cpool) {
        cpool = cpool ? 2 * cpool : 1 << 16;
        pool = realloc(pool, cpool * sizeof *pool); wtrail = realloc(wtrail, cpool * sizeof *wtrail);
        if (!pool || !wtrail) die("out of memory");
    }
    pool[npool] = (Watch){i, head[o]}; wtrail[npool] = o; head[o] = (int)npool++; nwatch[o]++;
}

/* set cell (a,b) = v and its orbit; 0 on a clash */
static int assign(int cell, int v) {
    if (T[cell] >= 0) return T[cell] == v;
    int a = cell / n, b = cell % n, L = orblen[orbit[cell]];
    if (powv[L % order_][v] != v) return 0;
    for (int k = 0; k < L; k++) {
        int x = powv[k][a], y = powv[k][b], z = powv[k][v];
        if ((latr && (rowm[x] >> z & 1)) || (latc && (colm[y] >> z & 1))) return 0;
        T[x * n + y] = z; rowm[x] |= 1ull << z; colm[y] |= 1ull << z; trail[ntrail++] = x * n + y;
    }
    queue[qt++] = orbit[cell];
    return 1;
}

static int visit(int i) {
    checks++;
    const Inst *I = &inst[i]; const Law *L = &laws[I->law];
    int l = eval(L, L->lhs, I->val, 1), lb = blocked, lt = top;
    int r = eval(L, L->rhs, I->val, 1), rb = blocked, rt = top;
    if (l >= 0 && r >= 0) return l == r;
    if (l >= 0 && rt) return assign(rb, l);
    if (r >= 0 && lt) return assign(lb, r);
    if (l < 0) watch(lb, i);
    if (r < 0 && !(l < 0 && orbit[lb] == orbit[rb])) watch(rb, i);
    return 1;
}

static int propagate(void) {
    while (qh < qt) {
        int o = queue[qh++];
        for (int w = head[o]; w >= 0; w = pool[w].next) if (!visit(pool[w].inst)) return 0;
    }
    return 1;
}

static void undo(int t, long p) {
    while (ntrail > t) {
        int c = trail[--ntrail], z = T[c];
        /* without latin constraints a value can stand twice in a row; the masks are then unused */
        rowm[c / n] &= ~(1ull << z); colm[c % n] &= ~(1ull << z); T[c] = -1;
    }
    while (npool > p) { npool--; head[wtrail[npool]] = pool[npool].next; nwatch[wtrail[npool]]--; }
}

static uint64_t domain(int o) {
    int c = reps[o]; uint64_t d = okval[o];
    if (latr) d &= ~rowm[c / n];
    if (latc) d &= ~colm[c % n];
    return d;
}

static int goal_broken(void) {
    if (!has_goal) return 1;
    const Law *L = &laws[nlaws]; uint8_t v[MAXVARS] = {0};
    for (;;) {
        if (eval(L, L->lhs, v, 1) != eval(L, L->rhs, v, 1)) return 1;
        int k = 0; while (k < L->vars && ++v[k] == n) v[k++] = 0;
        if (k == L->vars) return 0;
    }
}

/* 1 found, 0 none below here, -1 budget spent */
static int search(void) {
    int best = -1, bc = 1 << 30, bw = -1;
    for (int o = 0; o < nreps; o++) if (T[reps[o]] < 0) {
        int c = __builtin_popcountll(domain(o));
        if (c == 0) return 0;
        if (c < bc || (c == bc && nwatch[o] > bw)) { best = o; bc = c; bw = nwatch[o]; }
    }
    if (best < 0) return goal_broken();
    int vals[MAXN], m = 0;
    for (uint64_t d = domain(best); d; d &= d - 1) vals[m++] = __builtin_ctzll(d);
    if (rng) for (int i = m - 1; i > 0; i--) { int j = rnd() % (i + 1), t = vals[i]; vals[i] = vals[j]; vals[j] = t; }
    for (int i = 0; i < m; i++) {
        if (checks >= budget) return -1;
        checks++;
        int t = ntrail; long p = npool; qh = qt = 0;
        if (assign(reps[best], vals[i]) && propagate()) { int r = search(); if (r) return r; }
        undo(t, p);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 9) die("usage: n cycles checks seed latin_rows latin_cols conclusion|- premise...");
    n = atoi(argv[1]);
    if (n < 1 || n > MAXN) die("size out of range");
    int at = 0; order_ = 1;
    for (char *s = argv[2]; *s;) {
        int c = (int)strtol(s, &s, 10); if (c < 1 || at + c > n) die("bad cycles");
        for (int i = 0; i < c; i++) sig[at + i] = at + (i + 1) % c;
        at += c; int a = order_, b = c; while (b) { int t = a % b; a = b; b = t; } 
        if ((long)order_ / a * c > 100000) die("order too large");
        order_ = order_ / a * c;
        if (*s == ',') s++; else if (*s) die("bad cycles");
    }
    if (at != n) die("cycles do not add up");
    budget = strtoull(argv[3], 0, 10); rng = strtoull(argv[4], 0, 10);
    if (rng) { rng = rng * 0x9E3779B97F4A7C15ull; if (!rng) rng = 1; for (int i = 0; i < 8; i++) rnd(); }
    latr = atoi(argv[5]); latc = atoi(argv[6]);
    nlaws = argc - 8; if (nlaws > MAXLAWS) die("too many laws");
    for (int i = 0; i < nlaws; i++) parse_law(&laws[i], argv[8 + i]);
    has_goal = strcmp(argv[7], "-") != 0; if (has_goal) parse_law(&laws[nlaws], argv[7]);
    powv = malloc((size_t)order_ * sizeof *powv); if (!powv) die("out of memory");
    for (int v = 0; v < n; v++) { int x = v; for (int k = 0; k < order_; k++) { powv[k][v] = x; x = sig[x]; } }
    memset(T, -1, sizeof T); memset(orbit, -1, sizeof orbit); memset(head, -1, sizeof head);
    for (int c = 0; c < n * n; c++) if (orbit[c] < 0) {
        int x = c / n, y = c % n, L = 0;
        do { orbit[x * n + y] = nreps; x = sig[x]; y = sig[y]; L++; } while (x * n + y != c);
        reps[nreps] = c; orblen[nreps] = L;
        for (int v = 0; v < n; v++) if (powv[L % order_][v] == v) okval[nreps] |= 1ull << v;
        nreps++;
    }
    long cap = 0; double all = 0;
    for (int l = 0; l < nlaws; l++) { double a = 1; for (int i = 0; i < laws[l].vars; i++) a *= n; all += a; }
    if (all > MAXASSIGN) { puts("TOO_LARGE\n0"); return 0; }
    for (int l = 0; l < nlaws; l++) {                       /* one instance per orbit of assignments: the smallest one */
        uint8_t v[MAXVARS] = {0}; int m = laws[l].vars;
        for (;;) {
            int small = 1;
            for (int k = 1; k < order_ && small; k++) for (int i = 0; i < m; i++) {
                int d = powv[k][v[i]] - v[i]; if (d) { small = d > 0; break; }
            }
            if (small) {
                if (ninst == cap) { cap = cap ? 2 * cap : 4096; inst = realloc(inst, cap * sizeof *inst); if (!inst) die("out of memory"); }
                memset(&inst[ninst], 0, sizeof *inst); memcpy(inst[ninst].val, v, MAXVARS); inst[ninst++].law = (uint8_t)l;
            }
            int k = 0; while (k < m && ++v[k] == n) v[k++] = 0;
            if (k == m) break;
        }
    }
    int r = 1;
    for (long i = 0; i < ninst && r; i++) r = visit((int)i);
    if (r) r = propagate();
    if (r) r = search();
    puts(r > 0 ? "FOUND" : r < 0 ? "LIMIT" : "EXHAUSTED");
    printf("%llu\n", (unsigned long long)checks);
    if (r > 0) for (int c = 0; c < n * n; c++) printf("%d%c", T[c], c == n * n - 1 ? '\n' : ' ');
    return 0;
}
