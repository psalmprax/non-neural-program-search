# ODE-X active representation-envelope acquisition — development 011

## Prior gate and impossibility result

The rank-sensitivity implementation of 010B passed all four regression methods, resource-limited worker and artifact publication in AXIOM-X CI #130 (https://github.com/psalmprax/non-neural-program-search/actions/runs/48933116731), commit 7493fece64d321a15da95f59adb562e8a0f7c3a5. All 107 reserved entries abstained under rank <=3. Retain the negative coverage result.

There is a general obstruction, not just a fixture deficiency. If M has rank <=2 over GF(2), then M+e_i e_j^T has rank <=3 by subadditivity. Both agree on every other cell and disagree at (i,j). Therefore, under rank <=3, *no unobserved cell of any true rank <=2 matrix is identifiable even given every other cell*. This rules out solving the previous coverage limitation by additional entry measurements alone. The result is conditional on the stated observation model, not a general impossibility for experiments that measure global invariants. Test every 4x4 binary matrix against an independent rank implementation and all single-cell flips of matrices with rank <=2.

## Prechecked experiment

The new lab asks whether active measurements can nevertheless recover useful predictions when a rank-three structure is present and the rank class is uncertain. Use all 4x4 binary completions of eight observed source entries under rank <=3, with five separate query cells and three permanently reserved cells. Enumerate completions exactly, with exact rank labels 0,1,2,3. There is no assumed prior probability on rank classes; counts of subspaces are not probabilities. Constructed positive cases selected by an independent feasibility precheck have zero initially forced reserved cells, and respectively one, two, three forced reserved cells after all five queries. Include a repeated-row rank <=2 case, zero matrix and rank-four identity as negative controls. These are deliberately selected public fixtures, not independently sampled or frozen families. Every method receives identical source, query and target indices; none receives reserved values. Simulator reveals a requested query cell only; no refit or rescue on evaluation.

Six arms: no acquisition; fixed canonical informative queries; entropy (maximize binary partition balance under uniform completion weighting); rank disagreement (minimize worst surviving rank-class count, tie by balance); target disagreement (maximize worst immediate reserved consensus count then minimize worst rank-class count, tie by balance); exact adaptive planner (maximize worst terminal reserved consensus then minimize surviving rank classes over remaining query budget, allowing stop). Exact planning is a conventional finite decision tree control; it is not an expected-utility optimum for the particular generating matrix. All observations cost one synthetic unit; budgets zero, three and five. Stop if all reserved predictions are forced or no informative permitted query remains. On planner exhaustion abstain rather than publish an incomplete result. A unique rank label does not certify the physical or scientific applicability of a rank ceiling. A true rank-four matrix can agree with a rank-three completion on all accessible evidence, so wrong conditional predictions outside the envelope remain possible.

## Verification and resource contract

Independent rank via generated row-span cardinality; independent completion enumerates all 65,536 matrices, checks source constraints, then replays acquired observations. Verify survivor counts, rank labels, conditional consensus, query accounting, disjoint reserved partition and report hashes. Independent audit is implementation-level, not an external evidence authority. No promotion or governance changes. Use 108 isolated worker sessions (six cases, six arms, three budgets), with 2 GiB virtual address-space limit, 20 s CPU limit, 30 s wall timeout and 100,000 logical planner operations. Logical cap is on planning, not candidate enumeration or verification; process caps cover the worker. Measure learner and audit-inclusive CPU and executable VmHWM. No physical measurement expense or energy estimates.

## Decision criteria

Require rank implementation agreement and rank-one obstruction check, positive feasibility precheck, no wrong in-envelope predictions, no forced low-rank reserved bits, preservation of every ambiguity, and independent replay and resource checks. Report out-of-envelope predictions separately. Compare the rank and target heuristics with exact planning and fixed/entropy controls; do not claim a unique representation if the same version space is used. Retain any negative performance result. The next limitation is not resolved by wider rank enumeration: acquiring a scientifically justified applicability assumption requires distinct evidence about the mechanism, such as a certified invariant or controlled global intervention, not just entries. Any such evidence must be separately authenticated and its scope checked. Stage 3–7 remain gated. Public cases and synthetic costs do not establish independent validation, calibrated model uncertainty or originality.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_active_envelope.py' -v
python -m scientia_x.axiom_active_envelope_benchmark
```
