# UMSD definition discovery by compression, version 0.1 (Phase 2)

**Status:** specification (22 December 2026); the software is built in Phase 2, and its first study is registered
only after Phases 0 and 1 have results.
**Corrects:** the owner's "Spec 3 — Definition discovery by compression" and "Part C — MDL cost model and
anti-gaming constraints" (pasted 22 December 2026); section 10 lists the changes.

## 1. Purpose

A definition earns its place by shortening a family of statements, and keeps it only if it also shortens statements
it was not built from. This is minimum description length over a corpus of statements in the candidate schema v1.1,
not over proofs. It is a programme about the vocabulary of UMSD's statement corpora. It does not bear on the string
engine's 51.7% reach on PROSE (study 34), which is about programs, not statements.

## 2. A candidate definition

A new function symbol with one defining equation, in the corpus's one-sorted signature: `d(x1, …, xk) = body`, where
the body is a term over the existing symbols and the variables x1 … xk, of depth ≤ 6 and arity k ≤ 3, and does not
mention d (no recursion in this version). Every symbol of schema v1.1 is a total function, so every such definition
is total and well defined, and adding it is conservative.

## 3. Generation

Anti-unification is the primitive: the least general generalization of two terms keeps their common structure and
puts variables (holes) where they differ. It is computed over all pairs of subterms of the corpus's statements;
patterns are clustered by alpha-equivalence; a pattern is kept if it occurs in at least 3 statements with at least 2
distinct instantiations of its holes. A pattern alpha-equivalent to an existing definition's body is merged into it.

## 4. Cost model (frozen per study, hash-pinned)

Cost of a term or formula: variable 1, constant 1, existing function symbol 2 + arity, defined symbol 3 + arity,
quantifier 4, connective 1. A statement's cost is the cost of its formula; a definition's cost is its body's cost plus
the declaration (3 + arity). ΔDL(d) = cost(d) + Σ over the statements s that use d of [cost(s rewritten with d) −
cost(s)]. Two frozen cost models are kept for the audit of section 7; the second weights every symbol 1.

## 5. Gates, in order

1. **G1** arity ≤ 3, body depth ≤ 6, no self-reference.
2. **G2** family: at least 3 statements, at least 2 distinct hole instantiations.
3. **G3** the family's statements are pairwise distinct up to alpha-equivalence.
4. **G4** the median depth of the family's statements must drop when rewritten with d. **This runs before G6**, so
   that a large negative ΔDL cannot buy admission without a drop in depth.
5. **G5** no re-encoding: the body's cost is less than the total cost of the occurrences it replaces.
6. **G6** ΔDL ≤ −max(4, 0.15 · cost(d)).
7. **G7** used by at least 2 statements in the same cycle: admitted provisionally.
8. **Transfer**: the definition must also lower ΔDL on two corpora disjoint from the one it came from; pass admits,
   failure retires it and records the failure against the generation strategy that produced it.

Redundancy beyond alpha-equivalence (two bodies equal under the axioms) is checked on a fixed set of small finite
models of the corpus's axioms: bodies that agree on every one of them are flagged as possibly equivalent and merged
only after review.

## 6. The ledger, retirement and the caps

Each definition keeps a ledger of its ΔDL per cycle; a negative balance retires it, and the statements are rewritten
without it. At most 40 live definitions and at most 5 new ones per cycle. Every statement records the definitions it
uses; a definition that no statement uses at the end of a cycle is retired. (Proof use would count too, once a prover
emits proofs that name definitions; none does yet.)

## 7. Lean, the signature and the audits

- Each signature change bumps an immutable, hash-pinned signature version, and every candidate is re-elaborated
  under it.
- The importer (`src/umsd/lean_import.py`) emits an admitted definition as a Lean `def` with its defining equation,
  never as an axiom. A `#print axioms` audit, copied from science's `scripts/check_lean_checked.py` with its list of
  permitted axioms, fails the build if any declaration depends on an axiom outside that list. The definition path has
  no counterpart of science's `Dimensions.lean`.
- **Cost-model audit**: every cycle runs under both frozen cost models; the surviving definition sets must overlap at
  least 60%, or the cycle is marked suspect.

## 8. Acceptance of a cycle

On a held-out statement corpus, mean statement cost must fall, and the number of consequences that hold in every
finite model of the axioms up to a registered size must not fall. Both, or the cycle is rejected.

## 9. Kill criteria

Definition transfer below 20% over three cycles: the vocabulary is not generalizing, and the loop is renaming.

## 10. What changed from the originals

| # | The originals said | Version 0.1 says | Why |
|---|---|---|---|
| D1 | Purpose: "attack the 51.7% reach ceiling" | Compress UMSD's statement corpora; no claim about the 51.7% | That figure is the string engine's reach on PROSE programs; definitions over algebraic statements cannot move it. Library learning over string programs would be a separate specification. |
| D2 | "The real risk moves to non-well-definedness when a body mentions a partial operation" | Every symbol of schema v1.1 is total, so the risk does not arise in this version | Schema v1.1 is one-sorted universal algebra. |
| D3 | Redundancy checked with "the structural-equivalence primitives" | Alpha-equivalence, plus agreement on a fixed set of small finite models flagged for review | Those primitives compare polynomials, not terms; equality of terms under axioms is undecidable in general. |
| D4 | Dependency audit: "every proof records the definitions it used" | Statement use now; proof use once a prover names definitions | No prover in the repository emits proofs that use definitions. |
| D5 | "Derivable consequences must not fall" | Consequences that hold in every finite model up to a registered size | Derivability needs a prover; the finite-model count is a bounded stand-in, stated as such. |
| D6 | Mason–Stothers/ABC moved here from Phase 0 (approved decision) | Out of scope | It needs order, degree and radical, which schema v1.1 cannot state. |
| D7 | The second frozen cost model unspecified | Every symbol weighted 1 | The audit needs both models fixed before a cycle. |

## 11. Limits

- MDL cannot see interest: a definition can compress, lower depth and still be dull. Only transfer, and the
  out-degree it later earns, reflect that, and both lag.
- The corpora for Phase 2 do not exist yet; the software is tested on a development corpus written for the tests.

## 12. Amendment 1 (22 December 2026, before any Phase 2 study)

From the same independent review; fixed in `src/definition_mdl.py` and `src/definition_transfer.py`.

1. A cycle never changes the definitions passed to it, so running it under both cost models (section 7) no longer
   writes both models' ΔDL into one ledger. Each cycle records the cost model's hash, the signature version and the
   definitions each statement uses. `audited_cycle` runs section 7's audit and section 5's equivalence flags.
2. Admission is one definition at a time, each passing every gate on the corpus as the earlier ones left it.
3. G2 counts instantiations up to variable names. Statements are compared up to variable names, quantifier order
   and nesting, unused variables and the order of an equation's sides, with definitions expanded (G3 keeps side order).
4. A body that failed transfer is not proposed again; statements are rewritten without a retired definition.
5. **Section 8's second condition cannot fail for a true definition**: definitions are conservative, so the
   consequences are the same by construction. It now evaluates the rewritten statements directly, as a guard
   on the software, and is no evidence about the definitions. The net change with declarations included is reported.

**Second review (22 December 2026).** The audit started model B from model A's ledgers; B now keeps definitions and
ledgers of its own (`live_b`). Statement keys name variables per quantifier, so names shared by quantifiers side by side no
longer make equal statements look different. A target statement counts once in transfer. Cycle numbers cannot repeat.
