# ENG-02/03/07/08 — verified DeepCoder repair and reusable-helper packaging

14 December 2026. PR #41 previous native repair 807fcb1a had all seven
workflows pass before the saved 6d0fa3ba289aae054734e6a09e01730b06d47904
DeepCoder extraction candidate was fast-forwarded into the single PR.
No stage merge or additional PR.

## Actual installed evidence

Engineering characterization #3, run
[49211903696](https://github.com/psalmprax/non-neural-program-search/actions/runs/49211903696),
job 151393314566, checkout merge revision
7c46d03d0df105ec673e09582392216034d86aec. Downloaded artifact 16717345925;
local SHA-256 0bf47ab4b194c6714460f2e19767b8129bce35f27e75ce83fe17c211eb58f134.
Both JSON reports identify the same checkout.

Wheel/sdist build and clean wheel installation pass. All eight required
smokes pass, including installed native Python/C DeepCoder negative TAKE,
DROP, strict ACCESS and CAP behavior. The original voc_dc missing-run24
failure is repaired within this actual bounded test. Seven tool tests and
the real native-file packaging fixture also passed in the engineering job.
Do not infer the full historical search parity suite from this result.

Measured static inventory: 739 Python files, 6269 functions, zero parse
errors, 91 spans >100 lines, 312 functions >20 local AST decisions,
197/2094 fully annotated public candidates. Same heuristic definitions as
earlier reports. No production complexity reduction is claimed.

## Package dependency audit and candidate

Using the verified artifact's static local import edges and exact
setuptools package/py-modules list, 231 Python source files were classified
as included and 15 edges ran from them to omitted tracked src modules
(previously 16). Source inspection confirms reachable omissions in
deepcoder.make_featurizer, nnps.chain and nnps.strings. These are static
edges, not fifteen separately observed execution failures.

Add existing reusable modules to the explicit py-modules list, without
copying or changing their algorithms: featsynth, dsl, reglang, autofeat,
klearn, lab, manylearn, manyops, seqmodels, views. Their known internal
static closure is included: featsynth -> dsl/reglang; reglang -> autofeat/
klearn; klearn -> lab; lab/autofeat -> dsl; manylearn -> manyops; manyops
-> autofeat/dsl. The selected imports have no new native compilation inputs.
The existing core-tests environment supplies numerical dependencies;
SciPy is also a LightGBM dependency and included in studies. JAX and
scikit-learn training paths are not validated by these smokes. No claim
of a complete base-only or optional-extra dependency contract.

On the exact prior artifact's graph, adding these ten modules is predicted
to reduce the 15 omitted edges to six, with no new omitted internal
edges from the added modules. The six remaining edges are:

- nnps/domains.py -> distsearch.py, genrel.py
- nnps/regress.py -> run18.py
- nnps/sequence.py -> ctxmix.py, gru_char.py, tokctx.py

Recompute from the next actual report. These paths need native-resource,
optional-dependency, cache, historical-data and API reachability audits.
In particular ctxmix.py currently writes its compiled library next to its
source rather than NNPS_BUILD; do not copy it into a read-only install
without addressing this. run18 is an archival dependency, not automatically
a supported installed library feature. run30 remains a preexisting
historical dependency of string synthesis; no claim it has been separated.

## Functional installed smoke expansion

Require eleven checks, preserving all prior eight. New tests:

1. DeepCoder feature generation: exact first six feature values for a
   small known task, feature-cardinality bounds, padding and task row shape.
2. Chain dependency/primitive replay: import all nine selected feature/chain
   helpers from the installed prefix, verify primitive vocabulary size and
   independently replay a reverse operation.
3. String synthesis: bounded (100000 executed operations plus subprocess
   timeout) concatenation, verify given examples and one new input.

These are deliberately small functional checks, not complete adapter,
learner or generalization benchmarks. Local validation on copies of the
exact prior tooling: eight unittest controls passed in 2.601 seconds
(Python 3.13.5). The added control compiles the installed smoke script
and independently verifies fail-closed behavior for every absent or failed
required smoke. Actual candidate NNPS build and the three new functional
checks have NOT been executed locally; they require full-checkout CI.
No mathematical execution source changed. Do not equate packaging success
with proof of correctness on general inputs.

## Next and unresolved gates

Inspect current-head workflow outcomes before integrating this candidate.
Validate the expanded installed checks and new artifact; repair any
regressions. Then address the six remaining omitted edges by reachability
and scope (including native cache ownership), actual sdist-to-wheel
install, supported optional extras and public API classification.
Continue ENG-04 characterization of persistent_fused.advance only after
these bounded packaging gates are reviewed. ENG-01/02/03/07/08 remain
open; full packaging release, licence, concurrency, external governance,
UNI-01 and RME1-06 remain gated or outstanding. No new mathematics or
scientific superiority result.
