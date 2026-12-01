/* dom_il.h - study 28, vocabulary IL: integer lists with values up to +-10,000 (16-bit cells), 38 functions, a new
 * function set (prefix sums, differences, digits, every other element, ...). A value outside +-10,000 or a list
 * longer than 12 is a crash. Python reference: voc_il.py (same order). */
#if DOM_PART == 1
#define ELEM int16_t
#define MAXLEN 12
#define NFUN 38
#else
static long CAPV = 10000;
/* 0 sequence, 1 number, -1 none */
static const int8_t RT[NFUN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1,  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,  0, 0, 0, 0, 0,  1, 1,  0, 0, 0, 0,  1, 1, 1};
static const int8_t T0[NFUN] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0,  0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,  1, 1, 1, 1, 1,  1, 1,  0, 0, 0, 0,  1, 1, 1};
static const int8_t T1[NFUN] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1,  -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
                                0, 0, 0, 0, 0,  0, 0,  0, 0, 0, 0,  1, 1, -1};
static const int8_t COMM[NFUN] = {[31] = 1, [33] = 1, [35] = 1};
static inline int inb(long x) { return x >= -CAPV && x <= CAPV; }
static inline long fdiv(long a, long b) { long q = a / b; if ((a % b) != 0 && ((a < 0) != (b < 0))) q--; return q; }
static inline long fmod_(long a, long b) { return a - b * fdiv(a, b); }
static int ap(int f, const cell *a, const cell *b, cell *o) {
    int n = a->len, i, k;
    long acc;
    memset(o, 0, sizeof(cell));
    if (n == CRASH || (b && b->len == CRASH)) return 0;
    switch (f) {
    case 0: acc = 0; for (i = 0; i < n; i++) acc += a->v[i]; if (!inb(acc)) return 0; o->len = 1; o->v[0] = (ELEM)acc; return 1;   /* SUM */
    case 1: o->len = 1; o->v[0] = (ELEM)n; return 1;                                                                            /* LEN */
    case 2: case 3: case 6: case 7: {                                                                                          /* MAX MIN ARGMAX ARGMIN */
        if (!n) return 0;
        int bi = 0;
        for (i = 1; i < n; i++) if ((f == 2 || f == 6) ? a->v[i] > a->v[bi] : a->v[i] < a->v[bi]) bi = i;
        o->len = 1; o->v[0] = (f == 2 || f == 3) ? a->v[bi] : (ELEM)bi; return 1;
    }
    case 4: if (!n) return 0; o->len = 1; o->v[0] = a->v[0]; return 1;                                                         /* HEAD */
    case 5: if (!n) return 0; o->len = 1; o->v[0] = a->v[n - 1]; return 1;                                                     /* LAST */
    case 8: k = 0; for (i = 0; i < n; i++) k += a->v[i] > 0; o->len = 1; o->v[0] = (ELEM)k; return 1;                           /* COUNT_POS */
    case 9: k = 0; for (i = 0; i < n; i++) k += (a->v[i] & 1) == 0; o->len = 1; o->v[0] = (ELEM)k; return 1;                    /* COUNT_EVEN */
    case 10: o->len = n; for (i = 0; i < n; i++) o->v[i] = a->v[n - 1 - i]; return 1;                                          /* REVERSE */
    case 11: case 12:                                                                                                          /* SORT, SORT_DESC */
        o->len = n; for (i = 0; i < n; i++) o->v[i] = a->v[i];
        for (i = 1; i < n; i++) { ELEM x = o->v[i]; k = i - 1; while (k >= 0 && (f == 11 ? o->v[k] > x : o->v[k] < x)) { o->v[k + 1] = o->v[k]; k--; } o->v[k + 1] = x; }
        return 1;
    case 13: acc = 0; o->len = n; for (i = 0; i < n; i++) { acc += a->v[i]; if (!inb(acc)) return 0; o->v[i] = (ELEM)acc; } return 1;   /* CUMSUM */
    case 14: if (n <= 1) { o->len = 0; return 1; }                                                                             /* DIFFS */
        o->len = n - 1; for (i = 0; i + 1 < n; i++) { acc = (long)a->v[i + 1] - a->v[i]; if (!inb(acc)) return 0; o->v[i] = (ELEM)acc; } return 1;
    case 15: case 16: case 17: case 18: case 19:                                                                               /* ABS NEG MOD10 DIV10 TIMES10 */
        o->len = n;
        for (i = 0; i < n; i++) {
            long x = a->v[i];
            acc = f == 15 ? (x < 0 ? -x : x) : f == 16 ? -x : f == 17 ? fmod_(x, 10) : f == 18 ? fdiv(x, 10) : x * 10;
            if (!inb(acc)) return 0;
            o->v[i] = (ELEM)acc;
        }
        return 1;
    case 20: k = 0; for (i = 0; i < n; i++) { int dup = 0; for (int j = 0; j < k; j++) dup |= o->v[j] == a->v[i]; if (!dup) o->v[k++] = a->v[i]; } o->len = k; return 1;   /* UNIQUE */
    case 21: k = 0; for (i = 0; i < n; i += 2) o->v[k++] = a->v[i]; o->len = k; return 1;                                       /* EVENIDX */
    case 22: if (n <= 1) { o->len = 0; return 1; } o->len = n - 1; for (i = 1; i < n; i++) o->v[i - 1] = a->v[i]; return 1;      /* TAIL */
    case 23: k = 0; for (i = 0; i < n; i++) if (a->v[i] > 0) o->v[k++] = a->v[i]; o->len = k; return 1;                          /* FILTER_POS */
    default: break;
    }
    if (f <= 30) {                                                                                                             /* (number, list) */
        long t = a->v[0];
        int m = b->len;
        switch (f) {
        case 24: if (t < 0) return 0; k = t < m ? (int)t : m; o->len = k; for (i = 0; i < k; i++) o->v[i] = b->v[i]; return 1;          /* TAKE */
        case 25: if (t < 0) return 0; k = t < m ? (int)t : m; o->len = m - k; for (i = k; i < m; i++) o->v[i - k] = b->v[i]; return 1;   /* DROP */
        case 26: case 27: o->len = m; for (i = 0; i < m; i++) { acc = f == 26 ? b->v[i] + t : b->v[i] * t; if (!inb(acc)) return 0; o->v[i] = (ELEM)acc; } return 1;   /* ADD_EACH MUL_EACH */
        case 28: k = 0; for (i = 0; i < m; i++) if (b->v[i] > t) o->v[k++] = b->v[i]; o->len = k; return 1;                             /* KEEP_GT */
        case 29: if (t < 0 || t >= m) return 0; o->len = 1; o->v[0] = b->v[t]; return 1;                                                 /* ACCESS */
        default: k = 0; for (i = 0; i < m; i++) k += b->v[i] > t; o->len = 1; o->v[0] = (ELEM)k; return 1;                               /* COUNT_GT */
        }
    }
    if (f <= 33) {                                                                                                             /* ZIP_ADD ZIP_SUB ZIP_MAX */
        int m = n < b->len ? n : b->len;
        o->len = m;
        for (i = 0; i < m; i++) {
            acc = f == 31 ? (long)a->v[i] + b->v[i] : f == 32 ? (long)a->v[i] - b->v[i] : (a->v[i] > b->v[i] ? a->v[i] : b->v[i]);
            if (!inb(acc)) return 0;
            o->v[i] = (ELEM)acc;
        }
        return 1;
    }
    if (f == 34) { if (n + b->len > MAXLEN) return 0; o->len = n + b->len; for (i = 0; i < n; i++) o->v[i] = a->v[i]; for (i = 0; i < b->len; i++) o->v[n + i] = b->v[i]; return 1; }   /* CONCAT */
    if (f == 35 || f == 36) { acc = f == 35 ? (long)a->v[0] + b->v[0] : (long)a->v[0] - b->v[0]; if (!inb(acc)) return 0; o->len = 1; o->v[0] = (ELEM)acc; return 1; }   /* ADD SUB */
    o->len = 1; o->v[0] = (ELEM)(-a->v[0]); return 1;                                                                          /* NEGN */
}
void xe_dom_setup(long p0, long p1) { CAPV = p0; (void)p1; }
#endif
