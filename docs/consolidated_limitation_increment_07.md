# Consolidated remediation increment 07 — budget-preserving automatic grid selection

Published predecessor `c26ddb16fbe907c7b5ed9f23bd3d02c0d29c9d41`; prepared RME II parent `d85ae077ed5400bd3e42767d3517f25a98839a2b`. Retain both increments on the single PR #43 feature branch without interrupting predecessor CI.

## Implementation and limits

The explicit support-aware planner could consume a work budget that would otherwise admit a complete degree-grid evaluation. Add opt-in grid_mode='auto'. When the original degree evaluation fits, reserve its full metered work and constrain speculative planning to the smaller of remaining slack and one-eighth of the original evaluation work. If the planning budget is zero, skip planning. If planning exhausts its cap or the box limit, fall back to the full degree grid whenever that baseline fits. Prefer streaming degree evaluation on equal evaluation cost. Use the complete support grid when it reduces evaluation work and fits the overall cap. If the degree grid does not fit, allow support planning under the original declared budget; exhaustion remains unresolved. Report selected_grid, planning_work and support_fallback. No incomplete grid becomes a proof. Existing explicit degree/support behavior and default degree mode remain unchanged.

This is automatic selection within the optional mode, not automatic promotion into all RDTE callers. The one-eighth overhead limit is a conservative development policy, not an optimized threshold; it bounds only metered speculative work, not wall time, memory, or bit operations. Some dense cases still incur overhead. Broader grammar and cancellation handling remain outside this repair.

## Actual local evidence

Exact predecessor checker and test blobs matched a294512423ca9083422385624b569a57c8de1047 and c7a4f3a8468eb793dab1c4624b0ed189a696a0f1. Three initial new tests failed on predecessor because auto mode was absent; the eight existing tests passed. Final twelve focused tests pass (0.17 s), including exact-budget preservation, sparse proof under reduced budget, planning and box-limit fallback, and 48 additional seeded rational identities with altered-target counterexamples. Python compilation and git diff --check passed. Exact locally tested source/test blobs match 167b08a3aa74f31aa35623d3ac8aa2153d24e9cf and 08136bf15d4098a97aefd5e79d47def8e936bbb6. Only the standalone verifier source subset was tested locally; no full installed-package validation claimed.

Matched development comparison, 48 fixtures (12 per dimension 1–4), degree at most three and at most five rational terms, seed 661:

| Metric | Degree | Auto |
|---|---:|---:|
| Successful proofs | 48 | 48 |
| Total metered work | 26087 | 22291 |
| Planning work | 0 | 2680 |

Auto selected support in 13 fixtures, all improved in metered work. It selected degree in 35, all incurred some additional planning work. Overall metered reduction 14.55%; this does not establish a general runtime gain. Sparse sixth-power fixture retains proof with 25 evaluation points under cap 5000. Preserve negative results and keep default unchanged. Existing explicit Discovery test file covers new tests.

## Remaining closure

The previous comprehensive closure matrix and parent gates remain open (17 checked, 85 open); no overall completion percentage or independent acceptance claim. This closes only the missing optional automatic selection slice and its baseline-budget preservation contract. Broader RDTE integration, RME authority/durable recovery, OS containment, aggregate resource enforcement, governed overhead, native refactoring, tensor and attention integration, generalized optimization and matched scientific comparisons remain implementation/research work. Independent authority infrastructure and independent review remain separate blockers. Stage unchanged under owner condition. Publish only after predecessor full CI passes or a confirmed failure requires a repair.
