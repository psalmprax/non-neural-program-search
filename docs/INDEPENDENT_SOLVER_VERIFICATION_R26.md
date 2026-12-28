# Independent solver verification before R26 expansion

The reviewed SCIENTIA-X stage is `5b9abef129d5c23a7486e297bc234e1f56e746d7`, tree `956d97ee6340c1cce65d5e3e52c7cadfbb447ede`. This is a separate verification layer. It does not change the proposal/search policy or retroactively promote experiments.

## What was independently checked

The new checker does not import the native proposer, its original Z3 evaluator, or its Python interpreter. Bitwuzla uses direct word-vector primitives. cvc5 uses separately written structural encodings (extract/concat for fixed shifts, six-bit extraction and extension for register shifts, distinct arithmetic identities and Boolean-to-word construction). Both use the declared 64-bit machine-word ABI. A third, separate integer evaluator validates every SAT counterexample; all 34 opcodes were anchored against 32 boundary/random vectors per backend, and the independent integer evaluator matched the real native C interpreter on all 1,088 vector evaluations. Agreement between engines is not, on its own, proof of specification correctness; the independently written encodings still share the documented DSL.

Every admitted artifact in these selected frozen ledgers was replayed, not only successful-looking samples:

| Cohort | Admitted artifact rows | Bitwuzla all-input equality | cvc5 all-input equality | Original Z3 comparison |
|---|---:|---:|---:|---:|
| Long program references | 41 | 41 | 41 | 41 |
| Known-input chain references | 39 | 39 | 39 | 39 |
| Study 34 registered test, archived planted target | 120 | 120 | 120 | 120 |
| Study 34 development, archived planted target | 80 | 80 | 80 | 80 |
| Total | **280** | **280** | **280** | **280** |

The 67 long-program nonproved arms and 33 chain nonproved arms were excluded as explicit abstentions, not counted as failures of valid certificates or promoted. Duplicate accepted rows across arms are counted as row occurrences, not claimed to be independent discoveries.

**Preserving UNKNOWN:** at the initial 3s cap, the raw solver dispositions were Bitwuzla 280 UNSAT, cvc5 276 UNSAT + 4 UNKNOWN, Z3 276 UNSAT + 4 UNKNOWN. Twelve-second direct retries did not clear the eight backend-specific UNKNOWNs. Three cvc5 chain cases differ only by commutative operand order; separately proven commutativity lemmas and identical normalized queries resolve them. The other four artifact pairs admit proof by common-subexpression abstraction: replace exactly identical subtrees on both sides by fresh unconstrained 64-bit words. UNSAT in this stronger independent-input domain implies equality after substituting the original common expressions. All four abstract pairs were UNSAT in all three backends under 3s. This resolves the remaining cvc5 and Z3 dispositions without relabeling timeouts as direct proofs. An abstract SAT result would not itself be an original counterexample.

For each of 280 pairs, a NOT-output mutation provided a guaranteed non-equivalent control. All 840 solver-query occurrences returned SAT, and every returned input was checked with the independent modular-integer semantics. Positive/negative outcomes and witnesses are in the compressed ledger.

### Reconstructed Study 34 specification

The Study 34 archive contains seed, task identity, planted program, length and specification operation count, but not the historical C expression bytes. All three archived cohorts report zero generation exclusions. The exact current source generator was deterministically replayed with that zero-skip rule, excluding the timing-dependent original Z3 filter; every archived task ID/input count/target/length/operation count matched. The generated unsigned C expressions were parsed with a whitelist AST, never executed, and encoded independently.

- Bitwuzla: 100/100 direct UNSAT checks of planted target vs reconstructed full MBA expression.
- cvc5: 96/100 direct UNSAT, 4 UNKNOWN; the four were resolved by independently checking the initial target expression, every one of ten actual local rewrite identities with independent operand words, and the exact reconstruction of each rewrite context and final C syntax.
- Combining these results with the archived-candidate-to-target proofs yields the corresponding transitive all-input verification of all 200 Study 34 outputs against the reconstructed expressions. Historical exact expression bytes cannot be asserted without old hashes. A replay of the current original generator with its timeout gate produced a different skip count, which is why the archived zero-skip construction was used instead.

## Quantum diagonal phase archive

Independently replayed the actual 45 committed R5 chosen/baseline pairs plus the CLI chosen/baseline pair: **92/92 circuits**, **4,528 exact basis actions**, including restored basis labels and exact Z8 global phase. This finite exact enumeration establishes mathematical equality on the whole Hilbert basis for this restricted P8/CX/CZ/CCZ language. The two independent encoders also returned 184/184 UNSAT miters (Bitwuzla bit-vector basis and table lookup; cvc5 separate Boolean wire state and per-assignment assertions). Adding one to the global phase yielded 184/184 SAT results with independently checked concrete basis witnesses. This validates archived diagonal circuits, not arbitrary superpositions through H-based circuits, noisy hardware, or resource optimality.

## Reproduce

Optional audit-only dependencies are version-pinned; they are not added to normal proposal/runtime requirements.

```bash
python -m pip install -r requirements-independent-verification.txt
export PYTHONPATH=src
python scripts/replay_independent_bv.py /tmp/bv.json --timeout-ms 3000
python scripts/replay_independent_bv_retries.py /tmp/bv.json /tmp/bv-retry.json --timeout-ms 12000
python scripts/replay_independent_bv_cutpoints.py /tmp/bv.json /tmp/bv-cutpoints.json
python scripts/replay_independent_mba.py /tmp/mba.json
python scripts/replay_independent_mba_composition.py /tmp/mba.json /tmp/mba-composition.json
python scripts/replay_independent_phase.py /tmp/phase.json
NNPS_BUILD=/tmp/scientia-r26-native python -m pytest -q tests/test_independent_solver_verification.py tests/test_quantum_phase_synthesis.py src/test_long_superopt.py src/test_mba_tasks.py
```

Time-sensitive UNKNOWN counts can vary on other hosts. First-pass receipts pin each source fixture and program hash, and follow-up receipts bind the precise first-pass bytes. Full output and counterexamples retain both raw and compressed SHA-256 values in [summary.json](evidence/independent-solver-verification-r26/summary.json). The two encodings are solver-based decisions, not separately checkable Alethe/DRAT proof certificates. We did not independently verify every historical SCIENTIA-X artifact, arbitrary program shortestness, all mathematical DSLs, or every general quantum circuit. Neither solver nor this report can confer an official score or full hardware validation.
