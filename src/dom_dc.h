/* dom_dc.h - the DeepCoder-style language of studies 11-27 as a vocabulary of xe.c (study 28), only to check that
 * xe.c reproduces oeg.c. The interpreter is oe.c's, unchanged. */
#if DOM_PART == 1
#define ELEM int8_t
#define MAXLEN 10
#define NFUN 38
#else
static int CAPV = 50, NEGSLICE = 1;
static const int8_t RT[NFUN] = {1, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static const int8_t T0[NFUN] = {0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static const int8_t T1[NFUN] = {-1, -1, 0, 0, 0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
                                0, 0, 0, 0, 0, -1, -1, -1, -1, -1};
static const int8_t COMM[NFUN] = {[28] = 1, [30] = 1, [31] = 1, [32] = 1};
static inline int inb(long x) { return x >= -CAPV && x <= CAPV; }
static inline long fdiv(long a, long b) { long q = a / b; if ((a % b) != 0 && ((a < 0) != (b < 0))) q--; return q; }
static inline long lam(int j, long x) {
    switch (j) {
    case 0: return x + 1;
    case 1: return x - 1;
    case 2: return x * 2;
    case 3: return fdiv(x, 2);
    case 4: return -x;
    case 5: return x * x;
    case 6: return x * 3;
    case 7: return fdiv(x, 3);
    case 8: return x * 4;
    default: return fdiv(x, 4);
    }
}
static inline int pred(int j, long x) {
    switch (j) {
    case 0: return x > 0;
    case 1: return x < 0;
    case 2: return (x & 1) == 0;
    default: return (x & 1) == 1;
    }
}
static inline long bop(int j, long a, long b) {
    switch (j) {
    case 0: return a + b;
    case 1: return a - b;
    case 2: return a * b;
    case 3: return a < b ? a : b;
    default: return a > b ? a : b;
    }
}
static int ap(int f, const cell *a, const cell *b, cell *o) {
    int n = a->len, i, k;
    long acc;
    memset(o, 0, sizeof(cell));
    if (n == CRASH || (b && b->len == CRASH)) return 0;
    switch (f) {
    case 0: if (!n) return 0; o->len = 1; o->v[0] = a->v[0]; return 1;
    case 1: if (!n) return 0; o->len = 1; o->v[0] = a->v[n - 1]; return 1;
    case 2: case 3: {
        int t = a->v[0], m = b->len, s;
        if (t >= 0) s = t < m ? t : m;
        else { if (!NEGSLICE) return 0; s = m + t; if (s < 0) s = 0; }
        if (f == 2) { o->len = s; memcpy(o->v, b->v, s); }
        else { o->len = m - s; memcpy(o->v, b->v + s, m - s); }
        return 1;
    }
    case 4: { int t = a->v[0]; if (t < 0 || t >= b->len) return 0; o->len = 1; o->v[0] = b->v[t]; return 1; }
    case 5: case 6: {
        if (!n) return 0;
        int m = a->v[0];
        for (i = 1; i < n; i++) m = (f == 5) ? (a->v[i] < m ? a->v[i] : m) : (a->v[i] > m ? a->v[i] : m);
        o->len = 1; o->v[0] = m; return 1;
    }
    case 7: o->len = n; for (i = 0; i < n; i++) o->v[i] = a->v[n - 1 - i]; return 1;
    case 8:
        o->len = n; memcpy(o->v, a->v, n);
        for (i = 1; i < n; i++) { int8_t x = o->v[i]; k = i - 1; while (k >= 0 && o->v[k] > x) { o->v[k + 1] = o->v[k]; k--; } o->v[k + 1] = x; }
        return 1;
    case 9: acc = 0; for (i = 0; i < n; i++) acc += a->v[i]; if (!inb(acc)) return 0; o->len = 1; o->v[0] = (int8_t)acc; return 1;
    default: break;
    }
    if (f < 20) {
        o->len = n;
        for (i = 0; i < n; i++) { acc = lam(f - 10, a->v[i]); if (!inb(acc)) return 0; o->v[i] = (int8_t)acc; }
        return 1;
    }
    if (f < 24) {
        k = 0;
        for (i = 0; i < n; i++) if (pred(f - 20, a->v[i])) o->v[k++] = a->v[i];
        o->len = k; return 1;
    }
    if (f < 28) {
        k = 0;
        for (i = 0; i < n; i++) k += pred(f - 24, a->v[i]);
        if (!inb(k)) return 0;
        o->len = 1; o->v[0] = k; return 1;
    }
    if (f < 33) {
        int m = n < b->len ? n : b->len;
        o->len = m;
        for (i = 0; i < m; i++) { acc = bop(f - 28, a->v[i], b->v[i]); if (!inb(acc)) return 0; o->v[i] = (int8_t)acc; }
        return 1;
    }
    o->len = n;
    for (i = 0; i < n; i++) {
        acc = i == 0 ? a->v[0] : bop(f - 33, o->v[i - 1], a->v[i]);
        if (!inb(acc)) return 0;
        o->v[i] = (int8_t)acc;
    }
    return 1;
}
void xe_dom_setup(long p0, long p1) { CAPV = (int)p0; NEGSLICE = (int)p1; }
#endif
