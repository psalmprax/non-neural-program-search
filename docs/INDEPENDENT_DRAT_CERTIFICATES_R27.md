# SCIENTIA-X R27 — externally checked UNSAT proof objects

Base: `0b8a74859c016222be3e105b3ab8bb385684b973`, tree `cbd1e6dab079d916bbe62346b1419c798e202854`. R26's 280 accepted B64 artifact rows remain the frozen panel; no default program-search policy or production behavior is changed.

## Evidence and scope

A third encoding independently translates the 34 B64 ABIs into little-endian Boolean Tseitin CNF (explicit 64-bit wraparound, barrel shifts modulo 64, ripple carry, truncated multiplication, signed comparison), and P8/CX/CZ/CCZ into a Boolean state and Z8 phase miter. It does not import the existing searcher, native solver, Bitwuzla, cvc5 or Z3 encodings. It imports the fixed ABI validator; the concrete semantics anchor is R26's independently written integer evaluator. SAT proof production uses PySAT Glucose4. An external, separately compiled DRAT-trim program checks the emitted DRAT proof against the exact DIMACS; SAT/SMT solver agreement is not the proof-object claim.

| Panel | Externally verified UNSAT | Negative witness verified |
|---|---:|---:|
| Frozen B64 accepted artifact occurrences | 280/280 | 280/280 |
| Frozen diagonal circuits (chosen + baselines) | 92/92 | 92/92 |
| New hash-bound MBA specs (8 algebraic families, 6 contexts each) | 48/48 | 48/48 |
| Total | 420/420 | 420/420 |

B64: 157 direct proofs and 123 universally quantified common-subexpression abstractions. Each abstract input corresponds to an exactly shared syntactic subtree. The checker expands every such fresh leaf back into the original expression and requires exact structural recovery (except the explicitly valid `a OR a = a` identity). Because the abstract proof holds for unconstrained fresh words, substitution proves the original equality. SAT under abstraction alone does not establish a reachable original counterexample. No UNKNOWN is admitted. Frozen rows are occurrences, not 280 distinct discoveries. The first independent run had one timeout; optimizing constant-word multiplication in the Boolean encoder resolved it; final full panel was regenerated under one source version.

The diagonal circuits check complete input-wire restoration and mod-8 phases including global phase, not arbitrary superpositions of non-diagonal H circuits. The exact R26 4,528 basis actions remain unchanged.

New MBA source expressions and candidate programs are persisted with individual SHA-256 and exact fixture SHA-256. These are deliberately new generated validation instances, not novel mathematical identities or a claim that the historical Study34 raw C bytes can be reconstructed exactly. Old raw bytes were never archived; their earlier seeded reconstruction remains separately documented, and original exact source identity is unprovable from the present record. The new fixtures cover carry/borrow partition, De Morgan, inclusion–exclusion, two complement identities, XOR and alternating-bit parity partitions, each under six congruence contexts. They are preselected, not filtered on success. A changed artifact byte or changed candidate hash fails replay. The panel is not a search-generalization performance claim: it validates exact semantics and persistence for additional independent expressions.

## Reproduction

External checker source: `https://github.com/marijnheule/drat-trim`, pinned commit `2e3b2dc0ecf938addbd779d42877b6ed69d9a985`. Locally compiled with `gcc -D_GNU_SOURCE -std=c99 -O2 drat-trim.c -o drat-trim` (the feature macro is required by this host's C99 libc declaration). The executed binary SHA-256 is `d82df7f3a9a701b02f3f8f33834e67616131f830c5df46878e03770064ece7a0`; other architectures/toolchains may produce a different binary. No external binary is committed or silently executed by application code.

```sh
python -m pip install -r requirements-independent-drat.txt
# Use the separately built pinned DRAT-trim executable, e.g. /path/drat-trim.
PYTHONPATH=src python scripts/replay_independent_drat.py /path/drat-trim /tmp/new-proof-panel --workers 4 --seconds 12
PYTHONPATH=src python scripts/replay_independent_drat_unseen.py /path/drat-trim /tmp/new-proof-panel \
  --fixture docs/evidence/independent-drat-r27/unseen-spec-fixture.json
# Verify already archived proof objects without invoking any SAT or SMT solver:
PYTHONPATH=src python scripts/check_independent_drat_archive.py /path/drat-trim docs/evidence/independent-drat-r27
DRAT_TRIM=/path/drat-trim PYTHONPATH=src python -m pytest -q tests/test_independent_drat_verify.py
```

Each proof has raw/gzip SHA-256 and CNF SHA-256 in the original receipt. The checker-only route rebuilds the exact CNF from archived immutable source rows, checks the raw proof and CNF hashes, revalidates cutpoint substitution, checks every stored proof, and enforces row uniqueness and coverage. Original gzip-byte hashes were checked during conversion and remain historical metadata; the raw proof bytes and hashes are unchanged. The final package deduplicates 420 proof occurrences into 170 distinct objects, 67,258,071 raw bytes versus 85,350,497 occurrence bytes. The deterministic solid XZ stream is 13,567,604 bytes, SHA-256 `9d0c8ed9d1360398b8e0c3b4d33ebf73fbee36ee2e07cab020c10067a0122162`, in 14 ordered chunks of at most 1,000,000 bytes. Chunks are slices of one stream, not individually decompressible XZ files. The content-addressed index binds every alias to raw hash, offset and size; each chunk and the entire raw/compressed streams have independent hashes. The decoder validates coverage, bounds, offsets and hashes before checker replay and never extracts archive paths. `scripts/pack_independent_drat_archive.py /tmp/new-proof-panel` reproduces this packaging after generating the individual proofs. The checker rejects malformed/fake UNSAT proofs; hash tampering, incorrect cutpoint expressions, SAT mutants and concrete truth/ABI checks are negative controls. The 34 opcode test anchors 13 values per opcode, tests the forced value of all 64 output bits, and compares with the independently written integer evaluator.

Remaining trust: the Boolean encoder, DIMACS construction, external checker source/build and artifact parsers are trusted software; the encoder itself is not machine-formally proved correct for every word (all opcode anchor checks are finite). DRAT proves propositional UNSAT for the encoded miter. This is not a verified Lean theorem for the encoder, optimality, physical quantum behavior, or a certification of every SCIENTIA-X historical artifact. No hosted CI or remote publication is asserted by this local work.
