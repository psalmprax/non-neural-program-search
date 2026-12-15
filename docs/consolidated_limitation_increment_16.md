# Consolidated remediation increment 16 — verified direct DAG power lowering

Published predecessor `1bc92f876fa9e7dfb4cd4da41f6664a1f82afaae`; prepared last-use release parent `17a821a3a837f0fd449d251743e288d4e1305b14`. PR #43 targets stage. No additional branch or stage merge.

## Implementation and scope

The compiler previously lowered powers through successive multiplication, missing shorter exact binary addition chains for isolated powers four through six. Introduce optional power_strategy='binary' in compile_dag, while retaining the existing linear default and its program pins/receipts. All emitted instructions pass the existing hash-consing and work charges; zero powers retain their existing handling. Add search='dag_portfolio' to RDTE synthesis: retain the existing grouped factor, separable and fixed-order Horner candidates, and compare linear and binary lowering of each and of the expanded residual itself. The linear baseline remains eligible in the new mode, so a successful selected executable cannot have greater arithmetic cost than that baseline. Every compiled variant must pass primary exact verification under the same shared work budget; when independent=True, both reported executable programs also pass the selected independent grid mode. The original counterexample remains intact, and selected proof records remain replayable. Existing modes, default behavior and canonical program schemas are unchanged. The new mode reports its selected power strategy. Search is bounded, can abstain, and does not establish a globally optimal addition-chain DAG or minimize measured runtime. Duplicate compiled programs are still replayed, and larger candidate portfolios can consume more work; future verified deduplication and demand-aware shared addition-chain selection remain open.

## Actual local validation

Isolated the exact prepared-parent production subset from concurrent unrelated local changes. Eight production module hashes matched the prepared parent; its existing 54 tests passed (0.82 s). Four new regressions failed before implementation (missing APIs), then the combined suite passed 58/58 (1.13 s). Controls cover powers 0–6 as sparse leaves and explicit power ASTs (14 primary plus independent identities), all 63 nonempty subsets of powers 1–6 with signed rational coefficients, deterministic replay, shared budget abstention, original counterexample retention, rejection of a deliberately wrong binary compiler, and persistence-compatible grid proof nodes. Compilation and tracked diff whitespace checks passed. Exact tested source blobs e7ee7a8d1da383fb449d562032f13e052ebdc755 and c2145ae6da029c5e8ce88292ac7c3e152249b6a7, and test blob 87b557898cd80c55fd8e5b0c59f810dec5b91836, match GitHub uploads. New tests explicitly included in Discovery CI. Full installed package and exact-head CI still required.

## Matched constructed comparison

Across all 63 nonempty subsets of univariate powers 1–6, coefficient 1 for odd powers and -2/3 for even powers, with mandatory independent degree-grid verification and max_ops=100000 per synthesis:

| Metric | Existing portfolio | Direct DAG portfolio |
|---|---:|---:|
| Compressed repairs | 47 | 55 |
| Exact no-gain results | 13 | 8 |
| No shared factor | 3 | 0 |
| Cases with comparable verified selected cost | 60 | 60 |
| Summed selected arithmetic cost on matched cases | 397 | 380 |
| Summed metered synthesis/verification work on matched cases | 39770 | 49718 |

On matched cases 15 selected costs improved, 45 tied and none worsened. Expanded linear cost over all 63 cases is 483; selected direct-portfolio cost is 385. Binary was selected in 16 cases, linear in 47. For the separate monomial x^6 fixture with coefficient 1 and independent auto verification, linear cost 5 falls to binary cost 3, total metered synthesis work 254; the former factor-only mode abstained with NO_SHARED_FACTOR. These are constructed exact finite grammar tests, not representative scientific workloads, equal realized acquisition cost or runtime/physical resource comparisons. Search costs increase on the matched aggregate by about 25.0%, while selected arithmetic cost falls by about 4.3%. Retain the negative trade-off and opt-in policy; do not promote the broader search as a universal improvement.

## Remaining closure

Advances a bounded slice of RME1-06 and RDTE V.2, not globally optimal shared addition chains, arbitrary reusable operator learning or all direct DAG cost optimization. The broader matrix of 85 open acceptance items remains active, including incremental mathematical proof audit, authority integration, migration, generalized proof grammar, OS containment, governed resource accounting, generalized optimization, native/engineering refactors, tensor/attention integration, cross-engine experiment controller and independent comparative evaluation. No parent acceptance checkbox closed; stage unchanged. CI, independent deployment infrastructure and independent review remain separate blockers. Preserve active predecessor CI and attach both prepared commits together only after predecessor full CI passes or an actual failure requires remediation.
