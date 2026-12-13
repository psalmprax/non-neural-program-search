# SEMANTIA-X — deferred semantic, epistemic and mathematical intelligence programme

**Status: PLANNED / DEFERRED. Owner decision, 12 December 2026: add the programme to the long-term NNPS roadmap, but finish the existing NNPS / SCIENTIA-X / AXIOM-X² research and implementation programme before starting SEMANTIA-X.** This is a design backlog, not an implementation, a change to the active scientific specification, or a claim of superiority over language models.

## 1. Mission

Investigate whether a predominantly non-neural system can outperform leading language-model systems in verifiable natural-language understanding and evidence-grounded world knowledge. Preserve the existing mathematical and scientific discovery foundation. Treat language as a representation of meaning, constraints, entities, relations, context and executable intent, not merely a token prediction problem. The proposed system should identify competing meanings, obtain evidence, execute applicable reasoning, expose ambiguity and express supported conclusions clearly.

Long-term ambition: compositional semantic understanding, incremental world-knowledge acquisition and revision, autonomous concept and representation discovery, knowledge transfer, and reliable language generation. Open-domain fluency, commonsense, idioms, culture, pragmatics and unrestricted general knowledge are difficult research problems; none is assumed solved by symbolic parsing or a knowledge graph. Existing semantic parsing, controlled languages, knowledge graphs, inductive logic programming and program synthesis are relevant prior art, not novel merely because they are combined.

## 2. Sequencing and release boundary

SEMANTIA-X is deferred behind the existing programme. Do not start SEM-01, introduce dependencies or new runtime services, consume the existing frozen holdouts, or divert implementation time to semantic features while the current milestones remain open.

The active continuation as of the pinned predecessor c5457fc5537fcc51e7f97f6d9d67b6e0ba673bbd is RESIDUAL-ABLATION-015C3B (uncertainty-aware computational experiment design). Both predecessor CI workflows passed: Core #570 and Geometric/residual #105. The current research PR #40 is not merged. The status below is a dependency checklist, not a declaration that all older phases have been audited or completed.

| Existing work to finish or explicitly resolve under the existing specification | Required exit evidence |
|---|---|
| Residual reasoning / physical acquisition | Calibrated stochastic physical cost models, acquisition-aware exploration, comparable end-to-end costs, explicit budgets, unified portfolio and recovery semantics; negative or inconclusive results retained |
| Persistence and resource engineering | Delta checkpoints, restore and crash accounting, aggregate physical constraints and supervisor/I/O costs as required by the agreed scope |
| NNPS existing programme | Reconcile all outstanding stages/phases, including the unfinished stage 3–7 work and the existing implementation/validation specification; do not silently relabel unfinished planned rows as complete |
| SCIENTIA-X | Verified active experiment selection, noisy/censored/correlated inference, real or independently generated evidence, validated proposer integration, persistent evidence and calibrated uncertainty; independent frozen tests |
| AXIOM-X² / ODE-X | Representation and operation invention, obstruction-driven learning, reusable verified abstractions, transfer and OMLE-X 015; distinguish bounded search improvement from actual representation novelty |
| Independent evaluation and APEDP-X boundary | Comparable strong baselines, independent forward/holdout and replication protocols, explicit one-way evidence interface where applicable, no weakening of APEDP-X governance |
| Release readiness | Reconcile scope and acceptance criteria with the owner, run applicable CI and reproducible evaluations, document unresolved/failed hypotheses honestly, and obtain an explicit owner decision that the existing programme is ready to close before activating SEMANTIA-X |

A research hypothesis need not be forced to succeed; a negative result may close an investigation only under its declared criteria and explicit scope review. No automatic transition merely because CI is green. Do not make a claim of universal scientific superiority an impossible implicit prerequisite; use agreed falsifiable gates and owner review. Keep stage and production defaults unchanged unless separately authorized.

## 3. Proposed architecture

SEMANTIA-X is a separate subsystem above the NNPS foundation, not a replacement for the existing search engines.

    Natural language (initially English, then German and other languages)
      -> lexical and semantic decomposition
      -> competing typed executable interpretations
      -> persistent temporal evidence-grounded world model
      -> logical, mathematical and scientific reasoning (NNPS / SCIENTIA-X)
      -> ambiguity, contradiction and provenance verification
      -> meaning-preserving language reconstruction
      -> evidence and failure feedback to semantic/knowledge discovery

SCIENTIA-X supplies hypothesis management and discriminating experiment selection. AXIOM-X² supplies research into obstruction-driven abstraction and representation invention. NNPS supplies bounded synthesis, verification, persistence and resource accounting. APEDP-X remains an independent referee for applicable scientific discoveries; any bridge is versioned, one-way evidence exchange with independent verdicts. SEMANTIA-X may propose interpretations but may not rewrite verifier contracts or bypass governance.

## 4. Executable semantic representation and ambiguity

Proposed typed intermediate representation: concepts, entity identifiers, quantifiers, variables/binding, predicates, negation, scope, modality, conditions, exceptions, temporal context, references, units and provenance. Distinguish a statement, question, instruction, hypothetical and quoted claim. Track the original spans and unsupported constructions. Use explicitly defined semantics and executable interpretation where applicable. Unsupported input must not be forced into the nearest supported rule.

For example, "Every engineer except John who works remotely receives an allowance unless their contract excludes it" permits different attachment/scoping interpretations. Preserve alternatives and construct a distinguishing case, e.g. whether an office-based engineer other than John with no contract exclusion qualifies. Ask for clarification if available evidence cannot settle consequential ambiguity. Do not assign arbitrary confidence to an interpretation, invent a policy or confuse a logical consequence of a candidate reading with a fact about the world.

## 5. Persistent epistemic world model

Proposed statement record: stable entity and relation identifiers; value or linked entity; explicit units/type; assertion polarity and modality; valid-from/to interval; acquisition time; source reference and version; evidence/provenance; dependencies; competing claims and contradictions; epistemic state (supported, disputed, outdated, unresolved). Distinguish validity time from observation time; preserve corrections and historical facts without destructive replacement. Support unknown values, open-world semantics, explicit negative claims, entity disambiguation, attribution, and retractable derived facts. Use provenance-aware dependency invalidation after revision.

A changed executive appointment, for example, should update current facts from an authenticated announcement while preserving the previous officeholder's historical record. Source assertions are not automatically truth; evaluate authority, independence, date and conflicting evidence. Do not allow arbitrary retrieved text to become executable instructions. Define data licensing, privacy, source authentication and adversarial input boundaries before any real-world ingestion. No bulk personal data collection is implied by this roadmap.

## 6. Obstruction-driven learning

| Obstruction | Proposed learning mechanism |
|---|---|
| Unknown word | Propose candidate lexical meanings, gather contextual examples and contrasting evidence |
| Unfamiliar construction | Synthesize candidate semantic composition rules, test on distinguishing examples |
| Ambiguous reference | Maintain candidate entity bindings and resolve with contextual evidence |
| Competing interpretations | Construct discriminating counterexamples or clarification questions |
| Missing contextual facts | Acquire source-linked evidence subject to costs and uncertainty |
| Inadequate representation | Investigate alternative semantic representations with verified translation/semantics |
| Repeated linguistic pattern | Discover reusable semantic abstractions, test transfer on unseen structures |

Keep a searchable obstruction archive recording failed and successful hypotheses, negative evidence and search limits. Candidate linguistic rules must pass tests beyond the examples that created them. No automatic promotion based solely on fitting a corpus. Learn from substantial appropriately licensed linguistic data; symbolic rules alone cannot supply broad vocabulary, idioms, pragmatics or cultural context. Research question: can discovered representations make previously inefficient or impossible tasks tractable, rather than merely compress familiar rules? Compare acquisition cost, inference cost, coverage and generalization against conventional representations.

## 7. Deferred implementation milestones (all PLANNED)

| Phase | Component | Required evidence before promotion |
|---|---|---|
| SEM-01 | Typed executable semantic IR | Formal meaning contract, type/binding checks, canonical representation, exact interpreter on bounded language fragment and negative controls |
| SEM-02 | Non-neural language parser | Supported sentence-to-IR mapping, alternative parses, compositional and out-of-grammar tests |
| SEM-03 | Semantic counterexample engine | Witnesses distinguishing genuinely different interpretations, clarification and equivalence tests |
| SEM-04 | Temporal world knowledge engine | Versioned source-linked facts, validity/observation time, historical query, revision and persistence tests |
| SEM-05 | Contradiction and uncertainty engine | Competing claims, provenance-aware inference, retraction, abstention and calibration tests; no explosion from contradictions |
| SEM-06 | Autonomous lexical learning | Learned word senses from evidence; contrast with fixed lexicon and simple frequency baseline on frozen vocabulary/context splits |
| SEM-07 | Semantic grammar discovery | Learn compositional rules, validate on unseen constructions and compare acquisition cost against hand rules and established parsers |
| SEM-08 | Acquisition-aware knowledge learning | Select discriminating evidence under explicit budgets; compare with retrieval-only, random and direct acquisition baselines |
| SEM-09 | Multilingual semantic representation | English/German initial parity, preservation of meaning and ambiguity across languages, native-speaker or independent reference review |
| SEM-10 | Autonomous semantic abstraction | Discover representations beyond initial grammar; verified semantics, independent transfer, acquisition-versus-execution cost and ablation |
| SEM-11 | Meaning-preserving language generation | Generate understandable natural language from supported IR/evidence; round-trip semantics, faithfulness and human quality checks |
| SEM-12 | Independent competitive evaluation | Frozen preregistered tests, matched access/resources, strong baselines, independent replication and honest publication of failures |

Each phase must have a concrete implementation contract, independently checkable tests, reproducible artifact/version provenance, budget limits, falsifiable acceptance criteria and an explicit remaining-limitations register before claiming completion. Do not treat this table as an executable specification yet; define the detailed protocols after activation.

## 8. Evaluation and superiority criteria

Evaluate on controlled language semantics, compositional/structural generalization (candidate benchmarks CFQ, COGS, SLOG), knowledge-intensive tasks with provenance (candidate KILT), temporal fact revision, contradiction, ambiguous reference, unseen grammar/lexicon, multilingual parity, and independently frozen original tasks. Verify benchmark licences, provenance and contamination before activation. These are candidate benchmarks, not already-run results.

Compare standalone frontier LLMs, retrieval-augmented and tool-assisted LLMs, established symbolic parsers, knowledge-graph QA, rule-based and hybrid approaches. Freeze models/versions, corpora, prompts, access to retrieval and tools, compute limits, task splits, scoring and acceptance margins before the evaluation. Distinguish strictly non-neural arms from any optional neural or LLM-assisted benchmark; no hidden neural dependency in the core. Report accuracy and coverage together, factual provenance, time validity, correct abstentions, unsupported assertion rate, ambiguity/clarification accuracy, calibration, semantic faithfulness, latency, CPU, peak memory, storage, cost of knowledge acquisition and total end-to-end cost. Include failure cases and negative controls. An abstain-on-everything system cannot qualify as superior; establish coverage requirements and matched error-risk comparisons. No universal superiority claim follows from a narrow benchmark.

## 9. Use cases and intended outcomes

Evidence-grounded factual question answering, temporal and historical queries, auditable interpretation of formal requirements and policies, ambiguity-aware scientific literature reasoning, verified translation of natural-language mathematical specifications, hypothesis investigation, multilingual knowledge access, and a non-neural reasoning backend for language models. Initially prioritize bounded domains and demonstrable correctness. Broad conversational intelligence, culture, creativity and general world knowledge remain unproven.

## 10. Activation status

DEFERRED until completion/review of the existing programme. No SEMANTIA-X code, datasets, services or experiments are authorized by this record. Continue RESIDUAL-ABLATION-015C3B and the existing research roadmap next; preserve independent validation and explicit limitations. The owner must explicitly release this sequencing gate before SEM-01 begins.
