# ENG-04 — persistent fused search snapshot boundary and characterization

14 December 2026. Dependent candidate based on ef37f5a6 (archive and
source-distribution gate). PR #41 actual head at preparation acd9a901.
Engineering #5 / 49214832713 job 151402728217 passed all fourteen installed
checks, both distribution builds and clean wheel installation, eight
engineering tooling controls, five native cache tests and the packaging
fixture. Checked-out merge revision e0a8578a104f3eb9c1241cc976057c8c85cf1c26:
741 Python files, 6279 functions, zero parse errors, 91 spans >100 lines,
312 functions >20 AST decisions, 197/2095 fully annotated public
candidates. Other workflows passed except Core #677 still in progress at
preparation. Do not equate this evidence with full-head or sdist-derived
NNPS validation. Artifact not independently downloaded in this increment.

## Observed limitation and narrow extraction

persistent_fused.advance spans 170 lines with 134 local AST decisions in
the measured baseline. Its existing tests cover exact-set comparisons,
seeded chunking, lifetime accounting, compact projection recovery, crash
and concurrent commits. Snapshot reads also allowed non-object JSON to
reach d.get and non-BLOB SQLite bodies to reach hashlib, generating
unclassified exceptions. Extract only snapshot I/O into fused_snapshot.py:
size before body fetch, BLOB/length check, checksum, JSON parsing
(including recursion errors), top-level object and identity check. The
write guard rejects empty/non-byte/oversize bodies before replacement.

The caller still owns BEGIN IMMEDIATE, transaction and connection,
table schema, semantic validation, accounting and serialization. Search
phases, candidate order, exact arithmetic, budgets, fit construction,
counters and checkpoint storage schema are unchanged by this patch.
Bind the helper source digest in addition to the existing persistent_fused
source hash in checkpoint identity. As with other code revisions, old
checkpoints are intentionally rejected rather than silently migrated; use
the matching old code or restart from a fresh checkpoint. No cross-version
migration claimed. SHA-256 is integrity detection in a trusted local
database, not authentication. Nested state/schema validation, resource
caps, adversarial input and trusted-cache boundaries remain open.

## Actual local evidence and integrated tests

Ran python -m unittest discover -s tests -v in
/mnt/data/eng_fused_snapshot: five actual SQLite tests passed in 0.045 s.
They cover absent row/round trip, malformed JSON/nonobject, checksum/
identity/BLOB checks, read/write limits, and caller transaction rollback.
First run had one failed test: a balanced 1100-level JSON array was
accepted by this Python decoder and correctly rejected as a nonobject
rather than a JSON syntax error. Replaced that test payload with malformed
nested JSON; all five then passed. No change to recursion limit or parser.
The actual helper and test source blob hashes are checked against local
files. Full repository clone still fails DNS; not a full search test.

Add two integration tests to the existing persistent fused suite:
same exact checkpoint bytes/digest and observable result at seven
cumulative work cuts (1,112,113,1778,1779,2028,2029) in direct and
resumed runs using the existing collision fixture, including the known
compact projection cuts; explicit nonobject rejection and unchanged
database. Existing reference fixture pins 2029 guarded/2045 unguarded
attempts. These new integration assertions are not yet executed locally;
the geometric CI job runs them along with existing search, crash,
concurrency, accounting and physical tests and the standalone helper
suite. No general phase coverage, speedup or mathematical change claimed.

## Next

Review all workflows at acd9a901, then promote and validate ef37f5a6
independently, then this dependent candidate. Review actual direct and
sdist-installed results and historical regression boundary. Validate
the new characterization and existing exact-search regression outcomes
before any larger phase-machine refactor. ENG-04 remains open; remaining
state-machine decomposition, type contracts, snapshot schema validation,
resource measurement and further high-risk functions are outstanding.
ENG-01–09, UNI-01, RME1-06 and scientific/governance gates remain open.
