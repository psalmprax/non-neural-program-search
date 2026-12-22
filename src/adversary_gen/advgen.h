/* advgen: levels L1 and L3 of the UMSD adversary generator (interface v1). */
#ifndef ADVGEN_H
#define ADVGEN_H

#include <setjmp.h>
#include <stddef.h>
#include <stdint.h>

#define AG_MAX_SYMS      8
#define AG_MAX_ARITY     3
#define AG_MAX_VARS      8
#define AG_MAX_NAME      64
#define AG_MAX_DEPTH     64
#define AG_MAX_INPUT     (16L * 1024L * 1024L)   /* bytes of standard input accepted */

#define AG_L1_MAX_SIZE   8          /* largest --max-size accepted */
#define AG_BURNSIDE_MAX_N 20        /* largest n the Burnside routine supports */
#define AG_ENUM_MAX_N    10         /* largest n the orderly enumerator supports */

#define AG_L3_MAX_N        255      /* table values are stored in bytes */
#define AG_L3_MAX_SIZES    64       /* entries in --sizes */
#define AG_L3_MAX_COUNT    4294967295ULL  /* largest --restarts / --steps */
#define AG_L3_NOISE_PERCENT 10      /* share of random moves, in percent */
#define AG_L3_TABU_TENURE   10      /* a reverted value stays tabu for TENURE + */
#define AG_L3_TABU_RAND     5       /*   uniform{0..RAND} steps */
#define AG_L3_MAX_ENTRIES   (1L << 22)   /* table entries per structure */
#define AG_L3_MAX_INSTANCES (1L << 22)   /* axiom instances per structure */
#define AG_L3_MAX_READS     (1L << 23)   /* stored read slots per structure */

/* ---- compiled formulas ---------------------------------------------------- */

enum { F_TRUE, F_FALSE, F_EQ, F_NOT, F_AND, F_OR, F_IMPLIES, F_FORALL, F_EXISTS };
enum { OP_CONST, OP_APP1, OP_APP2, OP_APP3 };

/* One table lookup: reg[dst] = table_sym[reg[a], reg[b], reg[c]] (as many
   arguments as the arity).  Registers 0..AG_MAX_VARS-1 hold the variables. */
typedef struct {
    int kind;
    int sym;
    int a, b, c;
    int dst;
} AgOp;

typedef struct {
    int kind;
    int nvars;                  /* quantifiers: number of bound variables */
    int vars[AG_MAX_VARS];      /* quantifiers: their registers, as written */
    int first, count;           /* children, as indices into kids[] */
    int op_first, op_count;     /* F_EQ: the lookups computing both sides */
    int lhs, rhs;               /* F_EQ: the two registers compared */
} AgNode;

typedef struct {
    char id[AG_MAX_NAME + 1];
    AgNode *nodes;
    int nnodes, cap_nodes;
    int *kids;
    int nkids, cap_kids;
    AgOp *ops;
    int nops, cap_ops;
    int root;
    int nvars;                                  /* distinct variable names */
    char varname[AG_MAX_VARS][AG_MAX_NAME + 1]; /* indexed by register */
    int nregs;                                  /* registers needed */
    int outer_nvars;                 /* variables of the outermost forall, 0 if none */
    int outer_vars[AG_MAX_VARS];     /* their registers, as written */
    int rest;                        /* body of the outermost forall, else root */
} AgFormula;

typedef struct {
    int nsyms;
    char symname[AG_MAX_SYMS][AG_MAX_NAME + 1];
    int arity[AG_MAX_SYMS];
    int naxioms, cap_axioms;
    AgFormula *axioms;
    AgFormula conseq;
    int max_regs;
} AgProblem;

/* ---- util.c --------------------------------------------------------------- */

extern jmp_buf ag_oom_jmp;
extern int ag_oom_armed;
void *ag_malloc(size_t n);
void *ag_calloc(size_t n, size_t size);
void *ag_realloc(void *p, size_t n);

typedef struct {
    char *s;
    size_t len, cap;
} AgBuf;
void ag_buf_putn(AgBuf *b, const char *s, size_t n);
void ag_buf_puts(AgBuf *b, const char *s);
void ag_buf_putc(AgBuf *b, char c);
void ag_buf_u64(AgBuf *b, uint64_t v);
void ag_buf_json_string(AgBuf *b, const char *s);
void ag_buf_free(AgBuf *b);

typedef struct {
    uint64_t state;
} AgRng;
uint64_t ag_rng_next(AgRng *r);                 /* splitmix64 */
uint64_t ag_rng_below(AgRng *r, uint64_t m);    /* uniform in [0, m), m >= 1 */

int ag_parse_u64(const char *s, uint64_t *out); /* decimal digits only */

/* ---- parse.c -------------------------------------------------------------- */

int ag_parse_problem(const char *text, size_t len, AgProblem *P, char *err, size_t errsz);
void ag_free_problem(AgProblem *P);

/* ---- eval.c --------------------------------------------------------------- */

typedef struct {
    int n;
    int symoff[AG_MAX_SYMS];
    const uint8_t *tab;     /* all tables concatenated (the encoding) */
    uint32_t *rec;          /* ag_eval_rec: distinct entries read, in first-read order */
    int rec_len;
    uint32_t *stamp;        /* ag_eval_rec: per entry, last evaluation that read it */
    uint32_t cur;
} AgEval;

int64_t ag_layout(const AgProblem *P, int n, int *symoff);
int ag_eval(const AgEval *ev, const AgFormula *f, int node, int *reg);
int ag_eval_rec(AgEval *ev, const AgFormula *f, int node, int *reg);
int ag_find_falsifying(const AgEval *ev, const AgFormula *f, int *reg, int *vals);

/* ---- bigint.c ------------------------------------------------------------- */

typedef struct {
    uint32_t *d;    /* little-endian limbs, no leading zero limbs */
    int len, cap;
} AgBig;
void ag_big_init(AgBig *b);
void ag_big_free(AgBig *b);
void ag_big_set_u64(AgBig *b, uint64_t v);
void ag_big_copy(AgBig *dst, const AgBig *src);
void ag_big_mul_u32(AgBig *b, uint32_t m);
void ag_big_add(AgBig *a, const AgBig *b);
uint32_t ag_big_divmod_u32(AgBig *b, uint32_t m);
int ag_big_cmp_u64(const AgBig *b, uint64_t v);
void ag_big_to_buf(const AgBig *b, AgBuf *out);

/* ---- burnside.c ----------------------------------------------------------- */

int ag_burnside(int nsyms, const int *arity, int n, AgBig *out);

/* ---- enumerate.c ---------------------------------------------------------- */

/* Called for each canonical structure in increasing order of encoding; a
   nonzero return stops the enumeration. */
typedef int (*AgEnumCb)(const uint8_t *enc, void *ud);
typedef struct {
    uint64_t canonical;     /* representatives passed to the callback */
    uint64_t *generated;    /* incremented for every complete structure reached */
    int stopped;
} AgEnumStats;
int ag_enumerate(int nsyms, const int *arity, int n, AgEnumCb cb, void *ud,
                 AgEnumStats *st, char *err, size_t errsz);

/* ---- l1.c / l3.c / output ------------------------------------------------- */

typedef struct {
    uint64_t classes, structures;
    uint64_t per_size[AG_L1_MAX_SIZE + 1];
    int sizes_started;
} AgL1Consumed;

typedef struct {
    uint64_t seed, restarts, steps, models;
} AgL3Consumed;

typedef struct {
    uint64_t seed, restarts, steps;
    int nsizes;
    uint64_t sizes[AG_L3_MAX_SIZES];
} AgL3Args;

extern AgL1Consumed ag_l1c;
extern AgL3Consumed ag_l3c;

void ag_out_consumed_l1(AgBuf *b);
void ag_out_consumed_l3(AgBuf *b);
void ag_out_witness(AgBuf *b, const AgProblem *P, int n, const uint8_t *tab,
                    const int *symoff, const int *vals);
void ag_run_l1(const AgProblem *P, uint64_t cap, int max_size, AgBuf *out);
void ag_run_l3(const AgProblem *P, const AgL3Args *a, AgBuf *out);

#endif
