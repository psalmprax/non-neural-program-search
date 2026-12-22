# Phase 0–2 specifications as the owner pasted them (22 December 2026)

Verbatim, for reference. Superseded by the corrected documents: `umsd_skeleton_miner_v0.1.md`,
`umsd_skeleton_canonical_form_v1.1.md`, `umsd_holdout_tiers_v1.md` and `umsd_definition_discovery_v0.1.md`, whose
tables list every change against the text below.

## 1. Three specs (Spec 1–3)

````text
Right. Three specs, sequenced by cost and dependency: the miner first because it is cheapest and produces the corpus the other two consume; the holdout second because it is the acceptance test for everything downstream; definitions last because they have the highest ceiling and the highest chance of destroying the signature.

All three sit on what `stage` already has: the candidate schema v1.1, the Lean importer's refusal to promote external proof metadata, the finite-model search with explicit budgets, the countermodel certificates, the direct and transitive field-dependency audits, and the exact equivalence primitives. Nothing here invents a new verification substrate.

## Architecture

```
Layer 0  INGEST (existing adapters)      vector fields · invariant families · polyhedra · operation tables
              │
              ▼
Layer 1  CANONICALIZER  ── per kind, exact, bit-stable
              │  permute (n≤8) → scale-normalize → lexicographic least → hash
              ▼
Layer 2  SKELETON STORE  (append-only, hash-chained, provenance per member)
              │  cluster by skeleton ID · score domain diversity · non-triviality filter
              ▼
Layer 3  LIFT / DE-INSTANTIATE  ── abstract the types, restate formally, replay into every source domain
              │
              ▼
Layer 4  ADMISSION GATES
           G1 exact equivalence re-check (independent implementation)
           G2 finite-model counterexample search, budgeted, fail-closed
           G3 Lean countermodel certificate on any witness found
           G4 Tier-2 burn-once confirmation on fresh proposer versions
           G5 non-triviality + independent-support minimum
              │
              ▼
Layer 5  DEFINITION-DISCOVERY LOOP  (MDL over the statement corpus)
           anti-unify → candidate def → signature version bump → re-elaborate
           → conservativity + redundancy check → field-dependency audit
           → transfer test on disjoint corpus → admit or retire
              │
              ▼
Layer 6  OUTPUT  formal statement + implication witnesses + certificate + budget report
```

Every edge is signed. Every gate failure routes to a quarantine with a reason code, never to deletion — the quarantine is the negative knowledge store, exactly as the counterfeit campaign established.

---

# Spec 1 — Exact structural-skeleton miner

**Purpose.** Make "symptom" mechanical. A skeleton is a system normalized by the equivalence the repo already verifies, so two structurally identical systems from different fields collapse to one identifier.

**Objects.**

- `Skeleton`: canonical form + hash. Immutable.
- `Cluster`: skeleton ID → member list, diversity score, scaling distribution, provenance.
- `Lift`: abstracted type signature, formal statement, de-instantiation map per member.

**Canonicalization, per kind.**

Vector fields and invariant families reuse `umsd_structural_equivalence` and `umsd_invariant_families` directly. Algorithm: enumerate the permutation group over variable indices (cap n ≤ 8; above that, prune to a generating set by color refinement and record the reduction), apply nonzero-rational global scaling to normalize the leading coefficient to 1, take the lexicographically least representative across the orbit.

Polyhedra do **not** reuse that canonicalizer. Facets normalize under positive scaling and facet reordering only — different group, different hash namespace, separate function. Getting this wrong silently merges a vector field with a polytope.

**Bit-stability is a hard requirement.** Canonicalization must not depend on enumeration order or on float formatting. Acceptance test: every fixture canonicalized under 10 random relabelings must yield one identical ID. This is the same discipline `test_cmx.py` uses for the integer mixer across `-O0`/`-O3`/WebAssembly; apply it here.

**Diversity.** Count distinct adapter labels per cluster, not member count. Four hundred finance systems is diversity 1. Require ≥ 3 distinct labels to consider a lift.

**Non-triviality filter.** Reject skeletons with fewer than 4 nodes. Reject skeletons whose canonical form is invariant under more than half its automorphism group — highly symmetric skeletons are generic and produce vacuous analogies ("both are graphs"). Reject any cluster where a single member's structure reproduces every other member under a renaming with no residual.

**Lift and de-instantiation.** Abstract concrete types to a shared carrier, restate as a bounded proposition in the existing signature language, then instantiate back into each member and check the known result is reproduced. A lift that fails to reproduce even one member's known result is rejected, not weakened — weakening is a separate candidate with its own ID.

**Ranking.** Weighted out-degree over (in-degree + 1), out-degree weighted by non-triviality, times independent-support count. Reject any candidate that collapses to a tautology under the existing simplifier before it reaches Layer 4.

**Acceptance.** On frozen cross-domain fixtures, the miner must recover a named known transfer at the correct rank band, with the polynomial-ring and integer-ring variants of a shared height inequality surfacing as one cluster and two members. That is the Mason–Stothers/ABC shape and it is the calibration target.

**Failure modes.** Canonical blowup above n = 8; scaling collisions merging physically distinct systems that differ only in coupling strength — report the ratio distribution per cluster so a human sees it; over-merging under permutation when variables carry different physical kinds, which the semantic envelope catches and the canonicalizer alone does not.

---

# Spec 2 — Standing adversarial holdout for axiom proposers

**Purpose.** The existing holdout is one-shot and static, and one false identity survived it. Make refutation a standing, budgeted, permanently-burning institution.

**Three tiers.**

- **T1 calibration** — reusable, unlimited: semigroup diversity controls, noncommuting idempotents, the transformation monoid. Development only.
- **T2 confirmation** — single use per proposer version, hash-pinned and content-fingerprinted so a renamed corpus, a sub-window, or reordered rows are the same holdout. Reuse the `fingerprint_holdout_slice` machinery from APEDP-X rather than writing a second one.
- **T3 generated adversarial** — a red-team generator that takes a proposed conjecture and constructs the *smallest* algebra satisfying the antecedents and falsifying the consequent.

**The generator is the content.** Exhaustive symmetry-reduced enumeration over n ≤ 3, bounded partial search at n = 4, fixed model budget per conjecture, pre-registered. It must be written independently of the proposer, in a different language, and must not see the proposer's training traces.

**Budget is reported, always.** "No countermodel found in 1,200 models" and "in 200,000" are different claims. A survival without its budget is not a result.

**Scoring is on refusal quality, not hit rate.** Pre-registered asymmetric weights: a false admit costs −19, a true keep +1, following the established counterfeit scoring. A proposer that admits nothing scores well on falsehood and must clear a minimum-keep floor to be admitted at all.

**Permanent regression fixtures.** The two-element semigroup countermodel that killed the surviving false identity becomes a fixture. Any proposer version that would re-emit that identity fails, permanently.

**Fail-closed provenance.** The Lean importer never promotes external proof metadata — hold that line hard. A conjecture arriving with a claimed proof and no elaborated term is still a conjecture.

**Holdout exhaustion.** Iterating against a deterministic generator overfits the generator. Split the generator's seed space, freeze a generator version per study, and rotate.

**Acceptance.** A fresh proposer version must beat the prior version on the weighted refusal score on T2 within its budget, and must not regress on the fixture set. Both, or it does not ship.

**Failure modes.** Generator/proposer co-evolution collapsing to mutual flattery; budget gaming by claiming exhaustion at n = 2; and T2 burn drift, which the fingerprinting must make impossible rather than merely detectable.

---

# Spec 3 — Definition discovery by compression

**Purpose.** Attack the 51.7% reach ceiling. A perfect chooser among existing fits caps there, so the only way past it is new vocabulary. A definition earns existence by shortening a *family* of statements — MDL over the statement corpus, not over proof steps.

**Candidate object.** A new symbol with an explicit defining equation, in the same one-sorted signature. Bounded: body depth ≤ 6, arity ≤ 3, body is a term in the existing signature plus the new symbol. Terms are total by construction, which makes conservativity free and moves the real risk to non-well-definedness when a body mentions a partial operation.

**Generation.** Anti-unification is the primitive. Compute least general generalizations across statement pairs, cluster the patterns with holes, and keep patterns appearing in ≥ 3 statements with ≥ 2 distinct hole instantiations. A pattern that anti-unifies to an existing definition's body is merged rather than added.

**Admission gates, in order.**

1. **ΔDL < 0** against a frozen, pre-registered cost model (node count with per-symbol prior weights, locked per study or the loop games it).
2. **Non-abbreviation test** — the shortening must reduce term *depth*, not just rename. A single-use let-binding is not a definition.
3. **Redundancy** — run the structural-equivalence primitives; equivalent to an existing body means merge.
4. **Signature version bump** — immutable, hash-pinned, all candidate axioms re-elaborated under the extension.
5. **Lean import as `def` with its equation, never as an axiom.** This is where the transcription tree's 0.0 machine-checked figure would reappear if you let it.
6. **Dependency audit** — extend the v2 transitive audit to definition dependency: every proof records the definitions it used; zero downstream proofs at cycle end means retire.
7. **Transfer test** — the definition must also shorten statements in a disjoint corpus. Corpus-only compression is the common failure.

**Retirement.** Definitions are hypotheses about vocabulary. Keep a per-definition MDL ledger, retire on negative balance, re-elaborate on retirement. The loop must be able to un-invent.

**Acceptance.** On a held-out statement corpus the definition set must reduce mean statement length without reducing the number of derivable consequences. Both directions, or the cycle is rejected.

**Failure modes.** Definition inflation via cheap narrow symbols — the m-statement floor and minimum margin are the fix. Conjunction-packing, where a definition names one specific conjunction used once per theorem in a single cluster — real but shallow, and the transfer test catches it. And the serious one: **signature drift**, where after 200 cycles nothing transfers and the signature is unrecognizable. Mitigate by capping live definitions and by requiring every definition to pass transfer against at least two disjoint corpora.

---

## Sequencing and file layout

Phase 0 is the miner plus its bit-stability tests. Phase 1 is the holdout plus the fixture set. Phase 2 is definitions, gated behind the first two, with its own preregistration per the existing `docs/prereg_*.md` convention.

Proposed additions, matching current conventions: `src/skeleton_canon.py`, `src/skeleton_mine.py`, `src/holdout_tiers.py`, `src/adversary_gen.py`, `src/definition_mdl.py`, `src/definition_transfer.py`, with `docs/umsd_skeleton_miner_v0.1.md`, `docs/umsd_holdout_tiers_v1.md`, `docs/umsd_definition_discovery_v0.1.md`, and the three preregistrations frozen before any fixture is read.

## The honest risk

All three are built on a family where a single unregistered day produced 169 commits and fifteen thousand lines whose failures were uniformly "tests that could not have caught it." The mitigation that actually worked there was independent re-checking with claim-by-claim verdicts, and every one of these three needs that from day one — particularly the canonicalizer, where a subtle order dependence produces plausible, stable, wrong IDs.

Also note the licence position before building: NNPS is all rights reserved and axiom-gtc has no distribution licence selected.

Want me to write the Phase 0 preregistration and bit-stability test plan, detail the adversary generator's enumeration and budget schedule, or specify the MDL cost model and anti-gaming constraints?````

## 2. Part A–C (preregistration plan, adversary generator, MDL cost model)

````text
# Part A — Phase 0 preregistration (skeleton miner) and bit-stability plan

## A.1 What is frozen before any fixture is read

Order matters: freeze the selection rule, *then* draw fixtures, *then* hash-pin, *then* build the miner, *then* run.

**Fixture composition, by selection rule.** Four kinds, 12 systems each, drawn by a written rule from adapter outputs that already exist and that no prior study used: polynomial vector fields, invariant families, polyhedra, finite operation tables. Heterogeneous physical kinds required in at least 8 of the 12 per kind — a fixture whose variables all share a dimension tests nothing about the envelope.

**Planted known transfers.** Three, named in the preregistration before the draw: the polynomial-ring and integer-ring variants of a shared height inequality (must land in one cluster), a saddle-node pair from two disjoint physical fields, and a shared constraint-polytope shape across two adapters. "Recovered" means: the pair shares a cluster ID, the cluster has diversity ≥ 3, and it appears in the **top decile by rank score**.

**Negative controls, also frozen.** Three classes that must *not* cluster: kind-shuffled pairs (same term structure, dimensions permuted across variables), degree-shifted pairs (identical shape, one term's degree changed), and singletons with no structural partner. Required outcome: ≤ 10% of kind-shuffled pairs cluster, ≤ 15% of degree-shifted.

**Null model.** Random systems matched to the fixture degree and arity distribution. The miner's cluster rate must exceed the null by a margin fixed at 2× before the run.

**Budgets.** Permutation cap n ≤ 8; refinement pruning above; 5 s wall clock per system; 200 cluster cap; 10⁵ table evaluations for the polyhedral path.

**Non-triviality thresholds.** < 4 nodes reject; automorphism-invariance > 0.5 reject; single-member-reproduces-all reject. All three frozen numerically.

**Stop rules.** Any of: > 25% of fixtures failing canonicalization, bit-stability below 100%, or the null model within 1.5× — stop and report rather than tune.

**Deviation policy.** Deviations recorded in a dated amendment before the affected run, in the existing `prereg_*_amendment.md` form. Post-hoc numbers labelled exploratory and excluded from the primary analysis.

## A.2 Bit-stability test plan

Ten tests. The first six are pass/fail and block the run.

| ID | Test | Pass condition |
|---|---|---|
| T-BS1 | 10 random relabelings per fixture | one identical ID across all 10, every fixture |
| T-BS2 | reversed variable order (worst case for lexicographic least) | identical ID |
| T-BS3 | separate processes, `PYTHONHASHSEED` in {0, 1, 12345} | identical ID |
| T-BS4 | independent second implementation, different language | identical ID on all fixtures |
| T-BS5 | scaling by k ∈ {2, 3/7, −5} | identical ID |
| T-BS6 | scaling *sensitivity*: pairs differing only in coupling ratio | distinct IDs (guards over-merge) |
| T-BS7 | polyhedron canonicalizer vs vector-field namespace | no cross-namespace ID collision |
| T-BS8 | idempotence: canonicalize(canonicalize(x)) | equals canonicalize(x) |
| T-BS9 | orbit completeness at n ≤ 4: brute-force the full orbit | returned representative is the true lexicographic least |
| T-BS10 | 8 threads, same fixtures concurrently | identical IDs, no shared mutable state |

T-BS4 is the one that catches real bugs, and it is the same discipline `test_cmx.py` applies to the integer mixer across `-O0`/`-O3`/WebAssembly. The second implementation is written from the specification, not ported.

**Collision handling.** Store full canonical forms alongside hashes for the whole fixture set. A hash collision is then detectable rather than silent, and the collision rate is reported.

**Regression.** All ten tests become permanent CI gates. A change to the canonicalizer that breaks any of them fails CI regardless of mining performance.

---

# Part B — Adversary generator: enumeration and budget schedule

## B.1 Contract

Input: a conjecture as (antecedent set A, consequent c). Output: either a certified countermodel, or `EXHAUSTED(n)` (proven none at size n), or `BUDGET_SPENT`. The three are distinct and never conflated — a solver timeout is not evidence.

## B.2 Tiers

| Tier | Method | Cap per conjecture | Verdict available |
|---|---|---|---|
| 1 | exhaustive, n = 1–3, symmetry-reduced | 50,000 tables | `EXHAUSTED` at n ≤ 3, or witness |
| 2 | SMT encoding of (⊨ A ∧ ⊭ c) at n = 4, symmetry-broken | 20 calls, 2 s each | witness or `BUDGET_SPENT` |
| 3 | sampling, n = 5–6, A-filtered rejection | 10⁴ draws | witness or `BUDGET_SPENT` |

Tier 1 is the only one that can return `EXHAUSTED`. Tier 2 and 3 are never reported as proof of absence.

**Symmetry reduction at Tier 1.** Enumerate operation tables for fixed n and k, canonicalize under the S_n carrier action, dedupe by canonical hash using the Part A machinery. For a single binary operation at n = 3 this is 3⁹ = 19,683 tables reduced to roughly 3,300 classes; at n = 4 the full space is 4.29 × 10⁹ and unreachable, which is why Tier 2 exists.

**Table canonicalization** uses its own hash namespace, for the same reason polyhedra do.

## B.3 Load-bearing clause extraction

Every witness is post-processed: minimize A by deletion while the witness still falsifies c. The surviving subset is the *load-bearing antecedent*, and it is reported with the witness. A conjecture whose countermodel needs only 1 of 5 antecedents is a much sharper finding than one needing all 5, and it feeds the proposer directly.

## B.4 Certification

Any witness goes through the existing Lean finite countermodel certificate path: instantiated, every candidate axiom and the falsified consequence checked by the kernel. An uncertified witness is a candidate witness and does not score.

## B.5 Independence and freeze

Written in C or Rust, not Python. Different author. No read access to proposer training traces. Generator version frozen and hash-pinned per study; the proposer may not read its source. Seed space split: development seeds and frozen study seeds are disjoint sets.

## B.6 Budget reporting

Every survival reports: tier reached, tables or calls or draws consumed, and total models examined. "Survived 1,200 models" and "survived 200,000" are different claims and the score weights them differently.

## B.7 Scoring

Pre-registered asymmetric weights, following the counterfeit campaign's shape: false admit −19, true keep +1, certified-witness-without-load-bearing-clause scored as a partial (0.5 of a full kill). Minimum-keep floor required, so a proposer cannot win by admitting nothing.

---

# Part C — MDL cost model and anti-gaming constraints

## C.1 Cost model

Node count with per-symbol priors: variable leaf 1, constant 1, existing function symbol 2 + arity, new definition symbol 3 + arity, quantifier 4, connective 1. Statement cost is the sum. Definition cost is body cost plus declaration.

ΔDL(D) = cost(D) + Σ over F(D) of [cost(s | D) − cost(s)]. Admit only on ΔDL < 0.

The cost model is frozen and hash-pinned per study. Two frozen variants are maintained for the overlap audit (C.9).

## C.2 Gate ordering

Counterintuitive and deliberate: the **depth test runs before the ΔDL test**, so a definition cannot buy admission with a large negative DL and no depth reduction. That ordering is the single most important anti-gaming measure in this spec.

```
candidate def
   │
   ├─► G1 arity ≤ 3, body depth ≤ 6, no self-reference ────── reject
   ├─► G2 family |F| ≥ 3 with ≥ 2 distinct hole instantiations ─ reject
   ├─► G3 family pairwise non-equivalent (existing primitives) ─ reject
   ├─► G4 median statement depth must DROP ────────────────── reject   ◄── before DL
   ├─► G5 no re-encoding: cost(body) < total cost of occurrences ─ reject
   ├─► G6 ΔDL ≤ −max(4, 0.15 · cost(D)) ──────────────────── reject
   └─► G7 used by ≥ 2 statements in the same cycle ───────── accept provisionally
                                                              │
                                                              ▼
                                            transfer test on disjoint corpus
                                              pass → admit · fail → retire + blame strategy
```

## C.3 The anti-gaming rules, with reasons

| Rule | What it stops |
|---|---|
| frozen cost model | tuning the metric to the candidates |
| family floor ≥ 3, ≥ 2 instantiations | single-use let-bindings dressed as definitions |
| pairwise non-equivalence in the family | one statement counted five times |
| depth before DL | conjunction-packing at low depth |
| no re-encoding | packing where the body is longer than what it replaces |
| margin floor | marginal definitions that flip sign with corpus edits |
| no self-reference | recursive definitions in v1 (out of scope, not silently allowed) |
| live-definition cap (40) | inflation; forces choice |
| ≤ 5 new definitions per cycle | signature flooding |
| reuse within cycle | symbols nothing calls |
| transfer to two disjoint corpora | definitions that only fit their own corpus |
| blame recorded against generation *strategy*, not just the definition | repeated failures of one anti-unification variant going unnoticed |

## C.4 What MDL cannot police

Semantic interest. A definition can be compressive, depth-reducing, and boring. Only the transfer test and the out-degree it later earns on the implication lattice catch that, and both are lagging indicators. This is stated in the preregistration as a known limitation rather than papered over.

## C.5 Cost-model audit

Every full cycle, run the loop under both frozen cost models and require the surviving definition sets to overlap ≥ 60%. Below that, the cost model is doing the work rather than the corpus, and the cycle is marked suspect.

## C.6 Acceptance

On the held-out statement corpus: mean statement length falls **and** the count of derivable consequences does not fall. Both directions. Failing either rejects the cycle, not just the definition.

---

## Kill criteria across all three

Abandon or reset if: bit-stability below 100% after two repair attempts; the miner's null-model margin below 1.5×; the adversary generator's Tier-1 `EXHAUSTED` rate above 80% (nothing to find); or definition transfer below 20% over three cycles (the vocabulary is not generalizing and the loop is just renaming).

## Sequencing

A → B → C, each with its own frozen preregistration. B's fixture set depends on A's cluster output, so B cannot be registered before A's primary analysis closes.

Want me to draft the actual preregistration documents, the independent canonicalizer specification for T-BS4, or the Lean importer changes for definition-as-`def`?````

## 3. Independent canonicalizer specification (T-BS4), version 1

````text
# Independent canonicalizer specification — T-BS4

## Purpose and independence rules

T-BS4 exists to catch spec-violating behavior that a single implementation hides behind its own consistency. It is a second implementation of the canonical form, written from this document alone.

Five rules, all blocking:

1. **Written from spec, not ported.** The author may not read the reference source until their implementation passes the worked examples below.
2. **Different language, different runtime.** The reference is Python; the independent one is Rust in axiom-gtc, no Python bindings in the test path.
3. **No shared code.** Not a crate, not a generated table, not a shared constant module.
4. **Symbol table typed twice.** Both hand-typed from this document and diffed by byte comparison. A generated table is a single point of failure.
5. **Disjoint development fixtures.** The two implementations share no fixture until the frozen set is reached.

Author signs a declaration in the PR: language, spec version hash, and confirmation that the reference source was unread.

## The canonical form

The canonical form of a system $S$ over $n$ variables with terms $t_1 \dots t_m$ is the byte-lexicographic minimum over the orbit of $S$ under variable permutation $\sigma \in S_n$.

### Normalization

For a given permutation, normalization is: find the **leading nonzero coefficient** in fixed traversal order — term index ascending, then variable index ascending within the term — and divide every coefficient by it. The leading coefficient is therefore always exactly $+1$.

Sign is absorbed by this rule, so the orbit is $n!$ and not $2n!$. Do not normalize to $|1|$ and keep a sign branch; that is a deviation.

Coefficients are exact reduced fractions $p/q$ with $q > 0$ and $\gcd(p,q) = 1$. No floating point anywhere, including in intermediate steps.

### Term ordering

Before serialization, terms are sorted ascending by their own serialized form. Factor lists within a monomial are sorted by variable index. Both orderings are total and content-derived, so they cannot change the minimum.

### Serialization

```
"SKEL1" <kind:u8> <n:u8> <term> "|" <term> ... 
term   := <p> "/" <q> "*" <factor> ("*" <factor>)*
factor := "x" <index:decimal> "^" <exponent:decimal>
```

Unsigned bytes only. No whitespace, no locale, no Unicode. Comparison is byte-lexicographic; a proper prefix sorts first.

### Digest

`BLAKE3("SKEL1\0" || kind || n || canonical_bytes)`. Domain separation on the magic and kind prevents cross-namespace collision.

### Worked example — hand-computable, both implementations must reproduce it

$n = 2$, single term $2x_1 + 3x_2$.

- Identity: normalize by 2 → `1/1*x1^1|3/2*x2^1`
- Swap: $2x_2 + 3x_1$, normalize by 2 → `1/1*x2^1|3/2*x1^1`

Compare at byte 4: `1` against `2`. Identity wins.

**Canonical form:** `1/1*x1^1|3/2*x2^1`

Two further worked examples are in the spec appendix, one with three terms and one degenerate single-variable case. All three are checked before any fuzzing.

## Interface

Both implementations expose exactly:

```
canonicalize(bytes) -> bytes
orbit_size(bytes) -> u32
canonical_sha(bytes) -> [u8; 32]
explain(bytes) -> (sigma: [u8], lambda_num: i64, lambda_den: u64)
```

`explain` returns the permutation and the scaling that produced the canonical form. It is not used in scoring, only in divergence minimization.

## Correctness oracle

Independent of both implementations:

- **Orbit brute force at $n \le 4$.** Enumerate the full orbit, confirm the returned form is the true minimum. This catches a shared wrong spec, which agreement between two implementations never will.
- **Reachability check.** Given a claimed canonical form and a system, recover $\sigma$ by matching variable positions in the serialization, then verify $\lambda$ is consistent across all coefficients. A form not in the orbit fails without any search.
- **Idempotence.** `canonicalize(canonicalize(x)) == canonicalize(x)`.

## Differential fuzzing

| Class | Generator | Count |
|---|---|---|
| A | random systems, fixture degree and arity distribution | 400,000 |
| B | maximum-symmetry: all coefficients equal, all-equal terms | 200,000 |
| C | degenerate: $n=1$, single nonzero term, all-zero, negative leading | 200,000 |
| D | single mutation: one coefficient perturbed, one term transposed | 200,000 |

Seeds frozen before the run. Comparison is on **bytes, not digests** — a hash collision would otherwise hide a difference.

## Divergence handling

Any divergence is a hard fail for both implementations. Procedure: delta-debug to the smallest differing system, add it to a permanent fixture set, record which implementation was right and against which oracle, and only then repair. Never repair the one that "looks wrong" without recording the verdict — that is how a spec bug becomes two.

## Role swap

Independence is a property of the pair and it is consumed by adoption. If the axiom-gtc implementation becomes NNPS's production path, the Python one remains the checker and the roles invert. If both become production in different code paths, a third implementation is required, in a third language, by a third author.

## Limits

**A shared bug in this document is the failure mode neither implementation catches.** The $n \le 4$ orbit oracle and the hand-worked examples are the only defenses, and they only cover the small cases. Any change to this spec requires re-running the worked examples by hand.

The fuzz classes A–D are matched to the fixture distribution and will under-sample systems unlike them. Coverage of the canonicalizer is not coverage of the miner.

Budget: the full orbit at $n = 8$ is 40,320 serializations per system. The refinement-pruned path above $n = 8$ is **not** covered by T-BS4 and needs its own oracle, since pruning is where an implementation can silently return a non-minimal form.

Want me to write the spec appendix with the remaining worked examples, the pruning-path oracle, or the CI wiring and divergence ledger?````
