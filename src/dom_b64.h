/* dom_b64.h - the superoptimizer's vocabulary: 64-bit machine words (two's complement, arithmetic wraps around),
 * 34 operations of the kind an x86-64 or AArch64 core has: bitwise operations, add, subtract, multiply, shifts by a
 * constant and by a register (masked to 6 bits, as x86 does), comparisons that give 0 or 1, and four masks and a
 * multiplier of the population-count trick as constants built into operations. No population count, leading or
 * trailing zero count, division or high multiply: the tasks are the bit tricks that replace them. Nothing crashes.
 * Python reference and Z3 meaning: voc_b64.py (same order). */
#if DOM_PART == 1
#define ELEM int64_t
#define MAXLEN 1
#define NFUN 34
#else
static const int8_t RT[NFUN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t T0[NFUN] = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,  1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t T1[NFUN] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
                                1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1};
static const int8_t COMM[NFUN] = {[21] = 1, [22] = 1, [23] = 1, [25] = 1, [27] = 1, [33] = 1};
static int ap(int f, const cell *a, const cell *b, cell *o) {
    memset(o, 0, sizeof(cell));
    if (a->len == CRASH || (b && b->len == CRASH)) return 0;
    uint64_t x = (uint64_t)a->v[0], y = b ? (uint64_t)b->v[0] : 0, r;
    switch (f) {
    case 0: r = ~x; break;                                          /* NOT */
    case 1: r = 0u - x; break;                                      /* NEG */
    case 2: r = x + 1u; break;                                      /* INC */
    case 3: r = x - 1u; break;                                      /* DEC */
    case 4: r = x << 1; break;                                      /* SHL1 */
    case 5: r = x >> 1; break;                                      /* SHR1 (logical) */
    case 6: r = (uint64_t)((int64_t)x >> 1); break;                 /* SAR1 (arithmetic) */
    case 7: r = x >> 2; break;                                      /* SHR2 */
    case 8: r = x >> 4; break;                                      /* SHR4 */
    case 9: r = x >> 8; break;                                      /* SHR8 */
    case 10: r = x >> 16; break;                                    /* SHR16 */
    case 11: r = x >> 32; break;                                    /* SHR32 */
    case 12: r = x >> 56; break;                                    /* SHR56 */
    case 13: r = x >> 63; break;                                    /* SHR63: the sign bit as 0 or 1 */
    case 14: r = (uint64_t)((int64_t)x >> 63); break;               /* SAR63: the sign as a mask */
    case 15: r = x & 1u; break;                                     /* AND1 */
    case 16: r = x & 0x5555555555555555ull; break;                  /* AND55 */
    case 17: r = x & 0x3333333333333333ull; break;                  /* AND33 */
    case 18: r = x & 0x0F0F0F0F0F0F0F0Full; break;                  /* AND0F */
    case 19: r = x * 0x0101010101010101ull; break;                  /* MUL01: sums the bytes into the top byte */
    case 20: r = x == 0; break;                                     /* ISZERO */
    case 21: r = x & y; break;                                      /* AND */
    case 22: r = x | y; break;                                      /* OR */
    case 23: r = x ^ y; break;                                      /* XOR */
    case 24: r = x & ~y; break;                                     /* ANDN */
    case 25: r = x + y; break;                                      /* ADD */
    case 26: r = x - y; break;                                      /* SUB */
    case 27: r = x * y; break;                                      /* MUL (low 64 bits) */
    case 28: r = x << (y & 63u); break;                             /* SHL_BY */
    case 29: r = x >> (y & 63u); break;                             /* SHR_BY */
    case 30: r = (uint64_t)((int64_t)x >> (y & 63u)); break;        /* SAR_BY */
    case 31: r = x < y; break;                                      /* ULT */
    case 32: r = (int64_t)x < (int64_t)y; break;                    /* SLT */
    default: r = x == y; break;                                     /* EQ */
    }
    o->len = 1; o->v[0] = (int64_t)r;
    return 1;
}
void xe_dom_setup(long p0, long p1) { (void)p0; (void)p1; }
/* partners: the b with f(a, b) = y (role 0) or f(b, a) = y (role 1) is unique */
#define DOM_PARTNERS 1
#define NPARTNER 4
static const int PARTNER_F[NPARTNER] = {23, 25, 26, 26};            /* XOR, ADD, SUB (a first), SUB (a second) */
static const int PARTNER_ROLE[NPARTNER] = {0, 0, 0, 1};
static int dom_partner(int k, const cell *y, const cell *a, cell *b) {
    memset(b, 0, sizeof(cell));
    uint64_t Y = (uint64_t)y->v[0], A = (uint64_t)a->v[0], B;
    switch (k) {
    case 0: B = Y ^ A; break;
    case 1: B = Y - A; break;
    case 2: B = A - Y; break;                                       /* a - b = y */
    default: B = Y + A; break;                                      /* b - a = y */
    }
    b->len = 1; b->v[0] = (int64_t)B;
    return 1;
}
#endif
