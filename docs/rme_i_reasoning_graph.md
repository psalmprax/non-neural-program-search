# RME I — bounded proof-carrying reasoning graph candidate

This opt-in candidate develops a small verifier against the existing RDTE
certificate contract. It does not complete RME I or close RDTE V.1 deployment
and scientific gates. Each node binds its typed payload and ordered dependency
IDs with SHA-256. Replay rejects altered, missing, duplicate or cyclic nodes,
uses deterministic topological ordering, and distinguishes hypotheses,
checked rational identities, exact counterexamples, rejected certificates,
resource abstention, pinned but unvalidated evidence and quarantine.

The algebraic language permits canonical sparse polynomial leaves, addition,
multiplication, negation and bounded nonnegative integer powers over Q.
Identity checking expands both sides with exact arithmetic, not finite sample
testing. Transitivity requires two verified proof nodes and syntactically
matching endpoints. Counterexamples use exact rational points. A separate
self-contained moment checker verifies the RDTE annihilator equations for
every basis monomial; it does not trust a solver's status. It proves only the
declared finite polynomial moment condition, not causal identification or
statistical generalization.

Externally supplied revoked node IDs quarantine affected descendants.
Externally pinned observational/statistical evidence never becomes an exact
proof. A future adapter must bind the trusted evidence ledger's quarantine
and authenticated checkpoints to graph IDs; current pin inputs are caller
responsibilities. The graph is not persisted or signed, does not discover
its own operators, and does not implement a recurrent controller, external
formal proof kernel, general theorem proving, or statistical inference.

Limits: 256 nodes, 8 dependencies per node, conservative 2 MB serialized
structure bound, 4 variables, 64 terms per leaf, degree 6 per leaf, 256 terms
and degree 12 per intermediate polynomial, 4096-bit intermediate coefficient
bounds and a 100,000-unit default arithmetic budget. Work units are not
bit complexity or complete runtime accounting. Growth and budget failures
abstain; there is no hard OS isolation. Exact normalization uses conventional
polynomial arithmetic, not a new mathematical discovery algorithm.

Ten local regression tests passed (including 100 seeded valid binomial
expansions, 100 false identities and 100 exact counterexamples).
The repository test suite adds an actual RDTE generator replay test and
changes the import to scientia_x.reasoning_graph. The integrated version
requires CI validation. No independent benchmark or scientific superiority
claim is made. RME I remains partial; RME II, RDTE V.2, Experiment 015B and
stages 3–7 remain gated.
