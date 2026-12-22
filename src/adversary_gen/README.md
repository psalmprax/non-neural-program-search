# advgen: levels L1 and L3 of the UMSD adversary generator

`advgen` implements the C program specified in `umsd_adversary_generator_interface_v1.md`
(sections 1 to 7), for the purpose described in `umsd_holdout_tiers_v1.md` (levels L1 and L3
of section 4; level L2 is not part of this program).

## Declaration

- **Language:** C11, using only the C standard library. libm is linked, as the interface allows,
  but no function from it is used.
- **Documents read**, and nothing else:

  | document | SHA-256 |
  |---|---|
  | `umsd_holdout_tiers_v1.md` | `cd489f56128b419f9fb18459ebf3920388c0e077bb2780d42381abb1035b4c8c` |
  | `umsd_adversary_generator_interface_v1.md` | `eb5446e1e77a18193b74f101661187fb9d251d22d26c1478c0598771b376836d` |

- **Author:** an AI agent (Claude, made by Anthropic), started fresh for this task and given only
  the two documents above. It read nothing else in the repository: no other document, no source
  code of the proposers, the orchestrator or L2, and no training traces.
  - Besides the two documents it opened only its own working folder.
  - It used the system's compilers, make, sha256sum and Python 3. Python computed reference values
    for the tests: splitmix64 outputs and Burnside counts.
  - It used no network.
- This is **weaker independence than a different human author would give**: an AI agent can
  share systematic blind spots with other AI-written parts of the project, and it was not chosen
  or supervised as an independent person would be.

## Building, calling, testing

```
make                 # builds ./advgen with cc -std=c11 -O2 -Wall -Wextra -Werror
make CC=clang        # the same with clang
make test            # builds and runs every test; exit status 0 only if all pass
make clean
```

Both gcc 13.3 and clang 18.1 build it with no warnings.

```
advgen L1 [--cap 50000] [--max-size 3]                                    < problem.txt
advgen L3 --seed <u64> [--restarts 10000] [--steps 2000] [--sizes 5,6]   < problem.txt
```

The defaults are the values shown. Arguments:

| argument | accepted values |
|---|---|
| level | `L1` or `L3`, first argument |
| `--cap` (L1) | unsigned 64-bit decimal, 0 to 18446744073709551615 |
| `--max-size` (L1) | integer 1 to 8 |
| `--seed` (L3, required) | unsigned 64-bit decimal |
| `--restarts`, `--steps` (L3) | integer 0 to 4294967295 |
| `--sizes` (L3) | 1 to 64 comma-separated decimal integers, each at least 1, no spaces |

Options may come in any order after the level. An option is refused if it is unknown for that
level, given twice, missing its value, or written as `--opt=value`. Numbers are decimal digits
only: no sign, no exponent. Leading zeros are accepted.

Exit status is 2 for invalid arguments or invalid input, which print `{"error": "<message>"}`.
Everything else exits with 0, including `UNAVAILABLE`. An out-of-memory condition is reported as
`UNAVAILABLE` with reason `"out of memory"`.

## Output

There is exactly one JSON object on standard output, with no whitespace between tokens and
followed by one newline. Keys come in the order fixed by section 3. Examples (all produced by
`make test`):

```
{"verdict":"WITNESS","level":"L1","n":2,"structure":{"mul":[0,0,1,1]},"assignment":{"x":0,"y":1},"consumed":{"classes":5,"structures":5,"classes_per_size":{"1":1,"2":4}}}
{"verdict":"EXHAUSTED","level":"L1","n":2,"sizes_exhausted":[1,2],"stopped_before":3,"classes_at_next_size":265842,"consumed":{"classes":65,"structures":65,"classes_per_size":{"1":1,"2":64}}}
{"verdict":"BUDGET_SPENT","level":"L3","consumed":{"seed":3,"restarts":50,"steps":0,"models":0}}
{"verdict":"UNAVAILABLE","level":"L3","reason":"size 300 exceeds the largest supported size 255","consumed":{"seed":1,"restarts":0,"steps":0,"models":0}}
```

- Every verdict has `consumed`. `UNAVAILABLE` reports what had been consumed before the level
  stopped.
- The numbers `classes_at_next_size` and `seed` are printed as exact decimal JSON integers.
  `classes_at_next_size` is computed with exact big integers and can exceed 64 bits. For example,
  five binary operations with `--cap 1000000` give `"classes_at_next_size":492385451093553791610`
  at n = 3, a test that agrees with a separate Python computation.
- `assignment` lists the variables of the consequence's outermost `forall` in the order they are
  written there. Its values are the **first** tuple, in row-major order (first variable most
  significant), under which the rest of the consequence is false. It is `{}` when the consequence
  does not begin with `forall`.

## L1: complete enumeration, one representative per class

1. For n = 1, 2, … `--max-size`, the exact number of isomorphism classes at size n is computed
   first, by Burnside's lemma: classes = (1/n!) Σ over permutations s of Fix(s).
   - Fix(s) depends only on the cycle type of s, so the sum runs over the partitions of n,
     weighted by n!/∏ j^(m_j) m_j!.
   - Consider a symbol of arity k ≥ 1 and a k-tuple of cycles with lengths l₁…l_k. That product
     of cycles splits into (l₁⋯l_k)/L orbits of argument tuples, where L = lcm(l₁…l_k). On each
     orbit, a fixed table is determined by one value, which must lie on a cycle whose length
     divides L. That gives Σ{|c| : |c| divides L} choices per orbit.
   - A constant must be a fixed point of s.
   - The arithmetic is exact (big integers).
2. **Cap rule:** size n is enumerated only if (classes examined so far) + (classes at n) ≤
   `--cap`. Otherwise L1 stops with `EXHAUSTED(n−1)`, `stopped_before: n` and
   `classes_at_next_size`.
3. **Representatives:** the encoding is all tables concatenated, symbols in declared order, each
   in row-major order. The representative of a class is its lexicographically smallest encoding.
   - **Enumeration order:** representatives are examined in increasing lexicographic order of
     the encoding. A depth-first search assigns the encoding positions in order, trying values
     0 … n−1 at each position.
   - **Pruning:** the search keeps every permutation s that is still "undecided" (the relabelled
     structure and the structure agree on every position compared so far). It continues each
     comparison as far as the assigned prefix determines both the entry and its image s(S[src]).
   - If an image is smaller at the first difference, no completion of the prefix is canonical,
     so the prefix is cut. If it is larger, s is dropped for that subtree.
   - At a complete structure every comparison is finished, so the structure is canonical exactly
     when it was not cut there.
   - The first canonical structure in which every axiom holds and the consequence fails is
     reported.
4. `consumed.classes` counts representatives examined, including a reported witness.
   `classes_per_size` has a key for every size whose enumeration began. `consumed.structures`
   counts the complete structures the search reached, canonical or not (after prefix pruning,
   so it is smaller than nᴺ).
5. **Self-check:** after a size is enumerated without a witness, the number of representatives
   must equal the Burnside count. If it does not, the output is `UNAVAILABLE` with reason
   `internal error …`, never a wrong `EXHAUSTED`.
6. **Speed:** one binary operation through n = 3 (3,341 classes) takes about 2 ms, process start
   included. One unary operation through n = 8 (1,501 classes, 8! permutations) takes about
   0.1 s.

## L3: seeded local search toward models of the axioms

**PRNG.** splitmix64 exactly as the interface states, with state = seed. A uniform integer in
[0, m) is drawn by rejection: draw x, and if x < 2⁶⁴ mod m, draw again; otherwise return
x mod m. This is exactly uniform, and every choice below uses it.

**Restarts.** Restart r uses size `sizes[r mod len]`. Its tables are drawn uniformly, one draw
per entry: symbols in declared order, each table in row-major order.

**Instances.** An instance of an axiom is a tuple of values for the variables of its
**outermost `forall` node**. An axiom without an outer `forall` has one instance. The instance
is violated when the rest of the axiom is false there.
- The search keeps, for every instance, whether it is violated and the set of table entries its
  last evaluation read. For every entry it keeps the instances that read it.
- A change to one entry can only affect the instances that read it, because an evaluation that
  did not read that entry follows the same path. So each candidate change is scored, and each
  chosen change applied, by re-evaluating exactly those instances.

**Move rule** (min-conflicts with tabu and a fixed share of random moves). Each step makes
exactly one single-entry change, to a different value:
1. Draw `u = below(100)`. Then pick a violated instance with `below(V)`, from the list of
   violated instances in the program's order. That list appends an instance when it becomes
   violated and moves the last element into the place of a repaired one.
2. **Greedy move (u ≥ 10).** For every entry the instance read (in first-read order) and every
   other value (ascending), compute the resulting total number of violated axiom instances.
   - A candidate is *tabu* if it gives an entry back a value that entry lost recently. It stays
     tabu for that entry at steps s+1 … s+T−1, where s is the step at which the value was lost
     and T = 10 + `below(6)` is drawn at step s.
   - A tabu candidate is still allowed if it would leave fewer violated instances than any
     structure seen so far in this restart (aspiration).
   - Among allowed candidates, the one with the fewest violated instances is taken. Ties are
     broken uniformly: the t-th tied candidate (t ≥ 2) replaces the current choice when
     `below(t) = 0`.
   - The chosen move can leave the count unchanged or higher when no candidate lowers it.
3. **Random move (u < 10, or every greedy candidate tabu).** Pick an entry the instance read with
   `below(k)` and a new value with `r = below(n−1)`. The new value is r if r is below the current
   value, otherwise r+1.
4. Draw the tabu tenure extra, `below(6)`, and apply the change.

**After a model.** A structure with zero violated instances is counted in `models`. The
consequence is then tested, and L1's rule picks the falsifying assignment. If the consequence is
false, the result is `WITNESS`. If it holds, **the next restart begins**: the restart's unused
steps are dropped. So every restart reaches at most one model. The initial random structure can
itself be a model (0 steps).

**Dead restarts.** If an initial structure has a violated instance that read no table entry, that
instance is violated in every structure of that size. The same holds with n = 1 and any
violation, since no entry can change. In either case the restart ends at once with no steps.

**Limits (→ `UNAVAILABLE`, checked before any restart, for the sizes that will be used):**
- every size must be at most 255 (table values are bytes);
- at most 4,194,304 table entries per structure;
- at most 4,194,304 axiom instances per structure;
- at most 8,388,608 stored read slots.

**Measured** (seed 1, defaults 10,000 restarts × 2,000 steps, sizes 5,6, on this machine):

| conjecture | result | consumed | time |
|---|---|---|---|
| associativity ⇒ squares commute | `WITNESS` n=5 | 1 restart, 23 steps, 1 model | 0.004 s |
| group axioms ⇒ commutativity | `BUDGET_SPENT` | 10,000 restarts, 19,986,286 steps, 7 models | 42 s |
| associativity ⇒ associativity | `BUDGET_SPENT` | 10,000 restarts, 231,498 steps, 10,000 models | 1.0 s |
| one three-variable axiom with no finite model (associativity ∧ no idempotent) ⇒ commutativity | `BUDGET_SPENT` | 10,000 restarts, 20,000,000 steps, 0 models | 183 s |

The last row is the slowest kind of input, because every restart spends its whole 2,000 steps.

**Pruned scoring.** A candidate's score is a sum over the instances that read the entry. That
sum is abandoned as soon as it must exceed the best score found so far, or the bound a tabu
candidate needs for aspiration. The test is: partial sum − (violated readers not yet evaluated)
> bound. Such a candidate can neither win nor tie, so the chosen move and the PRNG draws are
exactly those of the full count. Before and after this change the outputs were byte-identical on
345 runs (every test problem, five seeds, three size lists) and on the default-budget runs
above. Time fell from 66 s to 42 s for the groups row and from 295 s to 183 s for the last row.

### Why these choices

I compared plain min-conflicts at several noise levels, tabu at several tenures, and two
weighting schemes. The test was the number of restarts that reach a model, on axioms with the
consequence `true`: semigroups, monoids, bands, quasigroups, loops, lattices, a ternary
majority operation, and groups.
- The final rule (10 % random moves, tabu tenure 10 + uniform{0..5}) reached a model in 500 of
  500 restarts for every one of them except groups (seed 99, default steps and sizes).
  - Groups: 2 of 500.
  - Plain min-conflicts with the same noise failed in 2 to 11 % of restarts on monoids, bands,
    loops and lattices.
- Static per-axiom weights did slightly better but change the objective. The interface defines
  the objective as the plain *number* of violated instances, so I kept the plain count.

**Groups are a known weak case of this design.** The only models of the group axioms are
groups: 30 labelled ones at n = 5 and 480 at n = 6.
- The search stops in structures where associativity and the left identity hold and only
  left-inverse instances are violated. Associativity's 216 instances outweigh the inverse's 6,
  so every single repair breaks more instances than it fixes.
- Longer restarts (200,000 steps), tabu and weighting did not change this.
- L3 at the default budget therefore rarely reaches a group. In the run above it reached 7, none
  non-abelian. It reports this honestly as `BUDGET_SPENT` with `models: 7`.
- By contrast, lattices ⇒ distributivity, whose smallest countermodels (N₅, M₃) have size 5 and
  are out of reach of L1 and of L2 at n = 4, is refuted by L3 within a few restarts.

## Input: the choices made where the grammar is silent

- **Tokens:** `(` and `)` are tokens by themselves and need no spaces around them. Any other
  token is a maximal run of characters other than space and parentheses, separated by one or
  more spaces. Leading and trailing spaces on a line are ignored. A line of spaces only is blank.
- **Characters:** only printable ASCII, spaces and `\n` are accepted. Tabs, carriage returns
  (`\r\n` line ends), NUL and non-ASCII bytes are refused. The last line may lack its `\n`.
  Input over 16 MiB is refused.
- **Line order:** all `symbol` lines come first, then the `axiom` lines, then exactly one
  `consequence` line. Only blank lines may follow it. There are no comment lines.
- **Arity** is one digit, `0` to `3`.
- **Names:** symbol and variable names are `[A-Za-z_][A-Za-z0-9_]*`. Ids may also contain `-`.
  The limit is at most 64 characters.
  - Symbol names must be distinct.
  - Ids are not checked for uniqueness, because they do not appear in the output.
- **Keywords are not reserved.** A symbol or variable may be called `and`, `forall`, `true`, …
  The position decides the meaning: a formula position takes the connectives and `true`/`false`;
  a term position takes symbols and variables. An example is in `tests/problems/keywords_as_names.txt`.
- **`(c)`** for a constant `c` (arity 0, zero arguments) is accepted and means `c`.
- **Variables:** a quantifier may not rebind a variable bound around it, nor list one variable
  twice. A variable may not have a symbol's name. Sibling quantifiers may reuse a name, and that
  name counts once among the 8 distinct variables of a formula.
- **Nesting depth** is the number of parentheses open at once, at most 64. This includes the
  parentheses of quantifier variable lists.

## Ambiguities in the documents, and the readings taken

1. **"each chosen to reduce the number of violated axiom instances"** (interface §5). Read as:
   the greedy criterion is the number of violated instances after the change. When no candidate
   lowers it, the least-bad candidate is still taken. The interface's own example ("a fixed share
   of random moves") shows that not every move must lower the count.
2. **"outermost forall"** (§3 assignment and §5 instances) is read as the single outermost
   `forall` node. For `(forall (x) (forall (y) φ))` the instances and the assignment cover x
   only, and `(forall (y) φ)` is "the rest".
3. **The error object** is printed exactly as section 2 writes it, `{"error": "<message>"}`, with a
   space after the colon. The "whitespace free" rule of section 3 is read as applying to the
   result object only. Both forms are valid JSON.
4. **A trailing newline** follows the JSON object. "Whitespace free" is read as applying inside
   the object, between tokens. String values such as `reason` contain spaces.
5. **`"structures"`** ("structures generated, canonical or not") counts the complete structures
   this enumerator reached. It is not nᴺ, because prefix pruning skips most non-canonical
   structures without generating them.
6. **`"classes_per_size"`** has keys only for sizes whose enumeration began. A size skipped by the
   cap gets no key.
7. **The cap stopping before size 1** (for example `--cap 0`) gives `EXHAUSTED` with `n: 0`,
   `sizes_exhausted: []`, `stopped_before: 1`, as the literal rule `EXHAUSTED(n−1)` says.
8. **`seed`** in `consumed` is a JSON number. Above 2⁵³ it needs a parser with exact integers,
   such as Python's.
9. **`UNAVAILABLE` still carries `consumed`**, read as a key every verdict has.
10. **Argument ranges** are not given by the interface. The ranges in the table above are this
    program's.
    - `--max-size` above 8 is refused, because the enumerator keeps every permutation of the
      carrier.
    - An L3 size that cannot be represented or would exceed the memory limits gives
      `UNAVAILABLE`, not an error, following the interface's example of a table that would not
      fit in memory.
11. **The holdout document says L1 is for n = 1, 2, 3** and the interface makes `--max-size` a
    parameter. Both are honoured: the default is 3 and larger sizes work up to 8.
12. **"nesting depth"** is read as parenthesis depth (see above). The two readings differ by at
    most one level.

## Tests (`make test`)

`tests/run_tests.sh` runs, and counts every check:

- **`tests/unit_tests`** (links the program's modules):
  - splitmix64 against reference values from a separate Python implementation. Seed 0 matches
    the published vector.
  - Uniform draws.
  - Burnside counts: binary 1, 10, 3330, 178981952; unary 1, 3, 7, 19, 47, 130, 343, 951;
    ternary 136 and 1270933717887; two binary operations 136 and 64573605; the group signature
    64 and 265842; constants; the empty signature. The hand-derived values were also confirmed
    by a separate Python computation of the orbits.
  - The orderly enumerator against a brute force written in the test, for 18 signatures and every
    size up to 2 to 6. The brute force covers all structures, takes the lexicographically
    smallest by trying every permutation, and requires the same representatives in the same
    order.
  - 14 inputs that must parse and 56 that must be refused, plus NUL-byte, depth 64/65 and
    64-character-name cases.
  - The evaluator on hand-checked structures, the falsifying-assignment order, and recorded read
    sets.
- **End-to-end runs of `./advgen`**, checked by **`tests/indep`**. This independent checker shares
  no code with advgen: it has its own S-expression reader, its own name-based evaluator and its
  own JSON reader. It provides:
  - re-checking of every reported witness, at L1 and at L3;
  - a **brute-force L1** compared field by field (verdict, witness, assignment, class counts,
    `stopped_before`, `classes_at_next_size`);
  - checks of key order and shape;
  - error-object checks.
- The end-to-end runs cover:
  - every test of interface section 6;
  - the cap rule at its edges;
  - ternary and constant symbols, nested and inner quantifiers, the empty signature,
    inconsistent axioms;
  - L3 witnesses for 14 conjectures with two seeds each;
  - L1 and L3 determinism;
  - byte-identical outputs from a gcc `-O0` build and a clang build;
  - 14 invalid inputs at both levels and 28 invalid argument lists;
  - negative controls showing that the checker rejects corrupted outputs: a wrong table entry, a
    wrong assignment, a wrong class count, a wrong `classes_at_next_size`, a renamed key, a
    witness that is not the first canonical countermodel, whitespace between tokens, and an error
    object without the space.

Separately (not part of `make test`), the program, the unit tests and the checker ran under
AddressSanitizer and UndefinedBehaviorSanitizer (with leak detection for the program) on every
test problem at both levels and on the invalid inputs. There were no reports, and the outputs
were byte-identical to the optimized build. All sources also compile without warnings at
`-O0`, `-O1`, `-O2`, `-O3` and `-Os` under both gcc and clang.

## Files

| file | contents |
|---|---|
| `advgen.h` | shared types and limits |
| `main.c` | arguments, input, errors |
| `parse.c` | the input grammar, compiled formulas |
| `eval.c` | evaluation, with and without recording reads |
| `bigint.c`, `burnside.c` | exact class counts |
| `enumerate.c` | orderly enumeration of canonical structures |
| `l1.c` | level L1 and the witness output |
| `l3.c` | level L3 |
| `tests/unit_tests.c` | unit tests |
| `tests/indep.c` | independent checker |
| `tests/run_tests.sh` | the `make test` driver |
| `tests/problems/`, `tests/invalid/` | test inputs |
