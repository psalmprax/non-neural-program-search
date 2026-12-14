# SCIENTIA-X: first implementation increment

## Purpose and boundary

SCIENTIA-X is being built as an independent, multi-strategy scientific discovery architecture inside the `non-neural-program-search` repository. It is not a replacement for NNPS's existing program-search system or `scientific_search.py`, and it is not coupled to APEDP-X. APEDP-X remains an independently maintained referee that may later consume versioned evidence packages through an explicit interface.

This first implementation is deliberately narrow: it provides a durable competing-hypothesis archive, categorical predictive likelihoods, expected-information-gain experiment ranking, Bayesian updates from observed outcomes, and a tamper-evident SQLite event ledger. It does not claim a new scientific discovery, causal identification, global optimality, or validated superiority.

## Implemented primitives

- **Hypothesis**: stable identifier, human-readable statement, explicit positive prior, and provenance metadata.
- **Experiment**: cost and a predictive categorical likelihood distribution for every registered hypothesis. Measurement noise must be represented in these distributions; all hypotheses must use the same outcome set and each distribution must normalize.
- **Experiment selection**: expected information gain in bits, expected posterior entropy, and information gain per declared cost. Ties are deterministic. Zero-information experiments are not selected by default.
- **Observation update**: Bayes' rule is applied only after an actual outcome is supplied. Outcomes impossible under every current hypothesis are rejected without changing the posterior. Observation identifiers prevent accidental double counting.
- **Evidence ledger**: SQLite transaction ordering, immutable-row triggers, canonical JSON payloads, and a SHA-256 hash chain. It detects ordinary data alteration and chain breaks; it is not protection against a privileged owner replacing the database or removing triggers. The whole chain is checked when a ledger is opened, on `verify()`, and before a read or an append whenever SQLite reports a change that was not the ledger's own last append. A change written into the file behind SQLite's back while a ledger is open is therefore found at the next opening or `verify()` ([`check_242bc30.md`](check_242bc30.md), section 13).
- **Recovery**: a new archive instance replays registration and observation events and checks the recorded posterior against a fresh calculation.
- **Concurrent archives**: writes based on a stale posterior raise `LedgerConflictError` without appending; reopen the archive to replay the latest observations before retrying.

The posterior is conditional on the hypotheses and likelihood model supplied by the caller. A high posterior is not a proof, a discovery verdict, or permission to stop considering omitted hypotheses. A domain-specific independent referee remains necessary.

## First experiment contract

For hypotheses `H_i` with current probabilities `p_i`, candidate experiment `e`, and possible outcomes `y`, each adapter supplies `P(y|H_i,e)`. The system computes:

`P(y|e) = sum_i p_i P(y|H_i,e)`

`P(H_i|y,e) = p_i P(y|H_i,e) / P(y|e)`

Expected information gain is:

`EIG(e) = H(H) - sum_y P(y|e) H(H|y,e)`

It is measured in bits. The initial selector ranks `EIG(e)/cost(e)`. Cost is a declared scalar supplied by the domain adapter; it is not yet a multi-resource cost model. This is a categorical Bayesian design baseline. Continuous and censored observations, correlated likelihood parameters, automatic persistence of uncertain-likelihood state, and robust/minimax design remain later work. Adaptive multi-step categorical planning and Dirichlet likelihood-parameter uncertainty have since been implemented, with their own narrow synthetic acceptance tests.

## Research foundations and their roles

These sources motivate specific mechanisms; they are not claims that SCIENTIA-X reproduces or exceeds the cited systems.

| Source | Role in this implementation or planned design | Classification |
|---|---|---|
| Shannon, *A Mathematical Theory of Communication* (1948), [DOI](https://doi.org/10.1002/j.1538-7305.1948.tb01338.x) | Entropy as a quantitative measure of uncertainty | Foundational method |
| Lindley, *On a Measure of the Information Provided by an Experiment* (1956), [DOI](https://doi.org/10.1214/aoms/1177728069) | Expected information as a criterion for experiment choice | Foundational method |
| Chaloner & Verdinelli, *Bayesian Experimental Design: A Review* (1995), [DOI](https://doi.org/10.1214/ss/1177009939) | Bayesian design, predictive distributions, expected utility and uncertainty in experiment design | Foundational method/review |
| Dechter et al., *The Exploration-Compression Algorithm* (IJCAI 2013), [paper](https://www.ijcai.org/Proceedings/13/Papers/196.pdf) | Non-neural search/learning loop and reusable abstractions | Related search architecture |
| Ellis et al., *DreamCoder* (PLDI 2021), [paper](https://arxiv.org/abs/2006.08381) | Joint improvement of a search guide and a reusable program library | Related discovery architecture; neural guide |
| Haber & Stornetta, *How to Time-Stamp a Digital Document* (1991), [DOI](https://doi.org/10.1007/BF00196791) | Historical precedent for cryptographic chaining of timestamped records; SCIENTIA-X uses a simpler local hash chain | Provenance/integrity precedent |
| AlphaTensor, [paper](https://www.nature.com/articles/s41586-022-05172-4), and AlphaDev, [paper](https://www.nature.com/articles/s41586-023-06004-6) | Examples for later algorithm-discovery benchmarks and challenger design | Measurement/benchmark inspiration |

The repository's broader source inventory is in [`docs/prior_work.md`](prior_work.md), and the earlier NNPS shared-adapter boundary is in [`docs/scientific-platform.md`](scientific-platform.md). The source inventory should be expanded only with a documented mechanism, a testable hypothesis, or a benchmark role for each source.

## Independence and interfaces

- No imports from `nnps`, APEDP, or another proposer are required by `scientia_x`.
- The module does not execute experiments, certify candidates, or promote scientific claims.
- Domain proposers will later implement adapters that emit hypotheses and experiment likelihoods using a versioned schema.
- A future APEDP-X bridge must be one-way evidence exchange: it may submit immutable evidence records for independent assessment but may not alter the archive, proposer state, or referee rules.

## Validation included in this increment

Synthetic tests cover exact and noisy discrimination, EIG ranking, cost filtering, deterministic ties, posterior updates, impossible observations, duplicate-observation protection, immutable SQLite records, hash-chain tampering, persistence/replay, and malformed/non-finite inputs. Passing these tests validates the software contract on controlled examples only. It does not establish that the likelihoods supplied by a real scientific adapter are calibrated.

## First registered experiment-selection benchmark

The next increment is specified by the protocol in [`docs/prereg_scientia_x_001.md`](prereg_scientia_x_001.md) and implemented in `src/scientia_x/benchmark.py`. It compares EIG, random selection, a fixed predeclared schedule, and a posterior predictive-mean residual-reduction proxy. Two conditions separate ordinary binary partition tests from tests in which hypotheses have different outcome distributions but the same conditional mean. The benchmark fixes its seed, number of trials, cost budget, metrics and interpretation boundaries before running. Core CI executes it and uploads a machine-readable report.

The mean-residual policy is deliberately described as a conditional-mean proxy, not a fully general residual-based design method. The equal-mean condition tests one specific weakness of mean-only criteria; it cannot establish a general advantage for EIG.

## Adaptive multi-step experiment planning

The archive now includes `plan_adaptive_experiments`, an exact bounded dynamic
program over experiment choices and possible categorical outcomes. It
minimizes expected terminal posterior entropy subject to a pathwise scalar
cost budget, permits early stopping, never repeats an experiment on a path,
and returns a conditional policy tree. Deterministic tie-breaking uses
expected cost and experiment identifier. If the search-node cap is exceeded,
the planner returns `UNRESOLVED_SEARCH_BUDGET` without exposing a partial
policy. The plan inputs, outcome, expected metrics and policy digest are
recorded in the append-only evidence ledger; plan events do not change the
posterior and are ignored during posterior replay.

The deterministic counterexample benchmark is specified by the protocol in
[`docs/prereg_scientia_x_002.md`](prereg_scientia_x_002.md). It contrasts
exact lookahead with receding one-step EIG-per-cost on a four-hypothesis
fixture where the best follow-up depends on the first observation. It is a
software-contract example, not a general claim that exact lookahead is better
for large or real scientific problems. Exponential state growth remains a
hard practical limit, and the planner must abstain at its configured cap.

## Likelihood-parameter uncertainty

`src/scientia_x/uncertainty.py` adds Dirichlet posterior models for
hypothesis-conditional categorical likelihoods. It reports posterior-predictive
means and variances, returns conjugate updates as new model values, and samples
likelihood parameters to estimate a posterior distribution over conditional
EIG. A configurable lower-quantile EIG-per-cost ranking provides a
conservative heuristic alongside the original fixed-likelihood selector.

The model assumes independent Dirichlet likelihood vectors per hypothesis and
a shared categorical outcome support. Its EIG quantiles are posterior
uncertainty summaries, not frequentist confidence intervals or minimax
guarantees. Concentrations must be supplied from a prior and calibration
evidence; the code does not autonomously calibrate an adapter. The caller
separately updates the hypothesis posterior using
`predictive_experiment()` and carries forward hypothesis-conditional
likelihood updates from `observe()`. Continuous outcomes, correlated
likelihood parameters and automatic persistence/replay of the uncertain
likelihood state remain outstanding.

The deterministic stress benchmark is protocol
`SCIENTIA-X-BENCH-003`. It contrasts an uncalibrated high-variance model with
a strongly calibrated model whose posterior predictive mean is informative.
The lower-quantile selector must prefer the calibrated model, without treating
the result as evidence of real-world calibration.

## Hypothesis lineage and transformation provenance

The lineage increment adds an append-only derivation DAG over registered hypotheses.
Each transformation record retains its source and target hypothesis IDs, operator
label, input and output representations, canonical SHA-256 digests, and metadata.
The graph rejects unknown hypotheses, duplicate sources, self-edges, and any edge
that would introduce a directed cycle. Transformation writes use an expected-latest
ledger hash so a stale lineage instance fails closed rather than validating against
an obsolete graph.

Equivalence is deliberately separate from derivation. A proposer may record an
equivalence claim together with a machine-readable certificate and its digest, but
the claim is always stored as UNVERIFIED. It does not merge hypotheses, alter
posterior probabilities, or authorize scientific promotion. A future domain
adapter must independently check the certificate using an appropriate exact or
numerically bounded verifier and record its result through a separately governed
verification interface.

The lineage graph and certificates are provenance infrastructure, not proof that
the recorded transformation is semantics-preserving. The current representation
digest confirms byte-for-byte canonical JSON identity only; it does not establish
mathematical equivalence. Tests cover replay, graph acyclicity, stale concurrent
writers, and the non-promotion rule for equivalence claims.


## Independent proposer API and initial search strategies

The first proposer increment adds a versioned, domain-neutral interface. A
`DiscoveryProblem` contains only immutable training observations, input
variables, and provenance metadata; there is no held-out-data field. Each
`DiscoveryProposer` returns a `ProposalBatch` with the API version, problem
and proposer identifiers, seed, hard evaluation budget, actual number of unique
program evaluations, stop reason, and candidate provenance.

Three independent non-neural strategies now implement that contract:

- **Size-ordered symbolic enumeration** generates canonical expression trees
  by increasing node count.
- **Random program sampling** supplies an unguided search control.
- **Evolutionary program search** uses a bounded population, tournament
  selection, subtree mutation, and subtree crossover.

The initial shared grammar is intentionally bounded to variables, integer
constants, and binary arithmetic. Candidates retain their immutable tuple
representation, canonical expression text, SHA-256 digest, training-only
mean-squared error, complexity, proposer identity, seed, and evaluation
index. A candidate can be converted into a `Hypothesis` for the shared
archive, but doing so does not set a posterior, establish equivalence, or
promote the candidate as scientifically valid.

The first head-to-head study is specified by the protocol in
[`docs/prereg_scientia_x_proposers_001.md`](prereg_scientia_x_proposers_001.md).
All proposers receive identical training data and a 4,000-unit static
interpreter-work cap on each of six synthetic equation families and three
replicates, with a separate 1,000-candidate safety ceiling. One work unit
charges one AST node for one training row. This is a deterministic static
work proxy, not a measurement of CPU cycles, wall-clock time, or energy.
The benchmark ranks the selected candidate using training error only; the
holdout data is used only for forward evaluation. It records both top-ranked
forward accuracy and whether the exact generating expression was emitted.
The latter is an evaluator-only coverage diagnostic, not a selection signal.

This is an initial implementation, not a general discovery result. The grammar
does not yet include units, dimensional constraints, domain-specific operators,
symbolic identities, interval semantics, noisy likelihood models, or generated
experiments. There is also no claim that any proposer is superior: strategies
are compared under matched static AST-work budgets, and complementary candidate
coverage is retained as a separate outcome.


## Exact polynomial-equivalence verification

The first independent domain verifier is
`scientia_x.verification.verify_polynomial_equivalence`. It normalises
expressions into sparse multivariate polynomials with exact rational
coefficients. The supported grammar is variables, integer constants,
addition, subtraction, multiplication, and division by a non-zero constant.
The checker can therefore verify identities such as
`x*x - y*y == (x+y)*(x-y)` without floating-point tolerances.

The checker returns one of three outcomes:

- `VERIFIED_EQUIVALENT`: the exact normal forms are identical.
- `NOT_EQUIVALENT`: the exact polynomial normal forms differ.
- `UNRESOLVED`: an expression is outside the supported grammar, including
  division by a variable expression.

`verify_and_record_equivalence_claim` reads the AST representations bound to
the stored hypothesis provenance, checks that their canonical expression
digests match, then appends a separately hash-chained verification receipt.
`load_equivalence_verification_receipts` replays and validates those receipts.
The original proposer-created equivalence claim remains `UNVERIFIED`; the
receipt does not merge hypotheses, change their posterior, or adjudicate a
scientific discovery. The checker proves polynomial identity only over its
stated unconstrained rational-polynomial domain. It does not account for
physical units, domain constraints, singularities beyond constant division,
or equivalence of arbitrary scientific mechanisms.


## Persistent proposal and validation memory

`scientia_x.memory.ProposalMemory` is separate from the Bayesian
`HypothesisArchive`. It appends complete versioned proposal batches to the
same hash-chained evidence ledger, including batches with no valid candidates
or searches that stopped at a resource cap. It retains each candidate's
problem-scoped identity, canonical expression and AST representation,
expression digest, variable universe, training-only score, proposer, seed,
evaluation index, and batch provenance.

Repeated observations of the same candidate from different proposers are
deduplicated in the candidate catalogue while all proposer occurrences remain
available as separate lineage records. A conflicting expression or
representation under the same problem-scoped candidate ID fails closed.

Independent validation results are recorded as separate events with an
evaluator ID, protocol ID, replicate ID, dataset digest, outcome,
and metric values. Raw holdout observations are not stored by this layer.
Validation receipts do not modify proposal batches, candidate expressions,
the active hypothesis set, or its posterior. Replay is chronological, so a
validation receipt cannot refer to a candidate first archived later. This
provides a persistent search-history substrate; automatic feedback policies
and cross-task meta-learning remain separate, not yet validated capabilities.


## Adaptive proposer compute allocation

`scientia_x.allocation.AdaptiveComputeAllocator` implements sequential
Beta-Thompson allocation over the existing proposer IDs. It chooses one
static-work tranche at a time, requires a configurable minimum number of
exploration tranches per proposer, then samples each proposer's success
probability from a Beta posterior and allocates the next tranche to the arm
with the largest sample.

The reward channel is restricted to independent validation receipts in
`ProposalMemory`. Each allocator instance is bound to an explicit
`context_id` (for example, one declared task family); a validation receipt
must carry the same `allocation_context_id` in its details. Callers specify an
approved protocol ID and may allow-list evaluator IDs. Results from other task
strata cannot contaminate this allocator's posterior. PASS increments
successes; FAIL increments failures; INCONCLUSIVE is retained but does not
change the Beta posterior. A candidate is credited only when its persistent
proposal history identifies exactly one proposer origin. Candidates generated
by multiple proposers are excluded from proposer-specific credit rather than
arbitrarily attributing the result. Receipt digests prevent repeat ingestion.

The controller returns the proposer ID and reserved work units for the next
tranche. The caller can supply `memory` and a stable `run_id` to
`next_chunk`; this appends the allocation decision to the hash-chained ledger
before the selected proposer is run. Each decision records its task context,
policy, seed, decision index, available and reserved work, selection mode,
posterior parameters, and Thompson sample. The memory layer verifies the
decision digest, event identity, and contiguous per-run/per-context sequence.
Every decision also carries a digest of the complete allocator configuration:
ordered proposer IDs, task context, chunk size, exploration floor, Beta prior,
seed, and policy ID. Replay refuses a changed configuration rather than
silently resuming with different allocation semantics.

After a restart, construct a fresh allocator with the original proposer set,
task context, seed, and policy configuration. First call `learn_from_memory`
to rebuild the Beta posterior from the approved validation receipts, then call
`restore_allocation_history(memory, run_id=...)` to restore allocated work,
exploration counts, and the next decision index. Thompson draws use a
deterministic per-decision seed derived from the allocator seed, task context,
policy ID, and decision index. Thus the next choice is reproducible when the
same validated evidence and allocation history are replayed. A run's
allocation decisions are append-only and cannot be overwritten by a proposer.

This is sequential feedback with an auditable decision history, not a
one-shot allocation plan. The decision log is separate from validation
receipts: a reserved tranche does not count as a success or failure.

The first registered study is
[`docs/prereg_scientia_x_allocation_001.md`](prereg_scientia_x_allocation_001.md).
It compares adaptive Thompson allocation against fixed equal allocation and
an oracle diagnostic over three synthetic stationary Bernoulli environments.
The policies receive identical per-arm reward streams and exactly the same
12,000 static-work units per run. It is a policy-mechanics experiment, not
evidence of an advantage on real scientific discovery tasks. The registered
static-work unit excludes proposer-side generation and other search-control
overhead, so actual runtime efficiency remains a separate measurement target.

## Adaptive compute-allocation results

The refreshed simulation report is
[`docs/results_scientia_x_allocation_001.md`](results_scientia_x_allocation_001.md).
On the configuration-bound, deterministic-per-decision implementation
validated at commit `8fdd959`, adaptive-minus-equal simulated discovery gains
were +0.455 in the near-equal environment, +7.660 in the random-dominant
environment, and +8.185 in the symbolic-dominant environment. All three paired
95% bootstrap intervals were above zero. These results validate allocation
policy mechanics in the registered Bernoulli simulator only; they do not
establish gains on actual proposer executions or real scientific tasks.


## Actual-proposer adaptive allocation benchmark

The first real-proposer benchmark is complete and reported in
[`docs/results_scientia_x_real_allocation_001.md`](results_scientia_x_real_allocation_001.md).
Both policies completed all 144 paired tasks and reserved the same 72,000
static-work units. Adaptive Thompson produced 11 forward-test passes versus
8 for fixed equal allocation (7.64% vs 5.56%), but the paired 95% bootstrap
interval for the +2.08 percentage-point difference was -2.78 to +6.94 points.
The interval includes zero, so this run does not establish a performance win.
Both policies had low success, and no proposer batch was empty.

The result also confirms that the implementation can direct real proposer calls
and update a task-family-scoped allocator from independent forward-test
receipts. The experiment launches a fresh proposer call for each task; it does
not resume an evolutionary population across tranches. The next steps are
additional prospectively frozen replicates, evolutionary checkpoint/resume,
larger/domain-specific grammars, and measurement of CPU time and proposer-side
search overhead. Until repeatable improvement is established, fixed equal
allocation remains the appropriate default.

The next registered experiment is
[`docs/prereg_scientia_x_real_allocation_001.md`](prereg_scientia_x_real_allocation_001.md).
Unlike the Bernoulli policy simulator above, it invokes the actual symbolic,
random-program, and evolutionary proposers on the same six synthetic equation
families and identical task splits for both policies.

Each task gives the proposer ten training observations and reserves 24
independently generated forward-test observations for the evaluator. The
proposer returns candidates ranked using training error only; the evaluator
scores the top-ranked candidate on the hidden forward set and appends a
protocol/evaluator/dataset-bound validation receipt. The adaptive allocator
has a distinct context per equation family, enforces an exploration floor,
and learns before the next task. The fixed baseline allocates round-robin to
the three proposers over the same tasks. Each task launches a fresh proposer
call; this experiment does not checkpoint or resume an evolutionary population
across tranches. It tests allocation across independent task replicates within
a task family, not uninterrupted search on one evolving problem.

Every proposer call receives a 500-unit static AST-work cap and a separate
1,000-evaluation safety cap. The report distinguishes reserved work from
actual work consumed; unused reserved work is not silently reallocated.
Exact polynomial equivalence of the selected candidate is a diagnostic only
and does not change validation or selection. No oracle arm is used because
actual proposer success probabilities are unknown before the experiment.

This is still a synthetic symbolic-regression experiment, not evidence of
general scientific discovery. The results must be reported with per-family
outcomes, paired uncertainty intervals, actual work consumption, and
inconclusive-search rates. Adaptive allocation should be retained only if it
reliably improves held-out proposer outcomes over fixed equal allocation.


## Resumable evolutionary proposer checkpoints

`EvolutionaryProgramProposer.propose_resumable` continues a population-based
search across separately budgeted tranches. Its checkpoint binds the search
to the exact problem ID, training observations, proposer grammar, population
size, RNG algorithm, and seed. It preserves RNG state, the evaluated-expression
set, the current fitness-ranked population, cumulative evaluation/work
accounting, the cumulative attempt allowance, and a candidate generated but
not yet affordable in the current tranche.

Checkpoints have a versioned JSON representation and a SHA-256 integrity
digest. They can be saved and restored through
`ProposalMemory.save_evolutionary_checkpoint` and
`ProposalMemory.load_latest_evolutionary_checkpoint`. A checkpoint from a
different training problem, grammar, population configuration, or seed is
rejected. A pending expression is processed before any new random variation
after restart, preventing a tranche boundary from silently dropping it.

The `SCIENTIA-X-EVO-RESUME-001` protocol compares four serialized
tranches against one uninterrupted run using identical aggregate evaluation
and static-work budgets. Its acceptance criteria concern exact candidate-set,
checkpoint-state, and resource-accounting parity. It does not claim better
discovery quality. The existing actual-proposer allocation study used fresh
proposer calls and remains a valid historical result for that protocol; a
resumed-versus-fresh allocation comparison requires its own independent study.


## Continuous and censored likelihood inference

The continuous inference path is implemented in
`scientia_x.continuous`. Each hypothesis-conditional scalar Gaussian
likelihood uses a weighted particle approximation over `(mean, log_sigma)`.
Particles are sampled from a bivariate normal with a full covariance matrix,
so uncertainty and dependence between the predicted mean and measurement
noise are retained jointly.

An exact measurement updates particle weights using its Gaussian density.
A censored report updates them using the integrated Gaussian probability
mass over the reported interval. The associated hypothesis posterior is
updated using each hypothesis's particle-integrated predictive density or
interval mass. Continuous expected information gain is estimated by
prior-predictive Monte Carlo and accounts for the instrument's censoring
limits.

`ContinuousInferenceArchive` appends a model-registration event and
observation events to the shared hash-chained ledger. Each observation event
binds the previous posterior digest, reported measurement, log evidence, the
post-update joint-state digest and, since 9 December 2026, the state the
observation produced. Reopening the ledger checks every event against a fresh
computation and continues from the recorded state; the section "Replaying
continuous inference" below gives the rules. Duplicate observation IDs are
idempotent only for identical data; stale writers are rejected.

This is a parallel continuous inference path; it does not silently reinterpret
or mutate the categorical `HypothesisArchive`. Both can use the same ledger
with their own event types.

**Important approximation limits:** particle conditioning is importance
reweighting without rejuvenation. Effective sample size is exposed and must be
monitored; severe particle degeneracy requires recalibration or a future
rejuvenation method. The current model is scalar Gaussian with uncertainty over
mean and log standard deviation. It does not yet support multivariate
correlated residuals, unknown covariance matrices, heavy-tailed likelihoods,
time series, or general censoring mechanisms. The Monte Carlo EIG standard
error is simulation error, not a robustness guarantee or model-calibration
claim.

The implementation and deterministic benchmark are registered in
[`docs/prereg_scientia_x_continuous_001.md`](prereg_scientia_x_continuous_001.md).
The benchmark validates exact/censored updating, correlated parameter
particles, finite EIG scoring, and replay; it is not evidence of discovery
superiority in a real scientific domain.



## Particle degeneracy diagnostics and exact-target rejuvenation

The continuous parameter-particle model now retains the original bivariate
Gaussian prior parameters and its complete exact/censored conditioning
history. It exposes a deterministic resample–move operation: systematic
resampling is followed by symmetric Gaussian random-walk Metropolis moves.
The acceptance ratio evaluates the original prior density multiplied by
every recorded exact-density or interval-mass likelihood contribution.
Proposals outside the supported log-standard-deviation interval are rejected.
This is target-based rejuvenation, not arbitrary Gaussian jitter.

`ContinuousInferenceArchive.rejuvenate_experiment` applies the seeded
operation to every hypothesis-conditional likelihood for one experiment and
appends a separately namespaced rejuvenation event. The event binds its
configuration, per-hypothesis acceptance/ESS/diversity diagnostics, prior
state digest, post-move state digest and the particles the moves produced.
Ledger replay reruns the same moves and compares diagnostics and particles
with the record ("Replaying continuous inference" below).

Continuous writes use a ledger-wide optimistic concurrency check, not only
the most recent continuous-observation event. An unrelated proposal,
validation or other namespaced event appended after an archive was opened
therefore makes that archive stale and forces a reopen before another write.

The particle-state serialization identifier is now
`gaussian-correlated-parameter-particles-v2`, because v2 stores the
initial prior parameters and complete conditioning history needed to define
the rejuvenation target. Older v1 continuous-inference registration ledgers
are rejected rather than silently interpreted as if they carried this
missing information; an explicit migration or reconstruction from the
original model specification is required.

The current implementation still uses a finite-particle approximation.
Uniform weights after resampling imply ESS equal to particle count by
construction; that does not prove posterior accuracy. The resampling and
Metropolis acceptance rates, unique-particle count and model parameters must
be monitored. Rejuvenation accuracy still requires comparison with independent
high-accuracy reference posteriors and calibration tests. Protocol
[`SCIENTIA-X-CONT-002`](prereg_scientia_x_continuous_002.md) tests the software
contract only; no scientific-performance superiority is claimed.

## Replaying continuous inference

Repaired on 9 December 2026. The diagnosis, the measurements and the scripts
behind every figure in this section are in
[`docs/check_242bc30.md`](check_242bc30.md).

**What went wrong.** Up to commit `72fdfb3` an observation or rejuvenation
event recorded only a fingerprint (SHA-256) of the state after it, taken over
every number at full precision, and replay demanded that the state it
recomputed have exactly that fingerprint. The C library's `exp`, `log`,
`erfc`, sine and cosine are not required to round the last bit the same way
everywhere, and glibc on x86-64 chooses between two sets of these routines by
processor. A ledger written on one machine could therefore be refused on
another although every number agreed to 16 digits. A first repair (commits
`590c440` to `242bc30`) recorded the state in each event but failed its own
test: loading a stored belief divided its weights by their sum a second time,
and when that sum is 1.0000000000000002 rather than 1 the division moves some
weights by one unit in the last place, so the loaded state no longer had the
recorded fingerprint.

**What an event records.** A state event records the numbers it computes and
nothing that follows from them. An observation event carries `state_after`
with the hypothesis posterior and, for each hypothesis, the particle weights
of the observed experiment. A rejuvenation event carries the rejuvenated
particles of each hypothesis. The rest of the state follows exactly from the
state before the event: an observation leaves particles and prior as they
were and adds its measurement to the conditioning history, and a rejuvenation
leaves prior and history as they were and makes the weights uniform. The
fingerprint in the event still covers every experiment in full. These events
have `schema_version` 2. Registration events did not change and keep
version 1.

**How replay checks an event.** Three things are checked, and they are kept
apart.

1. *The event is what was written.* The ledger's hash chain is verified
   exactly before any replay starts.
2. *The record is well formed and the fingerprint belongs to it.* The record
   must hold exactly the entries of its kind, one weight for each particle
   (or one particle for each weight), finite numbers, no negative weight, and
   weights that sum to one within 1e-12. The state rebuilt from the state
   before and the record must have exactly the fingerprint in the event.
3. *The recorded numbers are what the event produces.* Replay recomputes the
   update from the state it holds, or reruns the rejuvenation from its
   recorded seed and settings, and compares its own numbers with the recorded
   ones within the tolerance below.

The archive then continues from the recorded numbers and not from its own
recomputation. The next event therefore starts from the state its writer
started from, and round-off does not accumulate along the ledger.

**The tolerance.** `REPLAY_TOLERANCE` is 1e-12, taken relative to the natural
size of each quantity:

| Quantity | How the difference is measured |
|---|---|
| Hypothesis probabilities | share of the larger of the two values |
| Particle weights | total variation distance |
| Particle means | largest difference as a share of the largest mean in the belief, so the unit of measurement does not matter |
| Particle log standard deviations | largest difference as a share of max(1, largest magnitude) |
| Prior mean and covariance, cost, reporting limits | share of the larger of the two values |
| Conditioning history, identifiers, descriptions, counts | must be equal |

An observation is compared on its posterior and weights, a rejuvenation on
its particles and diagnostics, and a registration on every row of the table.

For an observation the tolerance is multiplied by one plus the largest
magnitude among the log evidence and the hypotheses' log predictive
likelihoods, because round-off in an exponential grows with the size of its
argument. For a rejuvenation it is multiplied by one plus the number of moves
per particle. Round-off between maths libraries is near 1e-15, so the
tolerance leaves about three orders of magnitude of room. A recorded state
whose weights were changed by one part in a billion is refused.

**Registration.** A caller rebuilds its model in its own process, where
particle draws and inputs such as `log(0.65)` can differ from the writer's in
the last bit. A model that agrees with the registered one within the
tolerance is accepted, and the archive starts from the registered numbers. A
model that differs by more raises `LedgerConflictError`, as before.

**Ledgers written before the repair.** Their state events have schema 1 and
no state. They are replayed as before: the recomputed state must have exactly
the recorded fingerprint. That holds where arithmetic matches the writer's
bit for bit. Elsewhere replay stops with an error that names the schema and
the reason, and nothing is rewritten. Events appended to such a ledger now
use schema 2. Two forms were written only by commits of the repair's pull
request that were never merged: schema 1 with a state attached (`590c440` to
`242bc30`) and schema 2 with the whole experiment in every event (`98c3659`
to `2a8c953`). Both are refused, and the error says which form it met.

**Before writing.** An event cannot be removed once written. Before recording
one, the archive rebuilds the experiment from the record it is about to
write, as a reader would, and refuses to write when the result is not equal
to the state it holds.

**Limits and costs.**

- A party able to rewrite the ledger together with its hash chain could move
  a state by up to the tolerance per event. The hash chain gives no protection
  against such a party in any case (see "Evidence ledger" under "Implemented
  primitives").
- A rejuvenation move is accepted or refused by a comparison, and round-off
  on another machine could in principle tip one. By estimate this happens
  about once in 1e12 rejuvenations; it has not been observed. The two
  machines would then disagree about a whole particle, and replay refuses the
  event on the second machine.
- What an event leaves unchanged is not recorded. That is sound while an
  observation changes only weights and history; a model in which it also
  moved particles would need a new schema version.
- Events are larger. At 256 particles and two hypotheses an observation event
  is about 12 kB and a rejuvenation event about 24 kB, against 0.8 and 1.3 kB
  for a fingerprint alone. The size of an event does not depend on the length
  of the ledger. A ledger of 747 events (640 observations, 106 rejuvenations
  and the registration) holds 10.5 MB of event text against 0.7 MB.
- Time. That ledger took 34 s to write against 46 s before the repair, and
  34 s to reopen against 29 s (single runs). Writing is not slower because
  the evidence ledger no longer checks every earlier event on each append.
  Reopening reruns every rejuvenation, and a rejuvenation evaluates every
  particle against every measurement made so far, so each costs more than
  the one before: the 106 rejuvenations take about nine tenths of the
  reopening time. Nothing here shortens that.

The tests in `src/test_scientia_x_continuous.py` cover one event, the
two-observation case that failed, a longer run across both experiments with
censoring on both sides and two rejuvenations, replay under one-unit-in-the-
last-place noise in both directions, a real switch of the C library's maths
routines in a second process, 28 altered events with valid hash chains, an
edit of the database file, registration, ledgers in the earlier forms, the
check before writing and a stale writer. Breaking any one of eighteen pieces
of the implementation makes at least one of these tests fail
(`results/check_242bc30/mutations.json`).

## SCIENTIA-X-CONT-001 benchmark result

The first continuous/censored CI benchmark passed all six software acceptance
checks. Under the frozen two-hypothesis scalar-Gaussian fixture, the
detection-limited instrument scored 0.48935 bits EIG at cost 0.7 (0.69907
bits/cost), while the uncensored instrument scored 0.49771 bits at cost 1.0
(0.49771 bits/cost). The lower Monte Carlo-adjusted EIG-per-cost values were
0.68397 and 0.48374 respectively. The detection-limited design therefore
ranked higher per cost in this fixture; this is not a general claim about
censoring or real instruments.

The sequential demonstration processed one exact and one right-censored
observation. The resulting synthetic posterior was 0.94888 for
`H_HIGH` and 0.05112 for `H_LOW`. Particle ESS was retained in the report.
The benchmark and its limitations are recorded in
[`docs/results_scientia_x_continuous_001.md`](results_scientia_x_continuous_001.md).
The full Core and QPhase CI workflows both passed on commit
`a389da390729d92e098dffa836b52c959747cd90`. This remains a
software/algorithm demonstration, not a real-domain calibration or discovery
claim.

## Next measured increments

1. Compare the new resample–move method against no-rejuvenation importance reweighting, quadrature and applicable conjugate models on independently generated continuous/censored calibration tasks; measure posterior approximation error, calibration, ESS, diversity, acceptance rate and compute cost.
2. Extend exact verification to typed/unit-aware and domain-constrained expressions, rational functions, and non-polynomial scientific models. The current checker covers only unconstrained rational polynomials.
3. Extend the initial symbolic proposers with domain-specific grammars, typed/unit-aware representations, and independently generated or real scientific benchmarks. The current arithmetic pilot is only the first vertical slice.
4. Add external validation interfaces, reproducible run packages, and a one-way APEDP-X evidence bridge without internal coupling.
5. Extend continuous models to domain-specific, multivariate and heavy-tailed measurement processes, and test them against independently generated scientific measurements. Keep fixed equal allocation as the default until adaptive allocation wins replicated paired studies.

Each increment must be ablated and benchmarked. Features that fail their declared acceptance criteria should be revised or removed.


## Deferred extension: SEMANTIA-X

Owner sequencing decision (12 December 2026): [SEMANTIA-X](semantia-x-roadmap.md), the proposed non-neural semantic understanding and evidence-grounded world-knowledge subsystem, is `PLANNED` / deferred. All SEM-01–SEM-12 milestones remain unimplemented. Finish and review the existing NNPS / SCIENTIA-X / AXIOM-X² programme and its declared validation gates first; the next active increment remains RESIDUAL-ABLATION-015C3B. Do not start semantic implementation without an explicit owner release of the sequencing gate. This addition changes no existing acceptance criteria, verifier contracts, production defaults or prior research status.
