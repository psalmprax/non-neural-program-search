# UMSD adversary generator: the C program's interface, version 1

**Status:** specification, written before either side exists (22 December 2026).
**Companion to:** `docs/umsd_holdout_tiers_v1.md` (sections 3, 4 and 7), which says what the generator is for. This
document fixes only how its C levels (L1 and L3) are called and what they print, so that the Python orchestrator
(`src/holdout_tiers.py`, which also runs L2 with Z3) and the C program meet through this interface and nothing else.

## 1. The program

`advgen`, built by `make` in `src/adversary_gen/` (C11, nothing beyond the C standard library and libm; it must build
with `cc -std=c11 -O2 -Wall -Wextra -Werror` under gcc and clang). One conjecture per run, read from standard input:

```
advgen L1 [--cap 50000] [--max-size 3]                                   < problem.txt
advgen L3 --seed <unsigned 64-bit decimal> [--restarts 10000] [--steps 2000] [--sizes 5,6] < problem.txt
```

Defaults are the values shown; the holdout specification's caps are the defaults.

## 2. Input

ASCII lines, each ending in `\n`; blank lines are ignored.

```
symbol <name> <arity>            one per symbol, in the signature's declared order; 0 <= arity <= 3; at most 8
axiom <id> <formula>             any number, including none
consequence <id> <formula>       exactly one, after the axioms
```

A name or id is `[A-Za-z_][A-Za-z0-9_-]*`, at most 64 characters (ids may contain `-`; symbol and variable names may
not). A formula is an S-expression, tokens separated by one or more spaces:

```
formula := (forall (v ...) formula) | (exists (v ...) formula)      one or more variables
         | (= term term) | (not formula) | (and formula formula ...) | (or formula formula ...)
         | (implies formula formula) | true | false
term    := variable | constant | (symbol term ...)                  exactly arity arguments
```

A bare name is a constant if it is a declared symbol of arity 0, and otherwise must be a variable bound by an
enclosing quantifier; a variable may not have a symbol's name, and a quantifier may not rebind a variable already
bound around it. A symbol of arity ≥ 1 is never bare. At most 8 distinct variables per formula, nesting depth at most
64.

**Semantics.** Standard first-order semantics with equality over the carrier {0, …, n−1}, n ≥ 1. A structure gives
every symbol of arity k a total function {0, …, n−1}^k → {0, …, n−1} (a constant is one value). The conjecture is
"all axioms imply the consequence"; a **countermodel** is a structure in which every axiom is true and the consequence
is false.

**Invalid input** (or invalid arguments): print one JSON object `{"error": "<message>"}` on standard output and exit
with status 2. Nothing else ever exits non-zero except a crash.

## 3. Output

One JSON object on standard output, exit status 0. Keys in this order (whitespace free):

- `"verdict"`: `"WITNESS"`, `"EXHAUSTED"`, `"BUDGET_SPENT"` or `"UNAVAILABLE"`.
- `"level"`: `"L1"` or `"L3"`.
- For `WITNESS`: `"n"`; `"structure"`, an object mapping each symbol, in declared order, to its table: a list of n^arity
  values in row-major order of the argument tuple (first argument most significant; a constant is a list of one
  value); `"assignment"`, an object mapping each variable of the consequence's outermost `forall` (empty if it does not
  begin with `forall`) to a value under which the rest of the consequence is false.
- For `EXHAUSTED` (L1 only): `"n"`, the largest size such that every size 1 … n was enumerated completely with no
  countermodel; `"sizes_exhausted"`, the list 1 … n; and, when the cap stopped L1 before `--max-size`,
  `"stopped_before": n + 1` and `"classes_at_next_size"`.
- For `BUDGET_SPENT` (L3 only): nothing beyond `consumed`.
- For `UNAVAILABLE`: `"reason"` (for example a table that would not fit in memory).
- `"consumed"`: for L1, `{"classes": …, "structures": …, "classes_per_size": {"1": …, …}}` (representatives examined;
  structures generated, canonical or not); for L3, `{"seed": …, "restarts": …, "steps": …, "models": …}` (restarts
  begun, single-entry changes made, structures reached with zero violated axiom instances).

## 4. L1: complete enumeration with one representative per isomorphism class

- Sizes 1, 2, … `--max-size`, in order. Before enumerating size n, compute the exact number of isomorphism classes of
  the signature's structures at size n (classes under Sₙ relabelling the carrier in every table at once; Burnside's
  lemma). Enumerate size n only if the classes already examined plus that number do not exceed `--cap`; otherwise stop
  with `EXHAUSTED(n − 1)`.
- Examine exactly one representative of each class at size n: the structure whose encoding (all tables concatenated,
  symbols in declared order, each table row-major) is lexicographically smallest in its orbit. Each representative
  examined counts as one class.
- Stop at the first representative, in increasing order of that encoding, that is a countermodel, and report it.
- Same input and arguments, same output bytes.

## 5. L3: seeded local search toward models of the axioms

- The only random source is splitmix64 with state = seed: `state += 0x9E3779B97F4A7C15; z = state;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9; z = (z ^ (z >> 27)) * 0x94D049BB133111EB; return z ^ (z >> 31);` (64-bit
  unsigned arithmetic), so a run is identical on every platform. How draws become choices is the author's, stated in
  the README.
- Restart r (r = 0, 1, …) uses the size `sizes[r mod len(sizes)]` and starts from a structure whose every table entry
  is drawn uniformly. It then makes at most `--steps` single-entry changes, each chosen to reduce the number of
  violated axiom instances. An instance is an assignment of an axiom's outermost `forall` variables under which the
  rest of the axiom is false; an axiom without an outer `forall` has one instance. The choice rule (for example
  min-conflicts with a fixed share of random moves) is the author's, deterministic given the seed, and stated in the
  README.
- A structure with zero violated instances is a model: count it, test the consequence, and stop with `WITNESS` if the
  consequence is false there. What the search does after a model that satisfies the consequence (continue with a
  random change, or start the next restart) is the author's, stated.
- `BUDGET_SPENT` when every restart has been used.

## 6. Tests the author ships

`make test` builds and runs them with no network. At least:

- the class counts for one binary operation at n = 1, 2, 3 are 1, 10 and 3,330, and for one unary operation 1, 3
  and 7;
- associativity ⇒ (x·x)·(y·y) = (y·y)·(x·x) gives a witness at n = 2 at L1 (the left-zero semigroup or another; this
  document fixes only which representative comes first);
- the group axioms (associativity, a left identity constant, a left inverse) ⇒ commutativity give `EXHAUSTED(2)` at
  L1 with `stopped_before: 3`, because that signature's size-3 classes exceed the default cap (its smallest
  countermodel has size 6);
- a conjecture that is a theorem (for example associativity ⇒ associativity) never gives a witness at L1 or L3;
- invalid input exits with status 2.

## 7. Independence

As `docs/umsd_holdout_tiers_v1.md` section 7 requires, L1 and L3 are written by an author other than the proposers'
and the orchestrator's: an AI agent started fresh and given only that document and this one. It reads nothing else in
the repository. `src/adversary_gen/README.md` states this, the algorithm choices left to the author, and the SHA-256
of both documents.
