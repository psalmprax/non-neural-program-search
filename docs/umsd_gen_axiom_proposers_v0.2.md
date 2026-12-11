# UMSD-GEN-001 bounded symbolic axiom proposers v0.2

**Status:** completed on 11 December 2026; preregistered finite-control results and current-head CI are recorded in [the v0.2 results report](results_umsd_gen_axiom_proposer_002.md).  
**Protocol:** [UMSD-GEN-AXIOM-PROP-002](prereg_umsd_gen_axiom_proposer_002.md)  
**Implementation:** unchanged v0.1 proposer algorithms in `src/umsd/axiom_proposers.py`.

## Purpose

Version 0.2 does not introduce a new proposer algorithm. It strengthens the finite evidence design after v0.1's post-hoc squares-commute counterexample. The training sample now includes left-zero, right-zero, rectangular-band and null semigroups alongside cyclic and non-abelian group controls. The held-out sample includes a cyclic group, a non-associative subtraction operation and the full transformation monoid on two points.

This is a known-control calibration. The machine-readable observation fixture uses neutral IDs; the descriptive algebra names and expected roles are recorded in the preregistration, not passed as proposer labels.

## Frozen input

`src/fixtures/umsd_gen_axiom_observations_v2.json`

- Training: six finite binary algebras (`TR-001` through `TR-006`).
- Held out: three finite binary algebras (`HO-001` through `HO-003`).
- The schema is the existing strict `UMSD-GEN-OBSERVATIONS` v1.0.0 observation format.

The expanded training set contains noncommuting idempotents. In particular, the left-zero and rectangular-band tables refute the v0.1 squares-commute survivor directly on training data. The transformation monoid (T_2) is a positive associative held-out control with noncommuting idempotents. The subtraction-modulo-three operation is the held-out associativity negative control.

## Commands

From the repository root:

```sh
PYTHONPATH=src python3 -m umsd.axiom_proposers \
  src/fixtures/umsd_gen_axiom_observations_v2.json \
  --max-term-depth 2 --variable-count 3 \
  --max-terms 500 --max-pair-checks 100000 \
  --max-assignment-checks 20000000 --max-proposals 5000 \
  --output /tmp/umsd-gen-axiom-proposer-results-002.json

cd src
python -m pytest test_umsd_axiom_proposers.py -q
```

The same deterministic grammar and matched budget ceilings as v0.1 are used. Core CI now runs and uploads the v0.2 output separately from the v0.1 control artifact.

## Reporting boundary

The preregistration fixes the control outcomes and the interpretation limits. A successful result would show only that these two bounded algorithms behave as expected on this selected finite control corpus. It would not prove the identities universally, establish a new axiom system, demonstrate minimality, or provide independent scientific review. A failed or unresolved outcome must be preserved and reported; it must not be repaired by changing the frozen fixture after inspecting the output.
