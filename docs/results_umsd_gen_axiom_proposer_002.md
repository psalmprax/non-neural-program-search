# Results: UMSD-GEN-AXIOM-PROP-002

**Status:** completed; all preregistered finite-control outcomes passed.  
**Execution date:** 11 December 2026  
**Code commit:** `f16a2754605fb56c4d026db0bba09e56c79a6bb0`  
**Core run:** [#283](https://github.com/psalmprax/non-neural-program-search/actions/runs/48832876516)  
**Output artifact:** `umsd-gen-axiom-proposer-results-002` (artifact ID `16550126455`)  
**Input SHA-256:** `002e81d17701c51d8d5f71f332b560f18a53fdd4b1bf668f3efa0f10105f96ec`

## 1. Preregistered outcomes

Strict loading of the six-training / three-held-out table corpus succeeded. Both proposers completed their bounded search without a resource-limit stop:

| Proposer | Terms | Pair checks | Term-function evaluations | Proposals | Stop reason |
|---|---:|---:|---:|---:|---|
| `TERM_PAIR_ENUMERATOR` | 147 | 10,709 | — | 5 | Term-pair grammar exhausted |
| `TERM_FUNCTION_FINGERPRINT` | 147 | 27 | 54,243 | 5 | Term-function partition exhausted |

The two proposers returned the same five canonical identities (five common proposal IDs). Every item remained `CONJECTURE_SUPPORTED_ON_TRAIN`; nothing was promoted to an axiom or theorem.

Common proposal IDs:

- `EQ-9a006f3b58e6093c`
- `EQ-39b12730ac70840b`
- `EQ-5ecdd92957085316`
- `EQ-63fdf459ed514771`
- `EQ-a420731e256c3182` — associativity.

Neither proposer returned ordinary commutativity or the targeted squares-commute identity
`(x*x)*(y*y) = (y*y)*(x*x)`. This meets the specific v0.2 calibration objective: the added selected noncommuting-idempotent training controls prevent the v0.1 false survivor from being proposed as a training-supported identity in this bounded grammar.

## 2. Held-out evaluation

All five common proposals were refuted by the first non-associative held-out operation, `HO-002` (subtraction modulo three). The recorded counterexample assignments were:

| Proposal ID | Counterexample assignment on `HO-002` |
|---|---|
| `EQ-9a006f3b58e6093c` | `[1]` |
| `EQ-39b12730ac70840b` | `[0, 1]` |
| `EQ-5ecdd92957085316` | `[0, 1]` |
| `EQ-63fdf459ed514771` | `[1, 0]` |
| `EQ-a420731e256c3182` (associativity) | `[0, 0, 1]` |

The fixed associativity-template lookup baseline was also refuted by `HO-002`, at `[0, 0, 1]`. The held-out evaluator recorded 167 assignment checks. It stops at the first counterexample for each proposal, so its per-proposal witness is the first failing held-out example, not a complete list of all failures.

The Core regression tests independently evaluate associativity on positive held-outs before checking the negative one: it passes `HO-001` (cyclic group of order three) and `HO-003` (the four-element transformation monoid (T_2)), and fails on `HO-002`. For `HO-003`, the idempotents are the two constant maps and the identity (indices 0, 1 and 3); the swap map (index 2) is an involution, not an idempotent. Two of those idempotents do not commute.

The held-out tables were excluded from proposal generation. The regression suite's held-out-mutation check confirmed that altering only held-out tables does not change proposal IDs.

## 3. Current-head CI

On the corrected commit `f16a2754605fb56c4d026db0bba09e56c79a6bb0`:

| Workflow | Run | Result |
|---|---:|---|
| Core engine tests | #283 | Passed: 547 passed, 9 skipped |
| UMSD Lean formal verification | #55 | Passed |
| Scientific search / QPhase | #342 | Passed |

Core also passed both v0.1 and v0.2 proposer executions, exact categorical QEC, all SCIENTIA-X benchmark steps, and earlier study code.

The first v0.2 CI attempt exposed an error in a test assertion that incorrectly treated the non-idempotent swap map of (T_2) as idempotent. The fixture table itself was correct. The assertion was corrected to check the exact idempotent set `[0, 1, 3]`; the full corrected-head test suite then passed.

## 4. Interpretation

This is a successful, preregistered finite-control result against the specific v0.1 false survivor. It shows that the added selected training tables block that identity within the tested grammar and evidence split. It also shows that the returned associativity conjecture is supported by the training tables and positive held-outs, but falsified by the declared subtraction counterexample.

It does **not** prove associativity for arbitrary operations, prove any of the five conjectures, synthesize a minimal axiom package, establish consistency or logical independence, or demonstrate novelty. The proposer algorithms remain bounded equation-hypothesis generators over one binary operation at maximum term depth two. Their agreement is algorithmic because they share the same grammar and training evidence. This is not a blind discovery benchmark or independent mathematical review.
