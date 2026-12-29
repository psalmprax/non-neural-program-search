# SCIENTIA-X R29 — verified recursive B64 minimization

This optional research entry point implements **discover → independently verify →
strictly retain → refeed**, with no changes to the frozen accepted corpus, the
default proposer, the existing solver encoders or R28's exact bounded audit.

## Reproduce

From the repository root in Python 3.12:

```sh
python -m pip install bitwuzla==0.11.1 cvc5==1.5.0 pytest
python scripts/recursive_b64_improvement.py /tmp/r29-receipt.json.gz
python -m pytest -q tests/test_recursive_b64_improvement.py \
    tests/test_b64_minimality_audit.py tests/test_independent_solver_verification.py
```

The machine-readable compressed receipt
[`docs/evidence/recursive-b64-r29/receipt.json.gz`](evidence/recursive-b64-r29/receipt.json.gz)
binds the seven original corpus fixtures/receipts, R28 receipt, exact implementation
and independent solver versions by digest. It contains each initial, intermediate and
final program, cost, candidate disposition, counterexample, and stopping reason.

## Matched frozen corpus

The baseline is R28's 33 independently verified shorter alternatives where present,
and the archived admitted candidate elsewhere. Grouping by reference, original
candidate and incumbent retains equal original occurrence weight; this is **189**
distinct groups over **280** original admitted occurrences. No R28 gain is counted
twice. The pre-R28 occurrence total was 823 instructions.

| Frozen corpus | Occurrences | R28 incumbent | R29 final | Improved occurrences |
|---|---:|---:|---:|---:|
| study34/test | 120 | 183 | 174 | 5 |
| study34/dev_seed1 | 40 | 86 | 83 | 2 |
| study34/dev_seed2 | 40 | 64 | 62 | 2 |
| long_programs | 41 | 195 | 185 | 8 |
| long_chain | 39 | 243 | 243 | 0 |
| **Total** | **280** | **771** | **747** | **17** |

Distinct-group cost: 610 → 590; 14 distinct groups improved. The 24
occurrence-weighted additional instruction savings are **3.11%** over the frozen
R28 incumbent (823 → 747 cumulatively). Sixteen accepted transitions include two
real archived programs improved through two consecutive rounds (5 → 4 → 3 and
6 → 5 → 3). The separate planted fixture is not counted in these results.

## Admission and stopping rules

Discover strictly shorter neighbors by dead-register elimination and common
subexpression sharing, aliases, single-op replacements over prior registers, and
exhaustive 0–2-op replacements over existing inputs or internal DAG cuts of at
most three leaves. Account for the last-register output ABI; copy a nonfinal input
explicitly where necessary. A finite discovery signature is a filter, not evidence
of equivalence. A separate fixed-seed 72-vector challenge rejects mismatching
whole-program proposals. Every surviving admission requires independent Bitwuzla
0.11.1 and cvc5 1.5.0 UNSAT against **both** the immediately retained predecessor
and original archived reference, plus SAT with independently evaluated concrete
counterexamples against a deliberately output-complemented mutant. A solver
timeout, disagreement or negative-control failure rejects the change.

Retain only strict integer instruction-count improvements; a finite descent ends
when every remaining strict proposal is rejected. All 189 groups reached that
declared neighborhood plateau; 1,596 strict proposals rejected by the separate
concrete challenge, 16 admitted, no unresolved solver collisions in this run.

The regression independently rebuilds archived identities, rechecks every
accepted transition, replays all concrete conflict witnesses, and re-enumerates
every final frontier. It also checks dead-register/last-output semantics and
explicit timeout fail-closed behavior.

## Limits

This is bounded local optimization, not universal shortestness or a proof that
no better arbitrary program exists. The long-chain panel was unchanged.
No runtime, storage, energy, proof latency or out-of-DSL performance claim is
made from static instruction count. R28 already supplied whole-program exact
shortestness for its bounded grammar; R29 uses a different, wider local
neighborhood and does not replace that audit. Unchanged incumbents are retained,
not independently reproved by this new run; historical proof receipts remain
intact. R29 remains opt-in research, and the original accepted artifacts are
not silently rewritten.
