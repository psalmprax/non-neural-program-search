# SCIENTIA-X R28 — review remediation and bounded shortest-program audit

The reviewed stage is `3ef11fe69d2fc06a879e830d742b958bfd55c5df`. R26/R27 frozen receipts, proof objects and historical metrics are unchanged. This work adds a reproducible corrective audit, not a promotion of new search results into a historical benchmark.

## Transparent accounting

The independent artifact enumerator checks source-receipt hashes and row alignment. A pair's identity is its complete validated 64-bit instruction sequence and declared number of inputs, with exact opcode and operand indices: no semantic equivalence, alpha renaming, commutative normalization or output behavior is used to collapse pairs.

| Metric | Count |
|---|---:|
| R27 proof occurrences across all three panels (historical) | 420 |
| Distinct raw proof objects in R27 content-addressed index | 170 |
| B64 admitted occurrences within R27 | 280 |
| Identical reference/candidate B64 occurrences | 66 |
| Nonidentical B64 occurrences | 214 |
| Distinct nonidentical B64 pairs (ordered or unordered) | 148 |
| Repeated nonidentical pair occurrences | 66 |

A syntactically distinct pair is not necessarily a distinct mathematical discovery. The 92 diagonal-circuit and 48 additional MBA proof occurrences are a separate part of the 420 and are not included in the B64 dedup counts. No previously reported proof is withdrawn solely because of duplicate rows, and excluded nonproved arms remain excluded.

## Bounded exact shortestness and independently proved shorter replacements

The audit considers **every** distinct nonidentical accepted pair in the frozen 280-occurrence B64 panel having at most two inputs and at most three candidate instructions, using the existing 34-opcode ABI and last-register output (empty program returns the last input). It includes repeated operands, all ordered operands, dead lines, and the zero-line program. It is not a bound for unrestricted synthesis, alternative instruction sets, or larger candidates.

For fixed input count `n`, each next instruction has `21 n + 13 n²` syntactic choices over the current register set. The exact enumeration includes 1/34/3,196 programs of length 0/1/2 for one input, and 1/94/16,920 for two inputs. The independent modular-integer evaluator computes 39 or 249 witness vectors respectively, including 64-bit wraparound and edge values. A shorter program with a different signature has a concrete distinguishing input; hence it cannot be equivalent on *all* 64-bit inputs. Matching signatures do **not** prove equivalence. Independent Bitwuzla and cvc5 exact checks verify reference/candidate equivalence, and resolve shorter matching signatures before any claim. A disagreement is rejected, and an unresolved collision cannot justify a lower bound. The deliberate nonminimal identity and inequivalent NOT controls are independently checked in both solvers.

| Metric | Result |
|---|---:|
| Distinct pairs eligible for bounded proof | 92 / 148 |
| Existing candidate proved shortest in declared grammar | 59 |
| Strictly shorter equivalent replacement independently proven | 33 |
| Of those 33, replacement itself proved shortest | 33 |
| Larger original pairs not addressed | 56 |
| Exact sum of instruction reductions across 33 pairs | 42 |
| Accepted occurrence rows represented by the 33 replacements | 42 |
| Exact sum of occurrence-weighted instruction reductions | 52 |

Every shorter program for each of the 59 existing minimal candidates differs on the concrete panel. All 33 first matching shorter witnesses were proved equivalent by both solvers; all programs of an even shorter length were ruled out by the concrete panel. These are exact bounded length results rather than sampled proof claims. E.g. for some archived doubled-input expressions the audit discovers the single instruction `SHL1(x0)` rather than a two-instruction equivalent. The archived candidates themselves are not rewritten; the new receipt binds each alternative to the exact reference/candidate hashes and admitted occurrence keys. The results disclose both existing nonminimal candidates and demonstrable replacements, not a claim that the original searcher always found shortest programs.

## Confirmed test-state defect

`src/test_run24.py::test_benchmark_interpreter` formerly changed the historical DeepCoder benchmark mode for the entire process and did not restore it: direct before/after reproduction changed `(BENCH, CAP)` from `(False,10000)` to `(True,50)` and the unchanged-state assertion failed. It now executes the exact same historical benchmark checks in a fresh child process and asserts that the parent's mode, bound and TAKE/DROP entries remain unchanged. No production semantics are changed. The external review did not identify its reported failing test, so this is a confirmed independently reproduced state leak, not identification of that exact external failing test.

Validation: affected isolation/DeepCoder/Study23 panel 11 passed; B64 audit and independent solver tests 30 passed; the direct before/after test passed after the repair. A broad non-isolated pytest run was started but stopped: the sandbox's fork worker restrictions and additional optional dependencies prevented a clean broad result. No full-suite or hosted CI pass is asserted.

## Reproduction

```sh
python -m pip install -r requirements-independent-verification.txt
PYTHONPATH=src python scripts/audit_b64_minimality.py /tmp/b64-review.json
PYTHONPATH=src python -m pytest -q tests/test_b64_minimality_audit.py tests/test_independent_solver_verification.py
PYTHONPATH=src python -m pytest -q src/test_deepcoder_benchmark.py src/test_run24.py src/test_study23.py
```

[Compressed exact audit receipt](evidence/b64-review-r28/audit.json.gz) includes solver versions/time budget, hashes of input receipts and checker, occurrence identities, exact alternatives, exact bounded proof dispositions, and witness-panel hashes. Re-run the audit to independently regenerate all counts and signatures. The original R27 proof-object index is referenced but no claim is made to have freshly replayed its 420 DRAT proofs in this audit. Newly tested exact solver equality is not an external DRAT certificate for each new replacement.
