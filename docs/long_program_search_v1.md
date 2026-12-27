# Flagship long-program search, bounded first increment (stage 5ced940)

Goal: remove the native six-line ceiling without changing default search, and
test structure-aware long synthesis with exact proof. This is a local
research candidate, not an accepted default or globally shortest arbitrary
program synthesizer.

## Native implementation

`xe.Engine(..., long_programs=True)` compiles a separate opt-in ABI-compatible
8-line engine. Existing default six-line behavior remains. The native
program buffer can hold eight lines, dependency storage grows to seven,
and exact-state key storage grows with the configured capacity. The
multi-target entry point accepts a bounded, sorted, unique array of exact
example tuples and additional suffix lengths. It uses byte-exact binary
search rather than accepting a truncated hash. Target arrays are retained
for the synchronous call and reset in a finally guard. No learned/alternating
ranking is enabled on this path.

`long_superopt.py` constructs a backwards frontier of at most three
invertible B64 operations with known original inputs (NOT/NEG/INC/DEC,
ADD, SUB in either orientation, XOR). Each vector target corresponds to a
suffix program. One native prefix search (up to five lines) attempts all
such prefix targets, paying the actual backward vector work. For a fit,
the suffix is appended and equality on **all 64-bit inputs** is checked
by Z3 independently; counterexamples rebuild the shared frontier.
The search never reads the hidden specification expression as a ranking
feature. The frontier is incomplete for other tails and general DAG
search remains incomplete at a finite budget.

### Frozen B64 references (not globally shortest)

36 frozen references: three structural families, four cases per family
at each 6/7/8 reference length. All declared reference lines live, no
search-based filtering. Fixture SHA
`6ffa775d04fcbeb2154011845159bb8e0903d4a7354e9e33252f080d5eb86a22`.
Matched max 300k vector ops, 160k retained native values, 1.5 s wall per
task, same initial examples and CEGIS checker. Backwards vector operations
are counted against work. All accepted answers pass 256 independently
generated fresh input evaluations in addition to all-input Z3 proof.

| arm | proved/36 | returned 6–8 lines | total vector work | total elapsed s |
|---|---:|---:|---:|---:|
| old stage-limit native | 12 | 6 | 8,122,842 | 6.923 |
| opt-in long direct native | 13 | 7 | 8,020,602 | 6.917 |
| inverse suffix frontier + long native | 16 | 8 | 6,834,280 | 7.658 |

Inverse suffix wins four, loses one against long direct (paired).
14.8% fewer counted vector operations, but about 10.7% slower elapsed.
It solves all 12 six-line-reference tasks, one of 12 seven-line refs and
three of 12 eight-line refs, many through shorter equivalent programs.
No evidence of robust unrestricted 7/8-line superiority. Retain the
negative case, do not claim a universal wall-speed win or shortestness.
The broader native 6–8-line problem remains open.

## Actual shortest 6–8-line synthesis, explicit restricted chain grammar

`chain_synthesis.py` handles a different bounded grammar: start at one
original input and apply a sequence of the reversible known-input
operators above. Every step uses the current value and at most one
original input. This is not a general DAG with arbitrary intermediate
reuse; globally shorter DAG programs may exist.

Build complete forward BFS to floor(L/2), backward BFS to ceil(L/2),
and find the minimum-distance intersection of exact example tuples.
A shorter chain would necessarily cross these complete half-frontiers,
so the resulting minimum fitting length is a lower bound for all-input
correct chains. If Z3 proves the recovered chain on every input, the
lower bound and witness establish **shortest in the declared chain
grammar**. Budget/counterexample failure abstains.

Separate independent checker reconstructs distance-only frontiers using
independently written modular arithmetic (not the solver's path/inverse
implementation) and asserts no shorter chain fits the final examples.

36 frozen references (12 each length 6/7/8), fixture SHA
`339ebcf886eda4a88ef29d52f9f615b8fd8d73310ebdfc959d42d0291c17c079`,
no search-based task filtering. Matched max 500k vector work and 2 s
wall, native direct comparator uses full DAG vocabulary (can find a
shorter general program). Both use same initial examples and Z3 proof.
The independent shortestness audit is additional replay work, reported
separately.

- Chain specialist: **36/36 all-input proofs, 36 independent shortest
  certificates**. Minimum lengths: 3 length4, 3 length5, 14 length6,
  8 length7, 8 length8. Thus **30 genuinely require 6–8 chain steps**.
- Native long full DAG direct: 3/36 proved, 0/30 on chain-hard cases at
  the specified budget (larger grammar, not a pure chain baseline).
- Chain search: 415,020 vector operations, 8.083s total elapsed;
  native: 12,038,177 vector operations, 17.018s total. These are scoped
  algorithm/cost results, not a universal advantage or proof that
  general DAG search cannot solve them at longer budget.
- 9,216 independent fresh input checks.

## Reproduce

From repository root, writable native cache:
```sh
export PYTHONPATH=src NNPS_BUILD=/tmp/nnps-native-long
python scripts/freeze_long_programs.py
python scripts/bench_long_programs.py
python scripts/freeze_chain_programs.py
python scripts/bench_chain_programs.py
python scripts/verify_long_programs.py
python -m pytest -q src/test_long_superopt.py
```

Requires existing NumPy, GCC, optional Z3, pytest. Fixtures and receipts
are included under results/long_*_v1.json. Raw programs, counterexample
rounds, costs, formal verification outcomes and budget stops are retained.
The next step is independently shortest-certified hard unrestricted
6–8-line DAG cohorts and a better non-invertible/compositional frontier,
not more unverified studies. No broad CI or external hardware claim.
