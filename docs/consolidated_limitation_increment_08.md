# Consolidated remediation increment 08 — exact signed-alias degree refinement

Published predecessor `4b1a7a32ec2f8e814a614bbca08e71764301a2db`, PR #43 targets stage. No new branch or stage merge.

## Implementation and mathematical scope

The previous independent verifier rejected an identity if the syntactic output degree exceeded its per-axis cap of twelve, even for an exactly cancelled high-degree subexpression. During topologically ordered validation, retain a signed reference to an existing base instruction or an exact zero marker. Negation reverses the sign, adding zero preserves the other alias, adding opposite signs of the same base gives zero, and multiplication by exact zero gives zero. Otherwise retain the original instruction as its own base. By induction on the topological order, these aliases represent exact polynomial equalities over Q. Use the resulting sound degree bounds and support envelopes for interpolation. This is limited structural cancellation, not general coefficient cancellation, arbitrary symbolic simplification or global optimizer completeness.

The original executable instruction list, its canonical commitment, arithmetic operation count, exact rational evaluator, per-point intermediate bit checks and work cap remain in force. No original operation is skipped in grid evaluation. As before, sampled-point intermediate checks are not a proof of resource safety at every possible input. The added linear validation bookkeeping is outside the evaluation-work proxy; support planning still uses its existing meter. The existing per-axis degree cap applies to refined output degree, not all intermediate degrees. The default verification mode and RDTE caller routing are unchanged. More complex cancellations still abstain.

## Actual local regression evidence

Verified local baseline source and test Git blob hashes against the exact published head: 167b08a3aa74f31aa35623d3ac8aa2153d24e9cf and 08136bf15d4098a97aefd5e79d47def8e936bbb6. Ran the expanded suite before changes: 2 failed, 13 passed in 0.22 s. After implementation: 15 passed in 0.16 s. New controls:
- x + x^16 - x^16: previously UNRESOLVED; now exact proof in all three grid modes with two points and original seven arithmetic operations. Altered target is a counterexample; negation of the wrong subtree remains unresolved.
- Nested signed aliases and zero multiplication recover the same low-degree proof with original ten arithmetic operations; a nonzero multiplier is not treated as zero.
- Repeated squaring of constant two creates an intermediate above the 4096-bit cap; even though the final value cancels to zero, all three modes continue to refuse it at the sampled point. This safety control passed both before and after the change.

Compilation and git diff --check passed. Tested source blob bebb78054c43302ea410b8a554b78e2a227ca429 and test blob 87a755c514080648089c0e5689a3e2675d132469 match the uploaded GitHub blobs. Only the exact standalone verifier and its tests were executed locally; no full installed-package or research-suite validation claimed. Existing explicit Discovery test file covers new tests. No timing improvement claim from pytest run duration.

## Remaining closure

The consolidated workstream matrix remains open (17 checked, 85 open acceptance items). No new parent gate closed. Broader algebraic synthesis/cancellation, automatic mode integration into RDTE callers, mandatory authenticated authority/durable recovery, OS containment and aggregate resource enforcement, governed overhead, generalized joint optimization, engineering/native refactoring, tensor/attention integration and original research stages 3–7 remain unfinished. Independent infrastructure, CI and independent scientific/security review are separate blockers. Preserve active predecessor CI and attach this candidate only when all six workflows pass (or an actual failure requires remediation).
