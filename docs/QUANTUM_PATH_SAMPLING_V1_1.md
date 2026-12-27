# Exact conditional measurement sampling and CLI (VQC V1.1)

Preserves the V1 frozen implementation/benchmark as an earlier commit.
The final source SHA256 is
956c7098da62cdfd576444a3e7c1fe3e7476fecd7fb2613b017c59d7a55972e2.

## Exact algorithm

For an ordered set of computational measurement wires, use the previously
verified exact marginal query to evaluate P(prefix followed by 1). The
current prefix probability and new probability share an exact cyclotomic
numerator over 2^h. Their ratio is drawn by revealing uniform seeded random
binary digits until the resulting dyadic interval lies completely above or
below the algebraic threshold. To compare a+b sqrt(2), use signs and integer
squares, never floating-point probabilities. Deterministic outcomes consume
no random bits. Cache queried probabilities by (prefix length, packed prefix
integer), avoiding duplicate marginal queries across shots. A query-budget
failure returns no partial or approximate sample result.

Shot count 1–4096; bounded prefix cache limit selected by query_limit (0–
100,000, default 10,000); random-bit cap per Bernoulli 1–4096 (default256);
exact phase/branch/recursion limits of the V1 backend also apply. The branch
memo caps 4096 entries and under 100,000 aggregate monomial entries. Seeded
pseudorandom bits produce reproducible outcomes (not hardware randomness);
sampling frequencies are statistical although thresholds are exact.
Computational basis measurement only; no universal polynomial-time claim.

## Validation

- Eight independent mixed 4-wire circuits, 64 samples per circuit over
  ordered selected wires: **512/512 identical seeded labels** against an
  independent exact APEDP oracle conditional-threshold implementation.
- 128-wire GHZ with a relative T phase, full 128-shot measurements:
  exact independent sparse GHZ control agrees on every seeded label.
  255 distinct marginal queries and 16,129 prefix-cache hits, zero
  residual branches, 128 random bits. Local SCI-X compile 0.51ms;
  sampling 57.2ms.
- 64-wire independent H-T-H product, four full shots: exact independent
  one-qubit conditional oracle agrees on every label. 240 unique marginal
  queries and 16 cache hits; sampling 1.58s, compile 1.64ms.
- GTC's factored frame simulator has direct affine and independent-product
  readout. A provisional same-source, same-width, same-shot-count comparison
  recorded 17.8ms on the 64-wire product: GTC is the preferred route there.
  Its provisional GHZ readout was substantially slower before a separate
  component-readout optimization; no final ratio for that case is asserted.
  SCI-X and GTC are complementary; a matched result need not have identical
  pseudorandom labels because their valid random reveal algorithms differ.
- Final APEDP holdout pins the final SCI-X source SHA above:
  **52/52 circuits, 1,992 exact coefficient-query comparisons**.
  These independent results supplement, rather than replace, V1's own
  held-out tests. No all-outcomes large-state simulation claim.
- Nine focused unittest methods across the path and sample modules pass.
  Explicit negative controls: sampling query cap, exact Bernoulli random bit
  cap on a threshold-straddling draw, malformed wire order, and all prior
  path, phase term, residual branch and recursion resource caps.

## Actual CLI

    PYTHONPATH=src python scripts/quantum_path_discovery_cli.py input.json --output output.json

Example input and verified exact result are included in
results/quantum-path-discovery/v1-cli-input.json and v1-cli-example.json.
The JSON API accepts source gates, initial computational basis, limits and a
query list of selected amplitude, marginal, Hermitian Pauli expectation or
sample queries. It constructs the complete valid result before writing;
unsupported input or resource rejection fails closed.

Independent companion sampling benchmark:

    PYTHONPATH=src:../ap-ir-r1:../axiom-ir-gtc/src python scripts/quantum_path_sampling_benchmark.py results/quantum-path-discovery/v1-sampling.json

The provisional GTC timing rows are retained and explicitly labeled as
prior to its current readout optimization. No stale speed ratio, quantum
advantage, hardware equivalence, or competition score is claimed.
