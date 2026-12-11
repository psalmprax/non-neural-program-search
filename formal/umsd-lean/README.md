# UMSD Lean verification

This project is an independent proof layer for the exact synthetic controls in
`UMSD-FROZEN-XDOMAIN-001`.

## Scope

- POS-001: rational logistic coordinate identity, exact interval mapping and SI scale.
- POS-002: rational two-state scale/permutation conjugacy, explicit inverse and box mapping.
- NEG-DYN-001: a concrete rational counterexample to the altered vector field.
- NEG-DOMAIN-001: a concrete witness separating the tightened target interval.
- Semantic checks: exact equality/inequality of caller-supplied kind and assumption declarations.
- Fail-closed aggregation: missing proof obligations abstain; any disproved obligation rejects.

## Run

With Lean 4.19.0 and Lake installed:

```sh
cd formal/umsd-lean
lake update
lake exe cache get
lake build
```

The CI workflow runs the same Lake build.

## Assurance boundary

Lean checks the propositions formalized here using its kernel. The source fixture
JSON is not yet parsed by Lean: the theorem statements currently encode the
fixture's rational constants directly. A later integration step must add a
strict JSON-to-Lean certificate pipeline and bind the proved terms to a digest
of the canonical fixture file. Until that is done, these proofs are independent
mathematical checks of the transcribed controls, not proof that arbitrary JSON
input has been verified.

Lean also cannot establish that the POS-001 fixed-capacity occupancy
interpretation is scientifically appropriate. It proves consequences of the
declared model and assumptions, not the truth of those declarations.
