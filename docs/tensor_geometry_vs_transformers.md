# Tensor geometry versus neural networks and transformers

**Status: research discussion and comparative evaluation plan, not an
implemented replacement for a transformer.** Recorded 14 December 2026
from the owner's questions about the mathematical foundations of the
non-neural program-search project. Companion to
[tensor geometry integration](tensor_geometry_integration.md) and
[quantum-inspired tensor-geometric symbolic computing](tgsc_quantum_inspired.md).

## Central question

Can a non-neural system using tensor-geometric invariants, exact symbolic
transformations, proof-carrying reasoning and reusable representations
discover mathematical structures more efficiently than strong competing
methods? This is a hypothesis requiring evidence, not an assumption that
tensor geometry is universally more powerful than neural networks.

Tensor geometry is a mathematical framework; a transformer is a trainable
computational architecture. They are not mutually exclusive. A transformer
itself performs tensor operations, including attention of the form

    softmax(Q K^T / sqrt(d_k)) V.

Tensor factorization or geometric invariants can potentially illuminate,
compress or constrain some such computations; they do not supply a learning
algorithm or general language understanding by themselves. Neural systems
can also use symbolic tools and verifiers. Do not compare a proof-enabled
system only against an unaided language model and call the result general
superiority.

## Comparison

| Capability | Neural/transformer systems | Tensor-geometric symbolic approach |
|---|---|---|
| Natural language and perception | Demonstrated at substantial scale | Comparable capability not established |
| Statistical prediction | Learned from data; strong on many tasks | Task-specific methods, requiring independent calibration and generalization |
| Exact algebraic verification | Can call exact external tools; generation alone is not proof | Suitable for explicitly checked algebraic certificates |
| Interpretability | Varies with architecture and tools | Explicit structures and provenance can help; large graphs are not automatically interpretable |
| Impossibility and lower bounds | Can generate hypotheses or use proof tools | Invariants can give rigorous obstructions within a declared mathematical model |
| Representation compression | Learned and algorithmic compression | Tensor decompositions and shared structures may be effective when ranks/widths are favorable |
| Scientific discovery | Candidate generation, prediction and tool use | Exact structure search, evidence-aware selection and verified transformation proposals |
| General intelligence and autonomous abstraction | Existing demonstrated capabilities and limitations | General superiority and autonomous primitive discovery unproven |

The existing GICO-X code uses finite flattening ranks, local restrictions,
geometric prices and compositional rank profiles. These are useful
established mathematical properties, not newly discovered invariants or
a complete asymptotic spectrum. See [RDTE V](rdte_v.md). Inspiration
includes the manuscript *Euclidean geometry in the asymptotic spectrum of
tensors* named in the existing RDTE V research note; this plan does not
assert reproduction of its general theorems.

## Proposed research architecture

- GICO-X: mathematical information geometry and obstruction certificates.
- UMSD: typed algebraic structures and independently checked obligations.
- RDTE: candidate representations, uncertainty and evidence-aware discovery.
- AXIOM-X² and computational DAG: executable symbolic arithmetic and sharing.
- PCRG: exact verification, dependency provenance and explicit abstention.
- RME: gated recurrent reasoning, verified operator memory and strategy evolution.

Search should use invariants to exclude impossible candidates, then construct
a feasible witness and independently replay it. Passing an obstruction
screen is not proof of feasibility. Reducing the number of proposals alone
does not establish a speedup: discovery, invariant computation, proof,
storage and evaluation costs all count.

## Research risks and negative evidence

High tensor ranks, contraction width, exact arithmetic growth, symbolic
expression explosion and costly candidate generation can defeat the
approach. A lower-dimensional or lower-cost representation may not exist,
or may be as expensive to discover as the original computation. Existing
adaptive Horner results demonstrate why stronger baselines matter:
tree-level cost gains disappeared against fixed-order DAG+CSE; see
[rme_i_computational_dag.md](rme_i_computational_dag.md). Earlier RDTE
matched lookup/interpolation baselines also remain important.

## Ordered comparison TODOs

| ID | Task | Acceptance criteria |
|---|---|---|
| CMP-01 | Define task-specific hypotheses and resource models | Separate exact proof, program synthesis, structured prediction and semantic tasks. Define input/output contracts, success, abstention, failure and resource budgets before evaluation |
| CMP-02 | Establish strong matched baselines | Include conventional exact algebra/search, CSE/factorization, tensor-network optimizers, and tool-augmented transformers or neural methods where relevant. Match information, solver access, task exposure and compute; disclose external-model training costs when unknown rather than inventing estimates |
| CMP-03 | Test the contribution of geometry | Ablate geometry, rank pruning, recurrence, memory and certificate checking. Count total acquisition and execution, invalid candidates, memory and wall/CPU time; verify correctness with independent referees, report unfavorable results |
| CMP-04 | Independent comparative evaluation | Freeze externally authored unseen families and negative controls under existing evidence governance. Preregister metrics and promotion criteria, report uncertainty, resource/accuracy tradeoffs and reproducibility. Only make scoped superiority claims when evidence supports them |

These tasks complement TG-01–10, RD-08 and RME1-06/07/10. Design protocols
during bounded development; execute independent evaluations only after
the required readiness and governance gates. SEMANTIA-X remains deferred:
no language-model replacement implementation is authorized by this discussion.

## Conclusion

Tensor geometry is a promising foundation for this particular non-neural
mathematical-discovery program. The research objective is efficient
construction of independently verifiable representations and genuinely
useful mathematical operators, not replacing transformers by declaration.
All CMP tasks remain open. No new code or benchmark was executed for
this documentation increment.

### Related arithmetic research

See [tensor geometry, matrix multiplication and number theory](tensor_geometry_number_theory.md) and [ATG gates](arithmetic_tensor_geometry_roadmap.md). External mathematical results motivate the representation-discovery hypothesis; they do not establish neural-system superiority.

### Cross-track integration

The [unified mathematical intelligence research architecture](unified_mathematical_intelligence.md) links CMP comparisons to representation translation, whole-system costs and gated learning. No new superiority claim or comparator result is established.
