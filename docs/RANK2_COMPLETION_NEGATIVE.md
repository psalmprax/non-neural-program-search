# Development negative control: coupled linear rank-two completion

This is a synthetic mathematical experiment, not a held-out science result.
The fixed data recipe uses seed `2026121637` and 26 rational 4×4 matrix
cases: 18 seeded masks (3–5 hidden cells), four ambiguous masks (whole
last row hidden), and four contradictions. The factors are integer-valued;
the recovery algorithms receive only the exposed entries and rank ≤2
assumption, never the missing truth. The harness independently compares
every returned value against planted entries, verifies rank on completed
matrices, exhibits two rank-2 completions for ambiguous controls, and
checks the contradictions contain a fully observed nonzero 3×3 minor.

Candidate: re-substitute recovered values into the exact vanishing 3×3
minors, then row-reduce the coupled equations which are currently linear.
Each claimed scalar deduction is checked as an explicit linear combination
of the original current minor equations. Baselines: iterated single-variable
minor closure and global exact SymPy lexicographic Gröbner reduction. Global
reduction only reports a value when it reduces to a rational constant;
abstention is not an impossibility or ambiguity certificate.

| Method | Complete / 18 masked | Partial entries recovered (including completed cases) | Ambiguity abstentions / 4 | Contradictions / 4 | Median masked CPU |
|---|---:|---:|---:|---:|---:|
| Single-variable minors | 6 | 30 | 4 | 4 | 6.62 ms |
| Coupled linear candidate | 6 | 30 | 4 | 4 | 9.73 ms |
| Exact global Gröbner | 6 | 30 | 4 | 4 | 3.54 ms |

There was no casewise recovery advantage for coupled elimination. Its extra
work resulted in higher measured CPU in this run. Timing includes building
the determinant equations and solving, with three rotated measurements per
case; excludes generator and final truth/rank checks. Work proxies in the
receipts are method-specific and **must not** be compared as equal work.
These small, low-degree matrices do not establish limits on larger tensors,
noisy measurements, or global low-rank completion. No sealed observations
were accessed; no SCIENTIA-X execution default is altered.

Run with SymPy 1.14.0: `python scripts/bench_rank2_completion_negative.py`.
[Raw receipts](rank2-completion-negative.jsonl).

## Next harder falsifier: adaptive rank discrimination

Freeze fresh public synthetic partial matrices independently of solver
development, including matched rank-2/rank-3 pairs with identical initial
observations and separately certified permanently ambiguous pairs. Hide
candidate measurement outcomes until chosen. Compare deterministic
certificate-guided cell selection against random and maximum exact
information gain over enumerated rational candidate worlds, with exhaustive
optimal query trees as a small-instance oracle. Before unblinding, require
zero false rank claims, explicit ambiguity witnesses where applicable, and
a reduction in total paid measurements or CPU against the strongest method
without sacrificing independently verified discrimination. A tie or loss is
negative evidence, not novelty.
