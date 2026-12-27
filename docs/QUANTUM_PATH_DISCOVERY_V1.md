# Adaptive exact circuit-structure discovery (SCI-X VQC workstream)

This implementation discovers compact exact representations directly from
generic circuit gates instead of assuming a known GHZ, block, graph or
stabilizer family. It is an exact strong-query backend for a classical
virtual quantum computer, not a physical quantum computer or a universal
polynomial-time simulator.

## Algorithm

Compile H, X/Y/Z, S/SDG, T/TDG, P8, CX/CNOT, CZ, CCZ, CCX and SWAP from a
specified computational-basis initial state. Every H introduces a binary
path variable; all remaining gates admit an affine output over path variables
or phase polynomial modulo 8, including exact CCX lowering via H-CCZ-H.
The amplitude is a finite sum of eighth roots of unity divided by
sqrt(2)^h, where h is the number of path variables.

1. Solve GF(2) output equalities and restrict the Z8 squarefree phase
   polynomial to free path variables. Impossible affine output gives exact
   zero without enumeration.
2. Discover independent connected components of the restricted phase.
   Variables not present in the phase contribute analytic factors of two.
3. For a variable with even linear phase and only weight-4 pair terms, apply
   exact Gauss elimination. An odd-i linear coefficient contributes
   (1+i) or (1-i) times an updated parity phase; a ±1 linear coefficient
   imposes an exact affine parity constraint. Substitution and recursive
   component discovery often eliminate even connected Clifford graphs
   without branching.
4. Only when no such cancellation remains select a residual non-Clifford
   variable and branch. No optimality claim for the branching heuristic.

Partial computational measurement marginals and Hermitian tensor-product
Pauli expectations use paired path sums, subtracting bra phase, imposing
output equality (possibly flipped by Pauli X/Y), and adding Pauli phase.
All results are exact integer tuples in Z[zeta8] with zeta8^4=-1 and a
sqrt(2)^h denominator. The optional complex display is approximate; exact
coefficients are the correctness interface. All path, polynomial work/term,
branch and recursion limits are explicit. ResourceLimit carries no
approximate result.

This is related to existing affine/quadratic strong simulation and structured
phase polynomial methods (e.g. https://arxiv.org/abs/2610.00547,
https://arxiv.org/abs/2603.06377 and https://arxiv.org/abs/2607.08396).
No claim is made to invent those mathematical techniques, be first, or
outperform a specialized mature simulator on its own supported family.
The contribution here is adaptive exact structure discovery, a transparent
resource admission contract and verified integration as a complementary
route with GTC/LOOP/APEDP.

## Independent correctness

- New held-out seed panel: 150 generic mixed circuits over 1–5 wires,
  varying computational-basis input, exact comparison of every final
  amplitude (1,860), 600 partial marginal queries and 600 Pauli expectation
  queries using APEDP's independent dense exact integer ring. **3,060/3,060
  exact coefficient comparisons**.
- Eight 64/128-qubit structured held-out circuits: independently permuted
  random entangled four-wire blocks, connected post-H quadratic path graph
  with independently derived Walsh spectrum, random nonlocal full-support
  diagonal graphs, and long-range GHZ. **68/68 selected exact coefficient
  comparisons** against APEDP block/graph/GHZ oracle or path adjacency
  closed form.
- Separate APEDP adversarial panel: 50 circuits and 1,954 SCI-X exact
  comparisons passed, including dense mixed non-Clifford circuits and
  independent large structured controls. This is separate evidence, not an
  assertion of different query uniqueness across panels.
- All five new focused unittest methods pass, with resource cap, exact
  ring, support, path factorization and randomized independent references.

For an even open path graph with phase Q(x)=sum x_i x_(i+1), the GF2
adjacency matrix A is nonsingular. The Walsh shift gives amplitude
(-1)^Q(A^-1 s) * 2^(-n/2), independently of our path-sum lowering.
All basis probabilities are uniform. The Pauli expectation at flip f
and sign z is zero unless z=A^-1 f, then the phase is
i^(number of Y) * (-1)^Q(z). These are independent large connected controls.

## Measured bounded query results

Timing receipts include full compile, independent reference build where
applicable, and each individual exact query. Timing is local, Python
single-process, one measured execution per query; median over three selected
queries for the main large families. Example latest held-out run, n=128:

| Family | Compile ms | Amplitude median ms | 8-bit marginal median ms | Pauli median ms |
|---|---:|---:|---:|---:|
| Permuted entangled blocks | 4.70 | 7.44 | 19.82 | 7.25 |
| Connected post-H path | 7.11 | 54.04 | 143.11 | 130.81 |
| Random nonlocal diagonal graph | 9.78 | 2.30 | 6.15 | 6.13 |
| GHZ | 0.16 | 0.07 | 0.06 | 0.11 |

These are selected strong queries, not a full state vector or measured
simulation of arbitrary 128 fully entangled logical states. Stored affine
and phase encoding payload estimate ranges from 258 bytes (128 GHZ) to
roughly 12.6 KB (128 connected path); Python object and temporary memory are
not included. A naive complex128 statevector would require 16*2^128 bytes;
that impossible-to-allocate baseline was not run and is not a measured
memory reduction.

Matched same-representation incremental Gray-code enumeration ablation,
three circuit types and n8/12/16, exact numerators unchanged. At n16
adaptive cost was 46–68x faster on this local sampled run; at n8 outcomes
were mixed (including slower), preserving the negative result. At small
n, a prebuilt dense exact oracle's single amplitude lookup beats the
adaptive query. No general speed advantage is asserted.

A connected 24-wire random nonlinear CCZ hypergraph rejects a selected
amplitude at residual branch cap 100. A partial marginal on the same
source finishes; its high-width output is recorded as internal only
without independent reference. Arbitrary dense non-Clifford circuits can
still exhaust resources. The backend deliberately fails closed.

## Reproduce

From repository root, with the APEDP companion at its verified local
checkpoint (or installed equivalent with the pinned independent oracle):

    PYTHONPATH=src:../ap-ir-r1 python -m unittest discover -s tests -p test_quantum_path_discovery.py
    PYTHONPATH=src:../ap-ir-r1 python scripts/quantum_path_discovery_benchmark.py results/quantum-path-discovery/v1-heldout.json
    PYTHONPATH=src python scripts/quantum_path_discovery_ablations.py results/quantum-path-discovery/v1-ablation.json

The benchmark receipts record exact gate lists, selected queries, raw
cyclotomic integers, independent exact reference coefficients, source
digests, execution times, branch and elimination statistics, and limits.
No code is remotely published or merged. No quantum advantage,
hardware-qubit equivalent or competition score inferred.
