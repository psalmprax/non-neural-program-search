# AX-002 executable mathematical cells (initial)

Immutable source expression, compiled bytecode, exact input arity and provenance. Integer and rational execution reuse the same source program. Algebraic candidate replay can attach evidence but cannot replace executable code, because bounded overflow semantics may differ. Ordered unary composition shares an instruction budget. Tests cover reuse, composition, arity, rational values, tampering and overflow preservation.

This is a minimal cell abstraction, not a complete EMC schema. No persistent identity, general typed ports, learned abstractions, proof-carrying substitution, uncertainty model, or independent verifier yet. Replay is not independent proof. The 128-node cap is a development constraint, not a memory guarantee. Next: formal transformation semantics, independent verification, parameterised abstraction synthesis and held-out transfer measurement.
