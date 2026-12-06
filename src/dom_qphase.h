/* dom_qphase.h - three-qubit CNOT-dihedral reversible state transformations.
 * Python and Z3 meanings are in voc_qphase.py, in the same function order.
 * Packed word: x in bits [0..2], phase exponent in bits [3..5], high bits pass through unchanged.
 */
#if DOM_PART == 1
#define ELEM int64_t
#define MAXLEN 1
#define NFUN 15
#else
static const int8_t RT[NFUN] = {
    1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1
};
static const int8_t T0[NFUN] = {
    1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1
};
static const int8_t T1[NFUN] = {
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1
};
static const int8_t COMM[NFUN] = {0};

static int ap(int f, const cell *a, const cell *b, cell *o) {
    (void)b;
    memset(o, 0, sizeof(cell));
    if (a->len == CRASH) return 0;

    uint64_t raw = (uint64_t)a->v[0];
    uint64_t basis = raw & 7u;
    uint64_t phase = (raw >> 3) & 7u;
    uint64_t high = raw & ~UINT64_C(63);

    switch (f) {
    case 0: basis ^= 1u; break;                         /* X0 */
    case 1: basis ^= 2u; break;                         /* X1 */
    case 2: basis ^= 4u; break;                         /* X2 */
    case 3: if (basis & 1u) basis ^= 2u; break;          /* CX(0,1) */
    case 4: if (basis & 1u) basis ^= 4u; break;          /* CX(0,2) */
    case 5: if (basis & 2u) basis ^= 1u; break;          /* CX(1,0) */
    case 6: if (basis & 2u) basis ^= 4u; break;          /* CX(1,2) */
    case 7: if (basis & 4u) basis ^= 1u; break;          /* CX(2,0) */
    case 8: if (basis & 4u) basis ^= 2u; break;          /* CX(2,1) */
    case 9: phase = (phase + (basis & 1u)) & 7u; break;  /* T0 */
    case 10: phase = (phase + ((basis >> 1) & 1u)) & 7u; break; /* T1 */
    case 11: phase = (phase + ((basis >> 2) & 1u)) & 7u; break; /* T2 */
    case 12: phase = (phase - (basis & 1u)) & 7u; break; /* TDG0 */
    case 13: phase = (phase - ((basis >> 1) & 1u)) & 7u; break; /* TDG1 */
    case 14: phase = (phase - ((basis >> 2) & 1u)) & 7u; break; /* TDG2 */
    default: return 0;
    }

    o->len = 1;
    o->v[0] = (int64_t)(high | (phase << 3) | basis);
    return 1;
}
void xe_dom_setup(long p0, long p1) { (void)p0; (void)p1; }
#endif
