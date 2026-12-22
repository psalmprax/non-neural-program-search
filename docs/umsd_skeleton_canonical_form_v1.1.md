# UMSD skeleton canonical form, version 1.1, and the independent implementation (T-BS4)

**Status:** specification, frozen before either implementation exists (22 December 2026).
**Replaces:** the owner's "Independent canonicalizer specification — T-BS4" (version 1, pasted 22 December 2026),
which this document corrects; every change is listed in section 2.
**Used by:** `docs/umsd_skeleton_miner_v0.1.md` (the miner), the Python reference `src/skeleton_canon.py`, and the
independent Rust implementation in psalmprax/axiom-gtc.

## 1. Purpose and independence rules

T-BS4 exists to catch behaviour that breaks this specification but that a single implementation hides behind its own
consistency. It is a second implementation of the canonical form, written from this document alone. The rules, all
blocking:

1. **Written from the specification, not ported.** The author of the second implementation does not read the
   reference source (`src/skeleton_canon.py` or anything in psalmprax/non-neural-program-search) until their
   implementation reproduces every worked example in section 8.
2. **Different language and runtime.** The reference is Python. The independent implementation is Rust, in
   psalmprax/axiom-gtc, with no Python bindings in the test path: the two meet only through the batch interface of
   section 7.
3. **No shared code**: no shared crate, generated table or constant module.
4. **Tables typed twice.** Any constant table (the five kind bytes, the header) is typed by hand in each
   implementation from this document; the test compares them byte for byte through the worked examples.
5. **Disjoint development inputs.** The two implementations share no input until the frozen differential set of
   section 10.

The author states in the pull request the language, the SHA-256 of this document, and that the reference source was
unread. **In this project the second author is an AI agent started fresh and given only this document**; that is
declared as such, and it is weaker than a different human author (section 13).

## 2. What changed from version 1

| # | Version 1 said | Version 1.1 says | Why |
|---|---|---|---|
| V1 | Divide by the leading nonzero coefficient in input order (term index ascending, then variable index) | Divide by the coefficient of the smallest monomial in a content-derived monomial order (section 4) | Input order is not content: 3x₁+2x₂ and 2x₁+3x₂ are one orbit (swap x₁, x₂) yet came out as `1/1*x1^1\|2/3*x2^1` and `1/1*x1^1\|3/2*x2^1`. The existing `canonicalize_polynomial_invariant` (`src/umsd/structure.py`) already sorts before it divides. |
| V2 | One list of terms per system | Five kinds with their own groups; a vector field permutes its equations together with its variables | The miner's main kind is a system of equations; permuting variables without the equations is a different (wrong) group. |
| V3 | A term has at least one factor | A term may have none (a constant term) | x′ = μ + x² has a constant term. |
| V4 | Worked example: "single term 2x₁ + 3x₂", "compare at byte 4" | Two terms; the first difference is at offset 9 of the body (section 8) | Arithmetic of the example. |
| V5 | Digest BLAKE3 | Digest SHA-256 of the canonical bytes | The interface was already named `canonical_sha`; SHA-256 needs no new dependency on the Python side. Comparisons are on bytes either way. |
| V6 | 1,000,000 differential cases at the fixtures' sizes | The same count with n ≤ 6 (n ≤ 5 for invariant families), plus 2,000 cases at n = 7 and 8 | An n = 8 orbit is 40,320 serializations per system; the Python side could not do a million of them. |
| V7 | `explain` returns λ as i64 / u64 | λ as an exact reduced fraction written in decimal | Coefficients are unbounded rationals. |
| V8 | `canonicalize(bytes)` with no input grammar | Section 6 defines the input bytes | Both sides must parse the same inputs. |
| V9 | The full orbit at n = 8 | The canonical form is defined for 1 ≤ n ≤ 8; larger n is refused with an error | Pruning above n = 8 is not covered by T-BS4 (version 1's own limit); the miner quarantines such systems. |

## 3. Numbers and strings

- A coefficient is an exact rational p/q in lowest terms with q ≥ 1, written `p/q` in decimal, always with the `/q`
  (also for q = 1), with a leading `-` when p < 0, no `+`, no leading zeros, and zero as `0/1`.
- All bytes are ASCII except the two header bytes. No whitespace anywhere. No floating point, also not in
  intermediate steps.
- Byte strings compare byte-lexicographically as unsigned bytes; a proper prefix sorts first.

## 4. Monomials, terms and polynomials

Variables are x0 … x(n−1). A monomial is an exponent vector α ∈ ℕⁿ.

- **Factor string** of α: for each i with αᵢ > 0, in increasing i, the text `x<i>^<αᵢ>`, joined by `*`. The constant
  monomial (all αᵢ = 0) has the empty factor string.
- **Monomial key**: the factor string's bytes. **Monomial order**: byte order on keys (so the constant monomial,
  whose key is empty, comes first). This order depends on the monomial alone, never on a coefficient or on input
  order.
- **Term string**: the coefficient, then, if the monomial is not constant, `*` and the factor string. Examples:
  `3/2*x0^1*x1^2`, `-5/1`.
- **Polynomial string**: its nonzero terms in monomial order, joined by `|`. The zero polynomial is the empty
  string.

## 5. The five kinds

Each kind has a kind byte, a group, and a body. Under a permutation σ of {0,…,n−1}, **variable i is renamed σ(i)**:
a monomial α becomes β with β_σ(i) = αᵢ.

| kind byte | kind | group |
|---|---|---|
| 1 | vector field (VF): n polynomial equations, xᵢ′ = fᵢ(x) | σ ∈ Sₙ on variables and equations together, and one nonzero rational scale of the whole system |
| 2 | polynomial invariant (PI): one polynomial | σ ∈ Sₙ on variables, and one nonzero rational scale |
| 3 | invariant family (IF): the linear span of a finite set of polynomials | σ ∈ Sₙ on variables (a span has no scale) |
| 4 | polyhedron (PH): an irredundant set of rows a·x ≤ b | σ ∈ Sₙ on variables, any row order, a positive scale per row |
| 5 | operation table (OT): one binary operation on {0,…,n−1} | σ ∈ Sₙ by relabelling the carrier (isomorphism) |

**Body under σ**, per kind:

- **VF.** Equation i of the input becomes equation σ(i), with every monomial renamed. λ is the coefficient of the
  first monomial (monomial order) of the lowest-index nonzero equation; every coefficient is divided by λ. The body
  is, for i = 0 … n−1, `E<i>:` followed by equation i's polynomial string, joined by `;`. If every equation is zero,
  nothing is divided.
- **PI.** Rename; λ is the coefficient of the first monomial; divide; the body is the polynomial string. The zero
  polynomial's body is empty.
- **IF.** Rename every generator. Write their coefficients as rows of a matrix whose columns are the monomials that
  occur, in monomial order. Bring it to reduced row echelon form over ℚ (pivots found left to right, pivot entries
  1, zeros above and below each pivot), drop zero rows. The rows, in order of their pivot columns, are polynomials;
  the body is their polynomial strings joined by `;`. An empty span has an empty body.
- **PH.** Rename the columns of every row. Divide each row (a and b together) by |aⱼ|, the absolute value of its
  first nonzero entry in index order (a positive number, so the inequality keeps its direction). Write a row as
  `a0,a1,…,a(n−1)<=b`. Sort the row strings by bytes, collapse exact duplicates, join by `;`. No constraint at all
  gives an empty body. A row with every aⱼ = 0 is invalid input.
- **OT.** The new table is T′[σ(a)][σ(b)] = σ(T[a][b]). The body is its n² entries in row-major order, in decimal,
  joined by `,`.

**Canonical bytes** = `SKEL1` (5 bytes) + kind byte + n as one byte + the **smallest body over all σ ∈ Sₙ** (the
header is the same throughout an orbit). **Digest** = SHA-256 of the canonical bytes. The header keeps the five
namespaces apart: equal bodies of different kinds never give equal bytes.

Why this is well defined: the set of bodies over all σ is the same for every member of an orbit (σ ranges over the
whole group), the scale λ and the row scales depend only on which monomials or entries are nonzero, and no step
reads the input's order.

## 6. Input bytes

`canonicalize` takes bytes in the same grammar, but loose:

- the header `SKEL1`, the kind byte (1–5), n as one byte, 1 ≤ n ≤ 8;
- **VF**: n equations `E<i>:<poly>` joined by `;`, each i in 0…n−1 exactly once, in any order;
- **PI**: one `<poly>`; **IF**: one or more `<poly>` joined by `;`;
- **PH**: zero or more rows `<c>,…,<c><=<c>` (n coefficients, then b) joined by `;`, in any order, any positive
  scale;
- **OT**: n² decimal entries, each < n, joined by `,`;
- `<poly>`: terms joined by `|` in any order, possibly none. A term is a coefficient optionally followed by `*` and
  factors `x<i>^<e>` (i < n, e ≥ 1) joined by `*`, in any order, each variable at most once in a term. Coefficients
  need not be in lowest terms (but q ≥ 1); a zero coefficient is allowed and dropped; repeated monomials in one
  polynomial are added.

Anything else is invalid and both implementations return an error, not a form.

## 7. Interface

Both implementations expose:

```
canonicalize(bytes) -> bytes                       canonical bytes
orbit_size(bytes) -> integer                       number of distinct bodies over Sₙ (n! / |automorphisms|)
canonical_sha(bytes) -> 32 bytes                   SHA-256 of the canonical bytes
explain(bytes) -> (sigma, lambda)                  see below
```

`explain` returns sigma as n integers, sigma[i] = the canonical index of input variable i, for the
lexicographically smallest σ that gives the smallest body; and lambda, the divisor used at that σ, as a reduced
fraction `p/q` (VF and PI; `1/1` for the other kinds). It is used to minimize divergences, not to score.

**Batch mode**, the only way the two implementations meet: one input per line on standard input, as lowercase
hexadecimal of its bytes; one output per line: `hex(canonical bytes) TAB hex(digest) TAB orbit size TAB sigma
(comma-separated) TAB lambda`, or `ERROR TAB <reason>` for invalid input.

## 8. Worked examples (checked by hand; both implementations must reproduce them exactly)

Bodies are shown without the header.

**WE1 (PI, n = 2): 2x0 + 3x1**, input `2/1*x0^1|3/1*x1^1`.
- σ = identity: the first monomial is `x0^1`, coefficient 2: body `1/1*x0^1|3/2*x1^1`.
- σ = swap: the polynomial is 3x0 + 2x1; first monomial `x0^1`, coefficient 3: body `1/1*x0^1|2/3*x1^1`.
- The bodies first differ at offset 9 (`3` against `2`): **canonical body `1/1*x0^1|2/3*x1^1`**. The input 3x0 + 2x1
  gives the same body, as it must (version 1 did not). Orbit size 2; explain: sigma `1,0`, lambda `3/1`.

**WE2 (VF, n = 2, four terms): x0′ = 2x0 − x0x1, x1′ = −3x1 + x0x1.**
- σ = identity: equation 0 has `x0^1` before `x0^1*x1^1` (a proper prefix sorts first), so λ = 2. Equation 1 has
  `x0^1*x1^1` before `x1^1`. Body `E0:1/1*x0^1|-1/2*x0^1*x1^1;E1:1/2*x0^1*x1^1|-3/2*x1^1`.
- σ = swap: the old equation 1 becomes equation 0: −3x0 + x0x1, so λ = −3. Body
  `E0:1/1*x0^1|-1/3*x0^1*x1^1;E1:1/3*x0^1*x1^1|-2/3*x1^1`.
- First difference at offset 15 (`2` against `3`): **canonical body
  `E0:1/1*x0^1|-1/2*x0^1*x1^1;E1:1/2*x0^1*x1^1|-3/2*x1^1`**. Orbit size 2.

**WE3 (PI, n = 1, degenerate): −2 + 4x0²**, input `4/1*x0^2|-2/1`. The constant monomial's key is empty and comes
first, so λ = −2: **canonical body `1/1|-2/1*x0^2`**. Orbit size 1; lambda `-2/1`.

**WE4 (OT, n = 2): the left-zero semigroup x·y = x**, input entries `0,0,1,1`. Under the swap, T′[1][1] = σ(T[0][0])
= 1, T′[1][0] = 1, T′[0][1] = 0, T′[0][0] = 0: the same table. **Canonical body `0,0,1,1`**, orbit size 1 (the
swap is an automorphism).

**WE5 (PH, n = 2): x0 ≥ 0, x1 ≥ 0, 2x0 + 4x1 ≤ 8**, rows `-1/1,0/1<=0/1;0/1,-1/1<=0/1;2/1,4/1<=8/1`.
- σ = identity: the third row is divided by 2: rows `-1/1,0/1<=0/1`, `0/1,-1/1<=0/1`, `1/1,2/1<=4/1`, already in
  byte order.
- σ = swap: the third row is (4, 2 | 8), divided by 4: `1/1,1/2<=2/1`.
- **Canonical body `-1/1,0/1<=0/1;0/1,-1/1<=0/1;1/1,1/2<=2/1`**. Orbit size 2.

**WE6 (IF, n = 2): the span of 2x0 + x1²**, input `2/1*x0^1|1/1*x1^2`.
- σ = identity: columns `x0^1`, `x1^2`; the row (2, 1) reduces to (1, 1/2): body `1/1*x0^1|1/2*x1^2`.
- σ = swap: the generator is x0² + 2x1; columns `x0^2`, `x1^1`; row (1, 2): body `1/1*x0^2|2/1*x1^1`.
- First difference at offset 7: **canonical body `1/1*x0^1|1/2*x1^2`**.

## 9. Correctness oracle (independent of both implementations)

- **Orbit by transpositions, n ≤ 4.** Generate the orbit by repeatedly applying the adjacent transpositions to the
  input until no new body appears (not by looping over Sₙ), and confirm the returned body is the smallest. This
  catches a specification both implementations share, which their agreement cannot.
- **Reachability.** For the returned form, recover σ from `explain`, apply it and the stated λ to the input, and
  confirm the result is the returned body. A form outside the orbit fails without search.
- **Idempotence.** `canonicalize(canonicalize(x)) == canonicalize(x)`.

## 10. Differential fuzzing

Inputs come from a generator in the harness (part of neither implementation), with seeds frozen before the run; each
input is sent to both, and the **bytes** are compared, never only the digests.

| class | inputs | count |
|---|---|---|
| A | random systems of every kind at the fixtures' degree, arity and coefficient sizes, n ≤ 6 (IF n ≤ 5) | 400,000 |
| B | maximum symmetry: equal coefficients, all-equal terms, symmetric tables and polytopes | 200,000 |
| C | degenerate: n = 1, a single nonzero term, all-zero systems, negative leading coefficients, empty constraint sets | 200,000 |
| D | one mutation of a class-A input: a coefficient changed, two terms or rows swapped, one table entry changed | 200,000 |
| E | class A at n = 7 and 8 | 2,000 |

## 11. Divergence handling

Any divergence fails both implementations. Delta-debug it to the smallest differing input, add that input to a
permanent fixture set with the verdict (which implementation was right, against which oracle of section 9), and only
then repair. Never repair the one that looks wrong without recording the verdict.

## 12. Role swap

Independence belongs to the pair and is used up by adoption. If the Rust implementation becomes the miner's
production path, the Python one becomes the checker. If both become production in different code paths, a third
implementation is needed, in a third language, by a third author.

## 13. Limits

- **A mistake shared by this document is the failure neither implementation catches.** The worked examples and the
  n ≤ 4 oracle are the only defence, and they cover small cases. Any change to this document means redoing the worked
  examples by hand.
- **An AI second author is not a different author.** It shares the reference author's model family and may share its
  blind spots; the declaration says so.
- The fuzz classes follow the fixtures' distributions and under-sample systems unlike them. Coverage of the
  canonical form is not coverage of the miner.
- Polyhedra must be irredundant before canonicalization (the miner removes redundant rows by an exact implication
  check); two representations of one polytope that differ by a redundant row are different inputs here.
- n > 8 is refused, not pruned.
