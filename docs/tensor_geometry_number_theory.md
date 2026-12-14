# Tensor geometry: matrix multiplication, Schanuel and the Riemann hypothesis

**Research record, 14 December 2026.** Captures the discussion of the
relationship between tensor geometry, matrix multiplication, Schanuel's
conjecture and the Riemann hypothesis, extending the previously documented
[tensor geometry versus transformers](tensor_geometry_vs_transformers.md)
and [quantum-inspired TGSC](tgsc_quantum_inspired.md). This is an external
mathematical research review and proposed architecture, not a result
proved by NNPS, GICO-X or RME.

## 1. Common mathematical machinery

Tensor geometry studies the structure of multilinear maps and tensors,
their admissible transformations, invariants, and costs in specified
resource models. The common research strategy is to encode a problem
in a structured representation, find monotone quantities, derive
independently justified inequalities, and construct a proof or an
obstruction. This is a strategy, not a universal proof procedure.

OpenAI's release history explicitly describes the extension of Euclidean
tensor geometry (24 November) to arithmetic tensor geometry and applications
in transcendence and number theory (12 December; manuscripts dated
11 December). The two releases supply motivating examples of shared
mathematical machinery. They do not establish direct implications among
matrix multiplication, Schanuel's conjecture and RH. The full proofs
require substantial domain-specific mathematics.

## 2. Matrix multiplication and asymptotic tensor rank

For matrices A and B, C_ij = sum_k A_ik B_kj. Matrix multiplication can be
encoded as the order-three tensor

    M_n = sum_{i,j,k=1}^n e_ij ⊗ e_jk ⊗ e_ki

in the trace convention. A rank-one term represents a product of linear
forms in a bilinear algorithm. Over the declared coefficient field,
asymptotic rank of M_2 is related to the square matrix multiplication
exponent by R_tilde(M_2) = 2^omega. Ordinary flattening ranks give lower
bounds on tensor rank, but do not determine general tensor rank or
asymptotic rank.

Classical multiplication costs O(n^3) arithmetic operations; Strassen's
seven-product 2x2 algorithm gives an upper exponent log2(7), approximately
2.8074. The November 24 manuscript reports the exact exponent 9/4 over
every field (with an earlier October 2 upper-bound manuscript over C).
The exponent is an infimum: do not infer an exact O(n^(9/4)) algorithm
without checking the theorem's quantifiers. An asymptotic arithmetic
exponent also does not imply a measured practical speedup, memory bound,
numerical stability, or hardware advantage.

For our system, begin with exact finite matrix multiplication tensor
certificates, classical versus seven-product decompositions, and independently
checked bilinear identities. Separate rank bounds, constructive upper bounds,
asymptotic statements and measured execution costs. Never extrapolate a
finite rank check into a proof of omega = 9/4.

## 3. Euclidean to arithmetic tensor geometry

Euclidean geometry concerns information sharing among spatial sites.
Arithmetic tensor geometry introduces arithmetic constraints such as
valuations, height and comparison across different completions of a
number field. The arithmetic comparison machinery in the December release
is a research lead; existing GICO-X implements finite Euclidean prices,
integer-input rational local restrictions and fixed cut ranks, not the
general arithmetic comparison theorems.

A simple established example over Q is the product formula. For x = 12,

    |12|_infinity = 12
    |12|_2 = 1/4
    |12|_3 = 1/3

and the remaining prime absolute values are 1, so the product over
all places is 1. For arbitrary nonzero rational x this follows from prime
factorization of its numerator and denominator. For general number fields,
normalizations and local degrees matter; specify the convention explicitly.
Do not apply the formula to zero or to an arbitrary tensor norm without
a theorem connecting that norm to the relevant scalar or determinant.

This is a concrete starting point for verified local-to-global arithmetic
constraints. It is not in itself adelic tensor comparison or a height theorem.

## 4. Schanuel's conjecture and algebraic independence

The classical statement is: if z_1,...,z_n in C are linearly independent
over Q, then

    trdeg_Q Q(z_1,...,z_n, exp(z_1),...,exp(z_n)) >= n.

For z_1=1 and z_2=i*pi, this would imply algebraic independence of e and pi:
the exponentials are e and -1, and adjoining i is algebraic. Numerical
tests of polynomial relations cannot certify algebraic independence.

The December 11 Schanuel manuscript reports a proof in the broader
arithmetic-tensor/period-theory research program. The earlier discussion
highlighted differential-rank expressions such as

    w(z) = dz - d(exp(z))/exp(z).

These involve algebraic/Kahler differentials in a suitable field, not
ordinary differentiation of the exponential as a complex function.
The relevant field, base, hypotheses, differential constraints and
independence arguments must be read from the pinned proof before adopting
any lemma. Do not silently use the analytic chain rule to identify w with
zero. Period and monodromy arguments and arithmetic comparisons are not
implemented by finite GICO-X flattening rank.

A research prototype may check finite polynomial/linear differential
identities over explicitly declared finitely presented fields. Such checks
do not decide transcendence of arbitrary complex numbers.

## 5. Riemann hypothesis and arithmetic tensor geometry

For Re(s)>1 the Riemann zeta function is sum_{n>=1} n^(-s) and equals its
Euler product over primes. RH asserts that all nontrivial zeros of the
analytic continuation have real part 1/2. The extended RH for Dedekind zeta
functions asserts the corresponding statement for every number field;
the field Q recovers classical RH. The exact scope of other L-function
statements must be audited separately.

The December 11 ERH manuscript reports a proof using arithmetic tensor
geometry and analytic number theory. The high-level research idea discussed
was to turn a hypothetical off-line zero into incompatible inequalities
for arithmetic auxiliary constructions. This is not a reconstruction of
the proof; the precise steps, hypotheses, analytic estimates and tensor
comparison lemmas need a dependency audit.

Our repository must not claim RH or ERH verification from finite checks of
zeros, approximate numerics, cut ranks or an imported theorem name.
Bounded analytic experiments, interval certificates and formal implication
checks must be classified separately from universal proofs.

## 6. Evidence ledger for the external releases

The following sources were located again on 14 December 2026. The release
history identifies the December 12 publication date, distinct from the
December 11 manuscript edition dates.

- [OpenAI math release history](https://github.com/openai/math/blob/main/history.md):
  identifies family 379 (Euclidean geometry and complexity), family 382
  (transcendence), and family 384 (extended RH).
- [Euclidean geometry in the asymptotic spectrum of tensors](https://github.com/openai/math/tree/main/preprints/Euclidean-geometry-in-the-asymptotic-spectrum-of-tensors-November-24-2026).
- [The matrix multiplication exponent is nine fourths](https://github.com/openai/math/tree/main/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026);
  [formalization index, family 379](https://github.com/openai/math/blob/main/lean/docs/379.md).
- [Arithmetic tensor geometry](https://github.com/openai/math/tree/main/preprints/Arithmetic-tensor-geometry-December-11-2026).
- [Adelic comparison for tensors and Hodge filtrations](https://github.com/openai/math/tree/main/preprints/Adelic-comparison-for-tensors-and-Hodge-filtrations-December-11-2026).
- [Monodromy and algebraic relations among periods](https://github.com/openai/math/tree/main/preprints/Monodromy-and-algebraic-relations-among-periods-December-11-2026).
- [Schanuel's conjecture](https://github.com/openai/math/tree/main/preprints/Schanuels-conjecture-December-11-2026).
- [Extended RH for Dedekind zeta functions](https://github.com/openai/math/tree/main/preprints/The-extended-Riemann-hypothesis-for-Dedekind-zeta-functions-December-11-2026).
- External reports dated December 12: [Andrew Sutherland, Schanuel verification](https://math.mit.edu/~drew/schanuel/),
  [Andrew Sutherland, ERH verification](https://klein.mit.edu/~drew/erh/),
  [Michael Rubinstein, ERH verification](https://www.math.uwaterloo.ca/~mrubinst/openai_erh/).
  These report formal proof checking; statement adequacy, definitions,
  dependency assumptions and human mathematical review are distinct matters.

The repository history and public source listings were checked for this
documentation increment. We did not reproduce the external proof builds,
inspect every formal definition or verify every manuscript lemma. Links
to main are mutable: ATG-01 must pin exact external commits and proof
dependencies before using any new theorem as a trusted premise.
Do not infer independent verification of every new manuscript from a
successful check of selected formal statements. Record subsequent
corrections or withdrawals and invalidate dependent certificates as needed.

## 7. Implications for our architecture

The proposed representation engine may combine Euclidean and arithmetic
geometry, algebraic structures, quantum-inspired tensor networks,
differential algebra and spectral invariants under explicit typed
interfaces. GICO-X supplies the bounded tensor primitives, UMSD the
structure contracts, RDTE the representation proposals, AXIOM-X2 the
executable arithmetic, PCRG and Lean the checked certificates, and RME
the gated recurrence and knowledge reuse.

This is a proposed integration, not evidence that these separate modules
already solve problems in number theory. Prefer finite independently
replayable examples to an attempt to reproduce complete major proofs in
one increment. See [ATG research gates](arithmetic_tensor_geometry_roadmap.md).
