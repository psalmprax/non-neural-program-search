# ODE-X measurement-operator synthesis — development 014

## Limitation disposition

013 showed that repetition cannot separate zero-distance pairs. This follow-up expands the simulated measurement interface rather than changing the inference algorithm. The five public 012/013 fixtures are reused. After the eight source observations and five exact paid entry observations, exactly three matrix coordinates remain unknown. They form a complete binary cube of eight assignments. All ranks remain admissible subject to those observations.

The new oracle evaluates algebraic normal forms of Boolean functions of the three reserved coordinates. It does not expose a coordinate by a singleton probe in the restricted arms: each admitted function is balanced and neither outcome forces any individual coordinate, even after the exact entries. Complement-equivalent functions are canonicalized at input zero. The learner enumerates all 256 truth tables, admits 32, and synthesizes a schedule from distinct functions. The executor receives the compiled monomial masks, not a truth-table lookup. This is a supplied richer simulator, **not** independent blind evaluation, a novel physical measurement instrument, or invention of unrestricted mathematics.

## Exact bounds

For all eight assignments, single-response correction requires disjoint radius-one binary Hamming balls. Thus 8(n+1) <= 2^n, which excludes n <= 5. A six-call witness exists with canonical truth tables (30, 102, 120, 172, 178, 202), bit x of each table denoting its response on assignment x. Minimum pairwise distance is three.

For restricted linear parity, the only non-singleton masks are 3, 5, 6, 7. A difference of all three coordinates requires at least three calls of mask 7. For each of the three two-coordinate differences, the corresponding pair of pair-parity counts must sum to at least three. Summing these inequalities requires at least five pair-parity calls. Therefore at least eight calls are necessary. A witness is (60, 60, 90, 90, 102, 150, 150, 150) as truth tables.

An unrestricted conventional linear code uses six calls, for example (60, 90, 102, 150, 170, 204). It admits direct singleton observations excluded from the restricted interface. This is a diagnostic control, not a matched permission comparison.

## Independent finite reference check

A separate local scalar-signature enumeration checked all eight assignments and every possible single-fault position, including no fault, for each successful schedule. Reference results, not production CI results:

| Arm | Calls | Distance | Schedules visited | Correct trajectories | Declared cost per case |
|---|---:|---:|---:|---:|---:|
| Restricted Boolean synthesis | 6 | 3 | 140981 | 56/56 | 29 |
| Restricted parity | 6 | impossible for full recovery | 0 (bound) | not run | 5 (abstention) |
| Restricted parity | 8 | 3 | 70 | 72/72 | 37 |
| Unrestricted parity | 6 | 3 | 287 | 56/56 | 29 |

Each successful design applies to all eight assignments, hence also the five public fixtures under this new interface. The reference check does not establish a performance advantage over an optimal mixed kernel/nonlinear planner or a physical instrument. The six-call restricted parity arm is an all-or-nothing full-code control, not an optimal partial recovery baseline. The new benchmark includes the original kernel distances for context.

## Governance and remaining work

- Zero-distance ambiguity: resolved for the complete three-bit synthetic envelope **conditional on the new oracle**.
- Fault tolerance: exhaustive finite reference check under one arbitrary response flip. Distinct operators also tolerate one persistently wrong operator within this one-use design; shared implementation faults or multiple wrong operators remain outside scope.
- Cost: four units per structural call is a declared convention inherited from 013, not a measured cost. Nonlinear algebraic evaluation may cost more than parity. The 25% call reduction is not a physical resource claim.
- Synthesis: exact bounded enumeration with packing and parity impossibility bounds, deterministic cap and explicit abstention. No superiority over conventional code design.
- Replay: hash-bound transcript and scalar algebraic replay verify consistency, not authenticity or independent scientific truth.
- Production CI, independently authenticated evidence, frozen unseen families, complexity-weighted costs, scaling beyond three bits and genuinely independent operator invention remain gates.
- Next experiment: measure expression complexity and execution costs; compare against optimized mixed-kernel/parity/nonlinear codebooks, partial-recovery and adaptive controls, and fault-domain-aware synthesis. Use independent families and explicit oracle capabilities before any generalization claim.

Stages 3–7 remain gated. No APEDP-X or Lean authority changes, no automatic promotion, no merge.
