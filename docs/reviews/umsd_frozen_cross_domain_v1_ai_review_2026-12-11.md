# AI adversarial technical review — UMSD-FROZEN-XDOMAIN-001 v1

**Review date:** 11 December 2026  
**Reviewed PR:** [#35](https://github.com/psalmprax/non-neural-program-search/pull/35)  
**Reviewed head:** `65ca558cf4d7cb85ea84f643d1932f296e8a955b` (fixture/test implementation unchanged from `38709ce771d1b2f532029db631d0bfe5cb7bb171`; latest change only updates charter CI status)  
**Review type:** adversarial AI technical review  
**Reviewer independence:** this is a separate review pass by an AI assistant, not a separately deployed agent, not an external expert, and not an independent human review.  
**Disposition:** mathematical regression controls pass the review calculations; POS-001 scientific interpretation remains a blocking human-review question; several non-blocking test-hardening improvements are recommended.  
**Fixture status must remain:** `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW`.

## 1. Executive conclusion

The exact algebraic content of POS-001 and POS-002 is correct under the supplied maps. The expected SI-scaled coordinate matrices are also correct. The state-domain positive controls are exact, and NEG-DOMAIN-001 has a valid rational counterexample. The negative dynamics, quantity-kind, and assumption-context controls are appropriately constructed for the distinctions they claim to test.

I did not find an arithmetic contradiction in the fixture equations, supplied coordinate maps, unit-scale calculations, polyhedral bounds, or expected high-level statuses during this review.

That is **not** an approval of the fixture set as a scientifically valid cross-domain example. POS-001 presently gives a conventional carrying-capacity logistic population model and a closed-pool autocatalytic fraction model the same `closed_total_pool` tag. The carrying capacity in a phenomenological logistic population equation is not, by itself, proof that there is a physically conserved total pool whose complement is a vacant-capacity state. This interpretation needs an independent domain expert's decision.

There are also small but worthwhile improvements to the fixture loader and regression assertions. They do not invalidate the current exact calculations, but they would make the frozen control file more resistant to accidental corruption and make the independent proof path more explicit in the tests.

**Recommendation:** retain PR #35 as open pending independent human review. Do not change the fixture status to reviewed and do not cite it as empirical cross-domain discovery or transfer evidence.

## 2. Scope and method

This review examined the machine-readable fixture, human-readable fixture note, regression tests, and the implementation paths used by the tests:

- `src/fixtures/umsd_frozen_cross_domain_v1.json`
- `src/test_umsd_frozen_cross_domain_fixtures.py`
- `docs/umsd_frozen_cross_domain_fixtures_v1.md`
- `src/umsd/system_equivalence.py`
- `src/umsd/semantic_envelope.py`
- `src/umsd/polyhedral_equivalence.py`
- `src/umsd/farkas_search.py`
- `src/umsd/farkas_preservation.py`
- `src/umsd/constraint_preservation.py`

The polynomial identities, coordinate transformations, SI-scaled maps, selected Farkas multipliers, and negative-domain witness were recomputed using exact rational/symbolic arithmetic independently of the fixture's test assertions.

The CI evidence was checked separately. For the unchanged fixture/test implementation head `38709ce...`, Core engine tests run #223 (`48686870013`) and Scientific search/QPhase run #310 (`48686869975`) both completed successfully. The follow-up head `65ca558...` changes only documentation status text; the required workflows were not re-run for that documentation-only commit under the observed workflow path filters.

This review did not execute a separate local checkout of the repository or claim an independent clean-room implementation of the verification modules. CI success and this review are therefore different evidence sources with different limitations.

## 3. Exact mathematical recalculation

### 3.1 POS-001 — percentage-of-capacity logistic form

The fixture declares

\[
F(x)=x-\frac{x^2}{100}, \qquad x=100y,
\]

and target field

\[
G(y)=y-y^2.
\]

The supplied-map conjugacy condition is

\[
F(Ay)=A G(y), \qquad A=100.
\]

Direct substitution gives

\[
F(100y)=100y-\frac{(100y)^2}{100}
       =100y-100y^2
       =100(y-y^2)
       =100G(y).
\]

The exact residual is zero. **POS-001 dynamics pass.**

The SI-scaled state map is

\[
S_x A S_y^{-1}
=\frac{1}{100}\cdot 100\cdot 1
=1.
\]

The expected SI-scaled matrix `[[1]]` is correct.

The source domain is \(0\leq x\leq100\). Under \(x=100y\), it becomes \(0\leq y\leq1\). The target states \(0\leq y\leq1\) and adds \(y\leq2\), which is redundant. Thus the represented state sets are exactly equal.

A simple exact Farkas construction exists. The transformed source rows are:

\[
-100y\leq0, \qquad 100y\leq100.
\]

For target rows \(-y\leq0\), \(y\leq1\), and \(y\leq2\), valid source-row multiplier pairs are respectively

\[
(1/100,0),\quad(0,1/100),\quad(0,1/100).
\]

For the reverse inclusion, target multipliers 100 on \(-y\leq0\) and 100 on \(y\leq1\) reproduce the two transformed source rows. The supplied common point \(y=1/2\) is feasible in both domains.

The fixture's search budget is also sufficient for the declared finite support enumeration. With two transformed source rows, three target rows, and dimension one, the support-subset count is \(3\cdot7+2\cdot11=43\), below the configured limit 1,000.

**Mathematical result:** dynamics, SI scaling, state-domain equality, and existence of bidirectional Farkas certificates are correct.

### 3.2 POS-002 — two-state scale and permutation

The source field is

\[
F(x_1,x_2)=(-x_1,-2x_2),
\]

the target field is

\[
G(y_1,y_2)=(-2y_1,-y_2),
\]

and

\[
A=\begin{pmatrix}0&2\\3&0\end{pmatrix},
\qquad
x_1=2y_2,\quad x_2=3y_1.
\]

Substitution gives

\[
F(Ay)=\begin{pmatrix}-2y_2\\-6y_1\end{pmatrix}
\]

and

\[
AG(y)=
\begin{pmatrix}0&2\\3&0\end{pmatrix}
\begin{pmatrix}-2y_1\\-y_2\end{pmatrix}
=
\begin{pmatrix}-2y_2\\-6y_1\end{pmatrix}.
\]

The residual is the zero vector polynomial. **POS-002 dynamics pass.**

The source numeric-to-SI scales are \(1/2\) and \(1/3\); target scales are both 1. Therefore

\[
S_x A S_y^{-1}
=
\begin{pmatrix}1/2&0\\0&1/3\end{pmatrix}
\begin{pmatrix}0&2\\3&0\end{pmatrix}
=
\begin{pmatrix}0&1\\1&0\end{pmatrix}.
\]

The expected SI-scaled permutation matrix is correct.

The source box \(0\leq x_1\leq2\), \(0\leq x_2\leq3\) maps exactly to \(0\leq y_1\leq1\), \(0\leq y_2\leq1\). A rational common point \((1/2,1/2)\) is valid.

The transformed source rows, in target variable order, are

\[
-2y_2\leq0,\quad2y_2\leq2,\quad-3y_1\leq0,\quad3y_1\leq3.
\]

They are exactly the target box rows up to positive scaling and permutation, so both inclusion directions have immediate nonnegative Farkas multipliers. The search candidate-subset total is \(4\cdot26+4\cdot26=208\), also below the 1,000 ceiling.

**Mathematical result:** the coordinate map, dynamics, units, domains, and expected verdicts are correct.

### 3.3 NEG-DYN-001 — changed target coefficient

The target quadratic coefficient changes from \(-1\) to \(-3/2\). Under \(x=100y\), the source quadratic term is \(-100y^2\), whereas the transformed target quadratic term is \(-150y^2\). The residual includes \(50y^2\), which is nonzero over \(\mathbb Q\).

The expected status `NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP` is correct. Blocking the semantic verdict after the dynamical map fails is also correct.

### 3.4 NEG-SEM-KIND-001 — quantity-kind mismatch

The exact dynamical identity is unchanged, and dimensions and unit scales remain equal. The target quantity-kind identifier changes from `normalized_occupancy_fraction` to `normalized_reactant_fraction`.

Given the current STRUCT-005 contract, which compares caller-declared identifiers on every nonzero coordinate-map edge, the expected `SEMANTIC_METADATA_INCOMPATIBLE` result is correct. This is a deliberately declared metadata mismatch, not a discovered ontology fact.

### 3.5 NEG-SEM-CONTEXT-001 — open/closed assumption mismatch

The dynamics and variable metadata are unchanged; only the declared assumption tag changes from `closed_total_pool` to `open_total_pool`. Since the semantic envelope requires exact equality of the opaque context-tag sets, the expected incompatible result is correct.

The test appropriately isolates the context mismatch. As with all opaque tags, the checker confirms consistency of supplied declarations, not the truth of an experimental assumption.

### 3.6 NEG-DOMAIN-001 — tightened target state set

The target upper bound is changed from \(y\leq1\) to \(y\leq9/10\), while the exact dynamics and opaque semantic tags remain unchanged.

The exact point

\[
y=1,\qquad x=100
\]

satisfies the transformed source domain and violates the tightened target domain. This is a valid rational counterexample proving that the transformed source is not a subset of the target.

A Farkas certificate for the missing inclusion cannot exist: to derive \(y\leq9/10\) from \(-y\leq0\) and \(y\leq1\), nonnegative multipliers would need \(\lambda_+-\lambda_-=1\), hence \(\lambda_+\geq1\), while the derived bound would be \(\lambda_+\leq9/10\), a contradiction.

The expected STRUCT-005 metadata-compatibility result alongside STRUCT-009's `POLYHEDRA_NOT_EQUIVALENT` result is correct and demonstrates why opaque state-domain tags cannot replace exact set comparison.

## 4. Code-path review

### 4.1 Complete-system dynamical verifier

The implementation verifies the supplied matrix by exact rational rank and polynomial substitution, then checks each coordinate residual. The fixture tests invoke this verifier for both positive controls and the changed-dynamics negative control. The advertised scope is appropriately narrow: polynomial vector fields, an invertible rational linear state map, no time rescaling, and no search for the map itself.

No mismatch was found between the fixture's intended coordinate convention \(x=Ay\) and the verifier's documented identity \(F(Ay)=AG(y)\).

### 4.2 Semantic envelope

The semantic layer first reruns/uses the exact dynamical verification, then checks dimensions and quantity-kind identifiers on nonzero map edges, exact equality of opaque context tags, equal time-unit scales, and the induced SI-scaled state matrix.

This is correctly described as **metadata compatibility**, not complete physical equivalence. In particular, matching tags cannot prove that the declared closed-pool, forcing, boundary, or admissible-state assumptions are true. POS-001 exposes precisely this limitation and needs human domain judgement.

### 4.3 Polyhedral equivalence and counterexample

The STRUCT-009 path compares both set inclusions using exact strict-complement feasibility and rational witness reconstruction. The POS controls are suitable checks of equivalent but differently represented domains. NEG-DOMAIN-001 supplies a simple one-dimensional counterexample and the regression test checks it against the stated original interval bounds.

### 4.4 Farkas proposal and separate verification

The Farkas search enumerates supports up to the stated Carathéodory bound, precomputes the candidate-subset budget, constructs nonnegative rational multipliers, and passes the completed proof object to `verify_farkas_domain_equivalence` with a fresh rational-operation budget. The verifier separately recomputes the transformed rows, common-point feasibility, and multiplier identities.

This is a meaningful proposer/verifier separation at the code-path level. It is not a separately implemented theorem prover or a human proof. The fixture tests check that the search returns `FARKAS_PROPOSALS_FOUND` and that the attached verifier result is `FARKAS_DOMAIN_PRESERVED`.

## 5. Findings and recommendations

### F-01 — POS-001 closed-pool semantics need human adjudication

**Severity:** blocking for human review and scientific freeze; not an algebraic defect.

The source is described as a population level measured relative to carrying capacity. A logistic carrying capacity \(K\) bounds the population, but the differential equation alone does not establish a physically conserved pool with an explicit vacant-capacity complement. A closed finite-site occupancy interpretation is possible, but it is an additional modelling interpretation, not a consequence of the polynomial identity.

**Two acceptable resolutions:**

1. **Keep the positive semantic control:** explicitly redefine POS-001's source as occupancy of a fixed finite-capacity set of sites, with unoccupied sites included in the conserved total, no inflow/outflow, and a mechanism yielding \(\dot y=y(1-y)\). Avoid presenting this as a generic empirical population-ecology model. A domain reviewer must confirm that this intended interpretation is defensible.
2. **Preserve the conventional population interpretation:** give the source a distinct carrying-capacity-limited population context and retain `closed_total_pool` for the autocatalytic target. Then expect exact dynamical equivalence but semantic incompatibility. POS-001 becomes a useful negative semantic control rather than a positive semantic control.

Do not simply keep the identical tags because the equations match.

### F-02 — POS-002 labels overstate the model's scientific richness

**Severity:** non-blocking clarity issue.

The fields are two independent first-order decays. They are a valid two-state linear coordinate/permutation control, but they are not a coupled two-compartment exchange model and do not exhibit inter-state transfer.

Consider renaming `two-compartment-source` / `two-pool-target` to `two-state-independent-decay-source` / `two-state-independent-decay-target`, or explicitly state that the labels are abstract model vocabularies and that no cross-compartment coupling is represented.

A later stronger positive control should include nonzero off-diagonal coupling terms so that the transformation test covers a genuinely coupled system. That would be a new fixture version, not a reason to silently alter v1.

### F-03 — fixture parser silently overwrites duplicate monomial entries

**Severity:** low test-harness hardening.

In `build_field`, a dictionary comprehension maps monomial exponent tuples to coefficients. If a JSON component accidentally repeats the same `powers` vector, the later entry silently overwrites the earlier coefficient instead of rejecting or combining the duplicate. This weakens the fixture parser's ability to detect malformed fixture data.

Recommend explicit validation that each component has unique monomial power tuples and that exponent vectors have the declared dimension and nonnegative integer entries before constructing the dictionary.

### F-04 — fixture loader checks only part of the governance metadata

**Severity:** low test-harness hardening.

`load_fixture_set` asserts the schema version, fixture-set ID, pending-review status, and two negative provenance flags. It does not assert all the fixture governance fields, including `independent_domain_derivation`, `source_data`, and the positive-control/negative-control identifier inventory.

Recommend adding assertions for the full expected provenance declaration and unique control IDs. This would protect the explicit rule that these controls are synthetic and not empirical or independently derived.

### F-05 — make the proof-object check explicit in the regression tests

**Severity:** low test clarity.

The Farkas search result reports success only after its separate verifier accepts the proposed certificate, and the current tests assert the returned verification status. For a clearer regression contract, assert `farkas.certificate is not None` and directly call `verify_farkas_domain_equivalence` on that returned certificate in the test. The tests should not rely only on the nested `verification` field populated inside the search orchestration.

For NEG-DOMAIN-001, optionally call the bounded Farkas search and assert its no-certificate outcome for the tightened inclusion while retaining STRUCT-009's rational counterexample as the actual non-equivalence proof. Do not treat “no Farkas certificate found” by itself as a domain non-equivalence verdict.

### F-06 — POS-002 should eventually include a coupled-system positive control

**Severity:** research coverage recommendation; not a v1 correctness defect.

Because POS-002 is diagonal, the map's key operation is a permutation plus scaling of independent decay modes. A coupled two-state fixture with off-diagonal terms would test a less degenerate transformation case. It should be constructed exactly, accompanied by an explicit inverse/map derivation, and reviewed as a separately versioned fixture.

## 6. Control-by-control verdict table

| Control | Exact mathematics | Current expected status | Review result |
|---|---|---|---|
| POS-001 dynamics | Exact residual zero under \(x=100y\) | Equivalent | Pass |
| POS-001 SI scaling | \((1/100)\cdot100\cdot1=1\) | Metadata compatible | Arithmetic pass; semantics pending |
| POS-001 domain | Source interval maps to \([0,1]\); target adds redundant \(y\leq2\) | Polyhedra equivalent | Pass |
| POS-002 dynamics | Exact residual vector zero | Equivalent | Pass |
| POS-002 SI scaling | Exact swap matrix | Metadata compatible | Pass |
| POS-002 domain | Exact rational box map | Polyhedra equivalent | Pass |
| NEG-DYN-001 | Nonzero residual \(50y^2\) | Not equivalent; semantics blocked | Pass |
| NEG-SEM-KIND-001 | Kind tag differs on a nonzero map edge | Semantics incompatible | Pass |
| NEG-SEM-CONTEXT-001 | Context tag differs | Semantics incompatible | Pass |
| NEG-DOMAIN-001 | \((x,y)=(100,1)\) witnesses failure of inclusion | Polyhedra not equivalent | Pass |

## 7. Required human-review questions

A human reviewer should explicitly answer:

1. Is POS-001 intended to be a phenomenological logistic population model, or a finite-capacity occupancy model in which vacancies are part of a conserved total?
2. If it is the latter, does the source description state the occupancy mechanism and no-inflow/no-outflow assumptions clearly enough to justify `closed_total_pool`?
3. If it is the former, should POS-001 expect semantic incompatibility while preserving dynamical equivalence?
4. Are POS-002's abstract independent-decay labels sufficiently clear that nobody would interpret the fixture as evidence for coupled-compartment transfer?
5. Are the stated exact identities, unit scales, intervals and negative-control dispositions correct?
6. Should the low-severity parser/test hardening recommendations be included before v1 is frozen as a reviewed control set?

The reviewer should record name, relevant expertise, date, conflict disclosure, per-question disposition, and any requested v2 changes. A reviewer must not approve a fixture interpretation merely because CI passes.

## 8. Follow-up after the review snapshot

The following low-severity test-hardening recommendations from F-03 through F-05 were implemented in PR #35 follow-up commit `cca0d36207396871de650e4f3f0d21d8d63b1876`:

- The test fixture parser now rejects duplicate monomial exponent vectors instead of silently overwriting earlier entries.
- It rejects invalid exponent vectors, including booleans, negative values, non-integers and dimension mismatches.
- The fixture loader now checks every synthetic provenance flag, confirms that no source data are attached, and asserts the exact unique inventory of positive and negative control IDs.
- The POS-001 and POS-002 tests assert that the proposer returned a non-null proof object and call `verify_farkas_domain_equivalence` directly on that object, in addition to checking the verifier result returned by the search orchestration.

The machine-readable fixture JSON remains unchanged (blob `4c6588e...`). No equation, map, semantic tag, expected status, or domain bound was altered by this hardening.

Fresh required workflows were triggered for `cca0d362...`:
- Core engine tests, run #225 (`48693211201`): in progress at the last status check.
- Scientific search and QPhase validation, run #312 (`48693211207`): in progress at the last status check.

Therefore these test changes are committed but must not be described as CI-validated until both workflows finish successfully.

A separate empirical source audit was added to the UMSD-FUNDAMENTAL-001 research-architecture branch. It distinguishes publicly downloadable, CC BY 4.0 datasets (the Figshare predator–prey experiments and Zenodo supercapacitor CSV archive) from candidates whose data rights or machine-readable exports still require follow-up (KiMoSys E. coli experimental data and 4TU autocatalytic chemistry data). No empirical model has been frozen.

The independent human review requirement remains unsatisfied. The POS-001 `closed_total_pool` scientific interpretation remains a blocking question, and the fixture-set status remains `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW`.

## 9. Final disposition

- **Exact algebraic calculations:** PASS.
- **Expected coordinate and SI matrices:** PASS.
- **Positive state-domain equivalence:** PASS.
- **Negative dynamics/kind/context/domain controls:** PASS.
- **Separate Farkas proposer/verifier path:** present and exercised by CI; optional test assertions recommended.
- **Scientific interpretation of POS-001:** BLOCKED pending independent human adjudication.
- **Fixture loader hardening:** recommended, non-blocking for the arithmetic calculations.
- **Empirical validation / independent cross-domain discovery / transfer gain / novel mathematics:** NOT TESTED and NOT ESTABLISHED.

This AI report is an aid to, not a substitute for, the required human review. Keep `UMSD-FROZEN-XDOMAIN-001` at `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW`. Do not merge PR #35 on the strength of this report alone.
