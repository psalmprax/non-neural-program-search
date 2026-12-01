/* dom_st.h - study 28, vocabulary ST: strings (ASCII characters as 8-bit cells, at most 24) and small numbers
 * (positions and lengths, within +-64), 38 functions: case, words, text around a delimiter, left and right parts,
 * find, joins. Python reference: voc_st.py (same order). */
#if DOM_PART == 1
#define ELEM int8_t
#define MAXLEN 24
#define NFUN 38
#else
static long CAPN = 64;
static const int8_t RT[NFUN] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,  1, 1, 1,  0, 0, 0,  0, 0, 0, 0,  1,  1, 1,  1, 1};
static const int8_t T0[NFUN] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,  0, 0, 0,  1, 1, 1,  0, 0, 0, 0,  0,  1, 1,  1, 1};
static const int8_t T1[NFUN] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,  -1, -1, -1,
                                0, 0, 0,  0, 0, 0, 0,  0,  1, 1,  -1, -1};
static const int8_t COMM[NFUN] = {[34] = 1};
static inline int isup(int c) { return c >= 'A' && c <= 'Z'; }
static inline int islo(int c) { return c >= 'a' && c <= 'z'; }
static inline int toup(int c) { return islo(c) ? c - 32 : c; }
static inline int tolo(int c) { return isup(c) ? c + 32 : c; }
static int find_ch(const cell *a, int ch) { for (int i = 0; i < a->len; i++) if (a->v[i] == ch) return i; return -1; }
static int rfind_ch(const cell *a, int ch) { for (int i = a->len - 1; i >= 0; i--) if (a->v[i] == ch) return i; return -1; }
static void sub(const cell *a, int lo, int hi, cell *o) { if (lo < 0) lo = 0; if (hi > a->len) hi = a->len; o->len = hi > lo ? hi - lo : 0; for (int i = lo; i < hi; i++) o->v[i - lo] = a->v[i]; }
static int ap(int f, const cell *a, const cell *b, cell *o) {
    int n = a->len, i, k;
    memset(o, 0, sizeof(cell));
    if (n == CRASH || (b && b->len == CRASH)) return 0;
    switch (f) {
    case 0: o->len = n; for (i = 0; i < n; i++) o->v[i] = (ELEM)toup(a->v[i]); return 1;                       /* UPPER */
    case 1: o->len = n; for (i = 0; i < n; i++) o->v[i] = (ELEM)tolo(a->v[i]); return 1;                       /* LOWER */
    case 2: o->len = n; for (i = 0; i < n; i++) o->v[i] = (ELEM)(i == 0 ? toup(a->v[i]) : tolo(a->v[i])); return 1;   /* CAPITALIZE */
    case 3: o->len = n; for (i = 0; i < n; i++) o->v[i] = (ELEM)((i == 0 || a->v[i - 1] == ' ') ? toup(a->v[i]) : tolo(a->v[i])); return 1;   /* TITLE */
    case 4: { int lo = 0, hi = n; while (lo < hi && a->v[lo] == ' ') lo++; while (hi > lo && a->v[hi - 1] == ' ') hi--; sub(a, lo, hi, o); return 1; }   /* TRIM */
    case 5: o->len = n; for (i = 0; i < n; i++) o->v[i] = a->v[n - 1 - i]; return 1;                          /* REVERSE */
    case 6: { int p = find_ch(a, ' '); sub(a, 0, p < 0 ? n : p, o); return 1; }                                /* FIRST_WORD */
    case 7: { int p = rfind_ch(a, ' '); sub(a, p + 1, n, o); return 1; }                                       /* LAST_WORD */
    case 8: { int p = find_ch(a, ' '); if (p < 0) { o->len = 0; return 1; } sub(a, p + 1, n, o); return 1; }   /* DROP_FIRST_WORD */
    case 9: case 11: case 13: case 15: { int ch = f == 9 ? ',' : f == 11 ? '-' : f == 13 ? '@' : '.'; int p = find_ch(a, ch); sub(a, 0, p < 0 ? n : p, o); return 1; }   /* BEFORE_x */
    case 10: case 12: case 14: { int ch = f == 10 ? ',' : f == 12 ? '-' : '@'; int p = find_ch(a, ch); if (p < 0) { o->len = 0; return 1; } sub(a, p + 1, n, o); return 1; }   /* AFTER_x */
    case 16: { int p = rfind_ch(a, '.'); if (p < 0) { o->len = 0; return 1; } sub(a, p + 1, n, o); return 1; }   /* AFTER_DOT (the last) */
    case 17: case 18: case 19:                                                                                 /* NO_SPACES DIGITS LETTERS */
        k = 0;
        for (i = 0; i < n; i++) { int c = a->v[i]; int keep = f == 17 ? c != ' ' : f == 18 ? (c >= '0' && c <= '9') : (isup(c) || islo(c)); if (keep) o->v[k++] = (ELEM)c; }
        o->len = k; return 1;
    case 20: k = 0; for (i = 0; i < n; i++) if (a->v[i] != ' ' && (i == 0 || a->v[i - 1] == ' ')) o->v[k++] = a->v[i]; o->len = k; return 1;   /* INITIALS */
    case 21: if (!n) return 0; o->len = 1; o->v[0] = a->v[0]; return 1;                                       /* FIRST_CHAR */
    case 22: if (!n) return 0; o->len = 1; o->v[0] = a->v[n - 1]; return 1;                                   /* LAST_CHAR */
    case 23: o->len = 1; o->v[0] = (ELEM)n; return 1;                                                          /* LEN */
    case 24: k = 0; for (i = 0; i < n; i++) if (a->v[i] != ' ' && (i == 0 || a->v[i - 1] == ' ')) k++; o->len = 1; o->v[0] = (ELEM)k; return 1;   /* COUNT_WORDS */
    case 25: { int p = find_ch(a, ' '); if (p < 0) return 0; o->len = 1; o->v[0] = (ELEM)p; return 1; }        /* FIND_SPACE */
    case 26: case 27: case 28: {                                                                               /* LEFT RIGHT DROP_LEFT (number, string) */
        long t = a->v[0]; int m = b->len;
        if (t < 0) return 0;
        int c = t < m ? (int)t : m;
        if (f == 26) sub(b, 0, c, o); else if (f == 27) sub(b, m - c, m, o); else sub(b, c, m, o);
        return 1;
    }
    case 29: case 30: case 31: {                                                                               /* CONCAT JOIN_SPACE JOIN_DASH */
        int sep = f == 29 ? 0 : 1, len = n + sep + b->len;
        if (len > MAXLEN) return 0;
        for (i = 0; i < n; i++) o->v[i] = a->v[i];
        if (sep) o->v[n] = (ELEM)(f == 30 ? ' ' : '-');
        for (i = 0; i < b->len; i++) o->v[n + sep + i] = b->v[i];
        o->len = (ELEM)len; return 1;
    }
    case 32: {                                                                                                 /* REPLACE_SPACES */
        k = 0;
        for (i = 0; i < n; i++) {
            if (a->v[i] == ' ') { if (k + b->len > MAXLEN) return 0; for (int j = 0; j < b->len; j++) o->v[k++] = b->v[j]; }
            else { if (k + 1 > MAXLEN) return 0; o->v[k++] = a->v[i]; }
        }
        o->len = (ELEM)k; return 1;
    }
    case 33: {                                                                                                 /* FIND */
        int m = b->len;
        if (!m) return 0;
        for (i = 0; i + m <= n; i++) { int ok = 1; for (int j = 0; ok && j < m; j++) ok = a->v[i + j] == b->v[j]; if (ok) { o->len = 1; o->v[0] = (ELEM)i; return 1; } }
        return 0;
    }
    case 34: case 35: { long s = f == 34 ? (long)a->v[0] + b->v[0] : (long)a->v[0] - b->v[0]; if (s < -CAPN || s > CAPN) return 0; o->len = 1; o->v[0] = (ELEM)s; return 1; }   /* ADD SUB */
    default: { long s = a->v[0] + (f == 36 ? 1 : -1); if (s < -CAPN || s > CAPN) return 0; o->len = 1; o->v[0] = (ELEM)s; return 1; }   /* INC DEC */
    }
}
void xe_dom_setup(long p0, long p1) { CAPN = p0; (void)p1; }
#endif
