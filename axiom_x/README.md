# AXIOM-X native foundation

CPU-first experimental runtime, not a trained language model. Bounded integer IR and stack interpreter, canonical checked rational values, rational execution of the same bytecode, and a root-level common-left-factor transformation with a syntactic certificate checker.

The factor rule is distributivity over mathematical integers/rationals, not a proof of equivalent bounded-machine error behaviour. The transformed expression is a proposal, never silently substituted into execution. Tests explicitly demonstrate differing overflow behaviour. Instruction count is a static proxy, not measured speed. No arbitrary-precision arithmetic, general representation search, independent formal checker, or whole-process memory guarantee yet.

Run cargo test --offline and cargo test --offline --release. Next: independent reference semantics, certificate formalisation, bounded search over transformations, held-out transfer experiments, UMSD/SCIENTIA-X integration, semantic compiler. APEDP-X remains independent. No superiority or novelty claim.
