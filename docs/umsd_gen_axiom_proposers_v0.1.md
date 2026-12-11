# UMSD-GEN-001 bounded symbolic axiom proposers v0.1

**Status:** implemented control prototype for one binary operation; not a general axiom-synthesis system.  
**Protocol:** [UMSD-GEN-AXIOM-PROP-001](prereg_umsd_gen_axiom_proposer_001.md)

## Purpose

This slice tests the first proposer stage in GEN-001's roadmap. It searches for equational identities that hold across a frozen set of finite training algebras. It proposes formulas only. It never writes an identity into a candidate's axiom list, and it never calls an identity a theorem.

The evidence format is separate from the candidate-definition schema:

- `schemas/umsd_gen_observations_v1.schema.json`
- `src/fixtures/umsd_gen_axiom_observations_v1.json`

The strict loader and semantic table checks are in `src/umsd/axiom_proposers.py`.

## Bounded grammar

The current grammar has:
- one non-empty finite carrier per example, represented by integers (0,ldots,n-1);
- one total binary operation;
- variables (x,y,z);
- operation terms through depth 2;
- universally quantified equations between two generated terms.

For each example, the operation table must contain exactly (n^2) entries, and every output must be a carrier element. Duplicate JSON keys, floating-point values, malformed tables, duplicate example IDs, invalid splits and unsupported signatures fail closed.

## Two proposer paths

### TERM_PAIR_ENUMERATOR

This method enumerates syntactic terms, then visits each unordered pair. It directly evaluates the corresponding universally quantified equation over all assignments in every training example. A pair is proposed only when every required assignment agrees.

### TERM_FUNCTION_FINGERPRINT

This method compiles each term to a stack program and evaluates its complete term function over every assignment in every training example. It groups terms with identical multi-example output vectors and proposes equalities within each group.

The two paths use different evaluation algorithms: recursive term evaluation per equation versus iterative compiled-term evaluation and fingerprint grouping. They deliberately share the grammar, training corpus and canonical equation representation. Their agreement is therefore **algorithmic agreement**, not independent scientific validation.

A third fixed lookup returns the hand-written associativity template. It is a non-adaptive baseline and is not included in the discovered proposal set.

## Frozen control corpus

The two training examples are:
- the cyclic group of order two under addition;
- the non-abelian symmetric group (S_3) under composition.

The held-out examples are:
- the cyclic group of order three under addition;
- the three-element subtraction operation (x star y = x-y pmod 3), which is not associative.

This arrangement makes commutativity a near-miss: it holds in the first training example but not in (S_3). Associativity holds in both training examples and in the held-out cyclic group, but the subtraction example refutes it. The data are hand-constructed known controls; this is not a hidden mathematical discovery.

## Run

From the repository root:

```sh
PYTHONPATH=src python3 -m umsd.axiom_proposers \
  src/fixtures/umsd_gen_axiom_observations_v1.json \
  --max-term-depth 2 --variable-count 3 \
  --max-terms 500 --max-pair-checks 100000 \
  --max-assignment-checks 20000000 --max-proposals 5000 \
  --output /tmp/umsd-gen-proposer-results-001.json

cd src
python -m pytest test_umsd_axiom_proposers.py -q
```

The JSON result contains the input digest, exact training/held-out IDs, grammar and budgets, each proposer's completion state and candidates, the intersection of proposal IDs, fixed-lookup output, and held-out counterexamples.

## Budget and stopping semantics

- `max_terms` bounds the generated grammar.
- `max_pair_checks` bounds pair enumeration and fingerprint-bucket pair generation.
- `max_assignment_checks` bounds direct assignment checks and the complete function-vector computation.
- `max_proposals` bounds returned identities.

Any exhausted budget is explicit. Fingerprinting refuses to produce proposals from partial term-function vectors. Pairwise checking retains any already checked proposals but sets `complete=false` on an incomplete run.

## Post-hoc adversarial follow-up

The original preregistered run had one additional survivor, `EQ-382cf3be06f741b4`: `(x*x)*(y*y) = (y*y)*(x*x)`. It held on both training algebras and both selected held-out examples. A separate bounded search over two-element semigroups found a left-zero semigroup countermodel under associativity. The post-hoc result and limits are documented in [UMSD-GEN-AXIOM-PROP-001 post-hoc follow-up](umsd_gen_axiom_proposer_followup_001.md). The frozen data and original primary outcomes remain unchanged.

## What this does not establish

- A finite set of examples does not entail a universal identity.
- Held-out survival is finite evidence, not proof.
- A held-out counterexample refutes the proposed universal identity for the declared signature.
- Agreement between two algorithms using the same grammar and evidence is not independent verification.
- The tool does not infer a minimal axiom package, identify independence, establish consistency, construct general proofs, or verify theorem metadata.
- No candidate is promoted automatically into `axioms`; human review and the later verifier gates remain required.
- The S3/group examples do not establish that group theory or associativity was newly discovered.

## Next bounded step

Freeze a benchmark with more than one target structure family and a held-out presentation variation, then compare these proposers against fixed-template lookup and a separately implemented signature/axiom enumeration baseline under matched grammars and budgets. Only after that should a candidate-package builder be considered.