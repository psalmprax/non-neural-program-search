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
static inline uint64_t partner_word(int k, uint64_t y, uint64_t a) {
    switch (k) {
    case 0: return y ^ a;
    case 1: return y - a;
    case 2: return a - y;                                          /* a - b = y */
    default: return y + a;                                         /* b - a = y */
    }
}
static int dom_partner(int k, const cell *y, const cell *a, cell *b) {
    memset(b, 0, sizeof(cell));
    b->len = 1;
    b->v[0] = (int64_t)partner_word(k, (uint64_t)y->v[0], (uint64_t)a->v[0]);
    return 1;
}

/* A column's weighted sum respects addition and subtraction modulo 2^64.
 * The XOR of rotated words respects XOR. Each inverse needs only one of
 * these projections. A bit hit always goes through the full exact lookup. */
#define DOM_PARTNER_PROJECTION 1
enum { PROJECTION_BITS = 1u << 19 };
typedef struct { uint64_t sum, parity; } dom_signature;
typedef struct {
    uint64_t bits[2][PROJECTION_BITS / 64];
    dom_signature target;
    long long checks, rejections;
} dom_projection;

static inline dom_signature dom_project(const cell *column, int n) {
    dom_signature s = {0, 0};
    uint64_t weight = UINT64_C(0xe7037ed1a0b428db);
    for (int i = 0; i < n; i++) {
        uint64_t v = (uint64_t)column[i].v[0];
        unsigned r = (13u * (unsigned)i + 7u) & 63u;
        s.sum += weight * v;
        s.parity ^= (v << r) | (v >> ((64u - r) & 63u));
        weight = UINT64_C(6364136223846793005) * weight + UINT64_C(1442695040888963407);
    }
    return s;
}
static inline unsigned projection_bucket(uint64_t x) {
    x ^= x >> 32;
    x *= UINT64_C(0xd6e8feb86659fd93);
    x ^= x >> 32;
    return (unsigned)x & (PROJECTION_BITS - 1);
}
static inline dom_signature dom_project_insert(dom_projection *p, const cell *column, int n) {
    dom_signature s = dom_project(column, n);
    unsigned i = projection_bucket(s.sum), j = projection_bucket(s.parity);
    p->bits[0][i >> 6] |= UINT64_C(1) << (i & 63);
    p->bits[1][j >> 6] |= UINT64_C(1) << (j & 63);
    return s;
}
static inline int dom_partner_possible(dom_projection *p, int k, dom_signature s) {
    int parity = k == 0;
    uint64_t required = parity ? partner_word(k, p->target.parity, s.parity)
                               : partner_word(k, p->target.sum, s.sum);
    unsigned i = projection_bucket(required);
    p->checks++;
    if (p->bits[parity][i >> 6] & (UINT64_C(1) << (i & 63))) return 1;
    p->rejections++;
    return 0;
}
#endif
