# Independent QEC discovery experiment: APEDP vs Constructive Universe

**Date:** 2026-12-07  
**Status:** exploratory matched code-capacity comparison; not a threshold or hardware claim

## Purpose

This report records an independent search for multi-logical-qubit subsystem codes. The candidate generator is implemented in `src/constructive_qec.py` and does not import APEDP or QEC-X code. The APEDP reference is the existing Steane CSS code, evaluated by a separate exact code-capacity routine in the APEDP working branch.

The experiment separates three questions:

1. Does a candidate satisfy the algebraic subsystem-code conditions?
2. Does it reduce logical failure under a fixed, exactly defined noise model?
3. Does it remain advantageous once noisy gauge extraction, measurement faults, idles, correlated faults, layout, and decoder runtime are included?

Only questions 1 and 2 have initial answers.

## Common code-capacity contract

Both candidates use:

- (k=3) encoded logical qubits;
- independent (X)-component probability (p_X=10^{-3}) and (Z)-component probability (p_Z=10^{-4}) on each data qubit;
- perfect syndrome measurements;
- exact maximum-likelihood decoding of the corresponding syndrome/coset classes;
- no measurement noise, reset error, idle noise, gate noise, leakage or crosstalk.

The (X) and (Z) components are independent; a (Y) component occurs when both are present. The reported failure is the probability that the exact MAP decoder selects the wrong logical class. This is a code-capacity model, not a circuit-level fault-tolerance experiment.

## A: APEDP native reference

The baseline is three independent copies of APEDP's existing Steane CSS ([[7,1,3]]) code:

| Measure | Result |
|---|---:|
| Physical qubits | 21 |
| Logical qubits | 3 |
| (d_X,d_Z) | 3, 3 |
| Exact (X)-component logical failure per block | (2.0902209748\times10^{-5}) |
| Exact (Z)-component logical failure per block | (2.0990202098\times10^{-7}) |
| Total logical failure for three independent blocks | (6.3334984991\times10^{-5}) |

The APEDP repository also contains a separate exhaustive fault-tolerant logical-zero preparation search for Steane. That preparation certificate is **not** the same experiment as this code-capacity comparison, and it does not establish a repeated-cycle threshold.

## B: independent constructive search

The independent engine searches pairs of binary classical generator profiles and constructs a generalized Bacon–Shor (Bravyi–Bacon–Shor) matrix:

[
A_{ij}=\langle u_i,v_j\rangle\pmod 2.
]

For each matrix it derives the (X)- and (Z)-type gauge spaces, derives the centre from their commutation constraints, checks the subsystem rank identity, enumerates pure-axis dressed logical operators, and computes exact code-capacity ML failure.

### Candidate B1: asymmetric-noise objective

The broader profile search used (k=3), required (d_X\ge5), (d_Z\ge3), (n\le35), at most 10 rows and 7 columns. It considered **7,938 profile pairs**, found **427 feasible matrices**, and exactly verified the best candidate under the fixed channel objective.

| Measure | Result |
|---|---:|
| Physical qubits | 32 |
| Logical qubits | 3 |
| Gauge qubits | 19 |
| Gauge rank | 48 |
| Centre rank | 10 |
| (X)-type gauge checks | 22 |
| (Z)-type gauge checks | 26 |
| (d_X) | 5 (exact) |
| (d_Z) | 3 (exact) |
| Overall distance | 3 |
| Exact (X)-component logical failure | (1.7692180684\times10^{-6}) |
| Exact (Z)-component logical failure | (3.8913314164\times10^{-6}) |
| Total exact logical failure | (5.6605426002\times10^{-6}) |

Constituent profile descriptions: binary ([10,3,5]) and ([6,3,3]) codes. The resulting product-universe matrix is:

```text
101101
110110
000111
000111
101010
101010
011100
011100
110001
110001
```

The matrix has 32 ones, one per data qubit. The search uses two-bit (XX) gauge checks between consecutive occupied positions within each row and two-bit (ZZ) gauge checks between consecutive occupied positions within each column.

Under the fixed asymmetric channel this B1 candidate has about **11.19 times lower logical failure** than the three-Steane APEDP reference, at **1.52 times the data-qubit count**. This is a code-capacity reliability/overhead trade-off.

### Candidate B2: more symmetric distance requirement

A separate bounded search requiring (d_X\ge5), (d_Z\ge4), (n\le40) considered 49 profile pairs. It found an exact ([[40,3,4]]) subsystem instance with (d_X=5,d_Z=4), gauge rank 63, centre rank 11, and code-capacity failure (7.3953594357\times10^{-6}).

This candidate has a higher (Z)-distance but is worse under the specified noise objective than B1: B1 uses fewer qubits and has lower exact failure. This illustrates why distance alone is not a sufficient ranking criterion.

### Equal-overhead and intermediate controls

The broader search also found:

| Constructive BBS control | Physical qubits | (k) | (d_X,d_Z) | Exact total (p_L) |
|---|---:|---:|---:|---:|
| BBS, 21-qubit candidate | 21 | 3 | 3, 3 | (1.3504530755\times10^{-4}) |
| BBS, 28-qubit candidate | 28 | 3 | 4, 3 | (8.7020853224\times10^{-5}) |
| B1, asymmetric-noise candidate | 32 | 3 | 5, 3 | (5.6605426002\times10^{-6}) |
| B2, higher Z-distance candidate | 40 | 3 | 5, 4 | (7.3953594357\times10^{-6}) |

The 21-qubit BBS control is about 2.13 times worse than the 21-qubit three-Steane reference under this channel. The search therefore has **not** demonstrated an advantage at equal data-qubit overhead.

## Noise asymmetry is a design variable

Holding (p_X=10^{-3}) fixed and changing (p_Z), the exact code-capacity objective for B1 and B2 is:

| (p_Z) | B1 32-qubit failure | B2 40-qubit failure |
|---:|---:|---:|
| (10^{-5}) | (1.8082\times10^{-6}) | (3.5430\times10^{-6}) |
| (3\times10^{-5}) | (2.1200\times10^{-6}) | (3.8548\times10^{-6}) |
| (10^{-4}) | (5.6605\times10^{-6}) | (7.3954\times10^{-6}) |
| (3\times10^{-4}) | (3.6636\times10^{-5}) | (3.8370\times10^{-5}) |
| (10^{-3}) | (3.8320\times10^{-4}) | (3.8494\times10^{-4}) |
| (3\times10^{-3}) | (3.2864\times10^{-3}) | (3.2881\times10^{-3}) |
| (10^{-2}) | (3.1362\times10^{-2}) | (3.1364\times10^{-2}) |

In this sweep B1 remains the better code-capacity point despite its smaller (d_Z). The explanation is in the actual weight distributions and syndrome/coset likelihoods, not the distance labels alone. This is a finite comparison of two candidates, not a proof of global optimality over all QEC codes or noise regimes.

## Why this is not yet a new QEC discovery

Generalized Bacon–Shor / Bravyi–Bacon–Shor constructions from pairs of classical binary codes are established prior art. Neither B1 nor B2 is a new code family. Candidate-instance novelty and equivalence to known constructions remain UNASSESSED pending canonicalisation and an independent literature review.

Both candidates have many weight-two gauge generators (48 in B1, 63 in B2). The reported row/column extraction-span value is only a simple proxy, not a compiled schedule, depth or routing count. A large number of gauge measurements can erase the code-capacity advantage once circuit noise and time are included.

## Required next tests before any promotion

1. Independently rederive gauge and centre spaces with a second implementation.
2. Canonicalise the binary matrices and search known BBS equivalence classes, including row/column permutations, profile basis changes and equivalent classical codes.
3. Co-optimise row/column embedding and gauge-measurement schedule; measure actual two-qubit depth and routing cost rather than use the span proxy.
4. Compile a valid repeated-round gauge-measurement circuit and verify every measured operator by Heisenberg pullback or statevector/tableau checks.
5. Include mutually exclusive per-location gate faults, measurement/reset faults, idles, hook errors, leakage and correlated noise where the model supports them.
6. Build a decoder for the actual spacetime detector model and cross-check it against exact ML on small instances.
7. Compare finite-size logical failure over a noise grid against the same three-Steane and BBS controls, including resource and decoder costs.
8. Only then estimate finite-size crossings or thresholds; require multiple distances and uncertainty analysis.
9. Conduct a novelty audit. A mathematically valid instance is not automatically a novel code or a useful fault-tolerant architecture.

## Reproducibility

- Generator/verifier: `src/constructive_qec.py`
- Unit tests: `src/test_constructive_qec.py`
- APEDP reference implementation: `apedp_dyn/vqc/qec_code_capacity.py` in the separate APEDP working branch
- APEDP comparison tests: `tests/test_vqc_qec_code_capacity.py` in the APEDP working branch

The local isolated prototype tests passed 5/5 after an RREF pivot-order defect was fixed. The added 32-qubit candidate regression is now included in the repository branch; its CI result is pending. No full repository clone or full test suite is claimed here.

## Prior-art pointers

- Bravyi, *Subsystem codes with spatially local generators*, Phys. Rev. A 83, 012320 (2011).
- Yoder, *Optimal quantum subsystem codes in two dimensions*, Phys. Rev. A 99, 052333 (2019).

The search uses this established BBS construction space. Its contribution is currently a reproducible asymmetric profile search and exact small-instance analysis, not a claim of a new code family.
