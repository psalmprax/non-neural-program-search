/* dom_bv.h - study 28, vocabulary BV: 32-bit bit-vectors (two's complement, arithmetic wraps around), 30 functions:
 * bitwise operations, shifts, the lowest-bit tricks of Hacker's Delight, add, subtract, multiply, unsigned
 * comparisons. There is no sequence type and no crash. Python reference: voc_bv.py (same order). */
#if DOM_PART == 1
#define ELEM int32_t
#define MAXLEN 1
#define NFUN 30
#else
static const int8_t RT[NFUN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t T0[NFUN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t T1[NFUN] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t COMM[NFUN] = {[18] = 1, [19] = 1, [20] = 1, [21] = 1, [23] = 1, [27] = 1, [28] = 1};
static int ap(int f, const cell *a, const cell *b, cell *o) {
    memset(o, 0, sizeof(cell));
    if (a->len == CRASH || (b && b->len == CRASH)) return 0;
    uint32_t x = (uint32_t)a->v[0], y = b ? (uint32_t)b->v[0] : 0, r;
    switch (f) {
    case 0: r = ~x; break;                                   /* NOT */
    case 1: r = 0u - x; break;                               /* NEG */
    case 2: r = x + 1u; break;                               /* INC */
    case 3: r = x - 1u; break;                               /* DEC */
    case 4: r = x << 1; break;                               /* SHL1 */
    case 5: r = x >> 1; break;                               /* SHR1 (logical) */
    case 6: r = (uint32_t)((int32_t)x >> 1); break;          /* SAR1 (arithmetic) */
    case 7: r = x << 8; break;                               /* SHL8 */
    case 8: r = x >> 8; break;                               /* SHR8 */
    case 9: r = x >> 16; break;                              /* SHR16 */
    case 10: r = x & (0u - x); break;                        /* LOWBIT */
    case 11: r = x & (x - 1u); break;                        /* CLEAR_LOWBIT */
    case 12: r = x | (x + 1u); break;                        /* SET_LOWZERO */
    case 13: r = x ^ (x - 1u); break;                        /* MASK_TO_LOWBIT */
    case 14: { int c = 0; uint32_t t = x; while (t) { t &= t - 1u; c++; } r = (uint32_t)c; break; }   /* POPCOUNT */
    case 15: r = x & 0xffu; break;                           /* BYTE0 */
    case 16: r = (uint32_t)((int32_t)x >> 31); break;        /* SIGNMASK */
    case 17: r = x == 0; break;                              /* ISZERO */
    case 18: r = x & y; break;                               /* AND */
    case 19: r = x | y; break;                               /* OR */
    case 20: r = x ^ y; break;                               /* XOR */
    case 21: r = x + y; break;                               /* ADD */
    case 22: r = x - y; break;                               /* SUB */
    case 23: r = x * y; break;                               /* MUL */
    case 24: r = x & ~y; break;                              /* ANDNOT */
    case 25: r = x << (y & 31u); break;                      /* SHL_BY */
    case 26: r = x >> (y & 31u); break;                      /* SHR_BY */
    case 27: r = x < y ? x : y; break;                       /* MIN_U */
    case 28: r = x > y ? x : y; break;                       /* MAX_U */
    default: r = x < y; break;                               /* LT_U */
    }
    o->len = 1; o->v[0] = (int32_t)r;
    return 1;
}
void xe_dom_setup(long p0, long p1) { (void)p0; (void)p1; }
/* partners for the look-up of kill-test 2: the b with f(a, b) = y (role 0) or f(b, a) = y (role 1) is unique */
#define DOM_PARTNERS 1
#define NPARTNER 4
static const int PARTNER_F[NPARTNER] = {20, 21, 22, 22};          /* XOR, ADD, SUB (a first), SUB (a second) */
static const int PARTNER_ROLE[NPARTNER] = {0, 0, 0, 1};
static int dom_partner(int k, const cell *y, const cell *a, cell *b) {
    memset(b, 0, sizeof(cell));
    uint32_t Y = (uint32_t)y->v[0], A = (uint32_t)a->v[0], B;
    switch (k) {
    case 0: B = Y ^ A; break;
    case 1: B = Y - A; break;
    case 2: B = A - Y; break;                                /* a - b = y */
    default: B = Y + A; break;                               /* b - a = y */
    }
    b->len = 1; b->v[0] = (int32_t)B;
    return 1;
}
#endif
