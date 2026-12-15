# Stage integration and branch preservation register

**Snapshot: 14 December 2026.** Owner instruction: retain every branch
that may contain work required for stage. Do not lose candidate commits,
do not automatically merge obsolete branches, and keep only PR #41 as
the authoritative development PR. This register records the actual
59 branch refs and 42 PR records returned by GitHub at inspection, and
ancestry comparisons of every branch against PR #41's then-current head
`ef37f5a6c9bac2fd3fd464193c555edc7c33e413`. The actual stage SHA was `2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d`.
This is a dated inventory; refresh all refs before any promotion.

## Active integration sequence

1. PR #41, rdte-v-obstruction-synthesis, currently at ef37f5a6c9bac2fd3fd464193c555edc7c33e413, contains
   the archive/sdist gate and all preceding integrated engineering and
   mathematical work. It was 210 commits ahead of stage, zero behind.
   Recheck exact-head CI and actual direct/sdist reports, not a workflow
   badge alone.
2. research/eng-fused-snapshot-candidate, implementation 66da2ecd3f6afdbfd1411b7fd4c1fb09016128d9,
   is one commit ahead of PR #41 with zero behind. This register is a
   documentation-only descendant committed on that same branch.
   After the predecessor gates pass, integrate the branch's exact latest
   verified tip into PR #41 without force-pushing. Validate the seven-cut
   checkpoint controls, existing search parity and all applicable workflows.
3. Before eventual stage promotion, resolve every historical content-audit
   row below. Identify genuinely missing changes, preserve valid negative
   results and rejected defaults, and incorporate only reviewed missing
   changes into PR #41. No separate development PR or wholesale merge of
   diverged histories. Then reconcile latest stage, run exact-head CI and
   obtain required independent review/owner approval. Only then merge
   PR #41 into stage. Confirm all required commits or equivalent reviewed
   changes are present afterward. Do not delete branches without approval.

## Interpretation

Ahead/behind counts use PR #41 head as base, not stage. Zero ahead proves
ancestry inclusion; no independent merge is needed. A diverged branch
can have old commits already represented by a squash, rebase or successor.
For 22 diverged branches GitHub records a merged PR to stage
at the same head SHA; these are not automatic merge targets. For
13 historical diverged branches the recorded ancestry/PR
status is insufficient to decide content equivalence. They remain on the
review queue, not a claim that all contain missing or desirable code.
In particular, never restore the rejected state-model default from PR #11
merely because its old history diverges. PR #40 is closed but contained
by ancestry; PR #42 was merged into stage. Frozen branch is retained as
a reference. No file-level historical equivalence audit performed here.

## Historical content review queue (not approved for merge)

- `qec-x-ci-validation` (b40b1039, PR #1): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-002-pde-operator-algebra` (d6311932, PR #13): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-006-system-equivalence` (e4b9f2a0, PR #18): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-013-polyhedral-counterexamples-rebased` (2107908d, PR #27): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-014-polyhedral-crossvalidation` (93c3e9b8; no associated PR in listing): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-015-polyhedral-stress` (75805577, PR #29): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-018-frozen-cross-domain-fixtures` (6b7fb089, PR #35): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-019-fundamental-research-architecture` (07bd3fbf, PR #36): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-020-ai-review-xdomain-v1` (37fbd3fa, PR #37): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `research/umsd-lean-verification-v1` (979020b5, PR #38): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `work/qec-discovery-constructive` (b64ffee1, PR #6): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `work/qec-general-subsystem-search` (577e4396; no associated PR in listing): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.
- `work/state-model-default` (82926669, PR #11): compare patches and current files against stage/PR #41; record equivalent, superseded, intentionally rejected, or unique required work with evidence.

## Complete branch inventory

| Branch | Exact head at inspection | Ahead / behind PR #41 | PR record | Disposition |
|---|---|---:|---|---|
| `frozen/qecx-stage-2026-12-07` | `c58df70f4ba8a1e2f01c8f82b6dac4e9afaa1139` | 0 / 678 | — | Contained in PR history |
| `qec-x-ci-validation` | `b40b10396fa7275c3fdabd6c7bdd95da99947f32` | 1 / 717 | #1 closed, unmerged | Historical content audit required |
| `qec-x-extended-engineering` | `9daf5507e046f464369b28e3ee2a0e74a0b79c8d` | 9 / 690 | #3 merged | Previously merged PR; no automatic remerge |
| `qec-x-final-validation` | `eac6d5e8cc68ed18fc39f6ebaae5fcc495baaba5` | 1 / 691 | #2 merged | Previously merged PR; no automatic remerge |
| `qec-x-temporal-decoder` | `75ea77ca89ebb00a8804e56c5af84e557d8b5d7c` | 18 / 689 | #4 merged | Previously merged PR; no automatic remerge |
| `rdte-v-obstruction-synthesis` | `ef37f5a6c9bac2fd3fd464193c555edc7c33e413` | 0 / 0 | #41 open | Authoritative PR |
| `research/eng-archive-sdist-candidate` | `ef37f5a6c9bac2fd3fd464193c555edc7c33e413` | 0 / 0 | — | Contained in PR history |
| `research/eng-deepcoder-dependency-candidate` | `6d0fa3ba289aae054734e6a09e01730b06d47904` | 0 / 4 | — | Contained in PR history |
| `research/eng-fused-snapshot-candidate` | `66da2ecd3f6afdbfd1411b7fd4c1fb09016128d9` | 1 / 0 | — | Pending candidate |
| `research/eng-helper-dependencies-candidate` | `c2b961303c442acfc290c16e2b38a0d529982c29` | 0 / 3 | — | Contained in PR history |
| `research/eng-native-cache-candidate` | `acd9a901157d31aa4981162ae4496e3ad09ba838` | 0 / 1 | — | Contained in PR history |
| `research/rdte-v6-release-candidate` | `d4a7ffaf0015a7e009ade154d8d39c51337fc5d7` | 0 / 22 | — | Contained in PR history |
| `research/residual-ablation-001` | `e0c6977dd85cbffcd53ae7bbaaa0be1d85be867d` | 0 / 98 | #40 closed, unmerged | Contained in PR history |
| `research/rme-i-dag-candidate` | `24a37bb29e3efd8273eee425b58ece8c5ff79f3f` | 0 / 12 | — | Contained in PR history |
| `research/rme-i-obstruction-candidate` | `b7626c00c44b197e0725728e952cd686ea4a1f16` | 0 / 20 | — | Contained in PR history |
| `research/rme-i-pcrg-candidate` | `03c320629a3011fd5e6e12fc4398f8f46c16a528` | 0 / 21 | — | Contained in PR history |
| `research/rme-i-representation-candidate` | `203cf470ba540d7022d8785e30607c6739c3b975` | 0 / 19 | — | Contained in PR history |
| `research/tensor-geometry-docs-candidate` | `2d9447e520d41607a371fd67eab85c0815aeaaea` | 0 / 10 | — | Contained in PR history |
| `research/umsd-001-polynomial-invariants` | `065b07e3034b0b339afd212895dd7ea83a895872` | 10 / 520 | #12 merged | Previously merged PR; no automatic remerge |
| `research/umsd-002-pde-clean` | `1703930d8f1335533976ca3bf218d4a853bede0f` | 6 / 519 | #14 merged | Previously merged PR; no automatic remerge |
| `research/umsd-002-pde-operator-algebra` | `d6311932bc7525662f2fcf79437fd71bd6a58b98` | 19 / 520 | #13 closed, unmerged | Historical content audit required |
| `research/umsd-003-pde-discovery` | `b001f6ec6a6235592d7be8aea65b79eb13ea8ce2` | 7 / 518 | #15 merged | Previously merged PR; no automatic remerge |
| `research/umsd-004-structural-equivalence` | `4b31e54987bfd40f34aaa0d8d5a4e64dccfb0933` | 8 / 517 | #16 merged | Previously merged PR; no automatic remerge |
| `research/umsd-005-invariant-family` | `9441d77453b942cf240bab2c615f094d4ce45638` | 9 / 516 | #17 merged | Previously merged PR; no automatic remerge |
| `research/umsd-006-system-equivalence` | `e4b9f2a04acee1489b4f3f6dc2a32606711ba6dc` | 11 / 516 | #18 closed, unmerged | Historical content audit required |
| `research/umsd-006-system-equivalence-clean` | `7f5262668c7f3230aa466888f891864dc41ee1a7` | 8 / 515 | #19 merged | Previously merged PR; no automatic remerge |
| `research/umsd-007-bounded-transformations` | `b027a9481b3b29806167df2ae5e16d7e381bab41` | 6 / 514 | #20 merged | Previously merged PR; no automatic remerge |
| `research/umsd-008-semantic-envelope` | `ba9b6eed61fbeec6401ccdbce540680692cf9fb5` | 22 / 507 | #21 merged | Previously merged PR; no automatic remerge |
| `research/umsd-009-domain-constraints` | `d3a1f5efa789ae02bb635cc6cabc6286aa8c827d` | 9 / 506 | #22 merged | Previously merged PR; no automatic remerge |
| `research/umsd-010-polyhedral-oracle` | `1377a9df57661d2d250fdaf17387db9866c4fe7f` | 5 / 503 | #23 merged | Previously merged PR; no automatic remerge |
| `research/umsd-011-exact-polyhedra` | `00c83f2b656138f6534ea87592768da5030b425e` | 20 / 488 | #30 merged | Previously merged PR; no automatic remerge |
| `research/umsd-011-farkas-certificates` | `8d383c88db71cace3bdc8f7d06d6c95cf596ba8c` | 9 / 500 | #24 merged | Previously merged PR; no automatic remerge |
| `research/umsd-012-coefficient-guard` | `b7107038af9b1bf74bfcecefb83013e5530eb38e` | 18 / 485 | #31 merged | Previously merged PR; no automatic remerge |
| `research/umsd-012-farkas-proposer` | `8a8e83b7cf0128d65640613a3aefb6c59cfc2027` | 11 / 497 | #25 merged | Previously merged PR; no automatic remerge |
| `research/umsd-013-dynamics-coefficient-guard` | `39838537e39a36d244af0520cb420254c445bfd6` | 34 / 481 | #32 merged | Previously merged PR; no automatic remerge |
| `research/umsd-013-polyhedral-counterexamples` | `b687536115fa2ef726f4ab0372d74d5109fa176b` | 10 / 494 | #26 merged | Previously merged PR; no automatic remerge |
| `research/umsd-013-polyhedral-counterexamples-rebased` | `2107908df63231e7a84485ed9b0b39f929485fb9` | 6 / 493 | #27 closed, unmerged | Historical content audit required |
| `research/umsd-014-polyhedral-crosschecks` | `4bc987a5d3a5e135fb6ffc827e9fc9a453e25491` | 4 / 489 | #28 merged | Previously merged PR; no automatic remerge |
| `research/umsd-014-polyhedral-crossvalidation` | `93c3e9b80f756e9bd3781aa33fa427f855bbcaff` | 5 / 489 | — | Historical content audit required |
| `research/umsd-015-polyhedral-stress` | `75805577033552aadfa72214327fb84456cb3b2e` | 5 / 488 | #29 closed, unmerged | Historical content audit required |
| `research/umsd-016-polyhedral-stress-rebased` | `690afc1b9f3a3cdce882e349a945746bcc1bd7c6` | 4 / 480 | #33 merged | Previously merged PR; no automatic remerge |
| `research/umsd-017-farkas-arithmetic-budget` | `ce2043e79cec87f1ffcdad4923f093540cffc7ed` | 56 / 479 | #34 merged | Previously merged PR; no automatic remerge |
| `research/umsd-017-farkas-arithmetic-budgets` | `1d9f6e8a25931ecd87e6406d0adc23c45e48ca0e` | 0 / 478 | — | Contained in PR history |
| `research/umsd-018-frozen-cross-domain-fixtures` | `6b7fb089f8431becba6a5257e63b272125aec13e` | 17 / 478 | #35 closed, unmerged | Historical content audit required |
| `research/umsd-019-fundamental-research-architecture` | `07bd3fbf97ef06891e45e69cdd1d179715982814` | 3 / 478 | #36 closed, unmerged | Historical content audit required |
| `research/umsd-020-ai-review-xdomain-v1` | `37fbd3faa3b7c778b75000f76b20dd0b778475f6` | 2 / 478 | #37 closed, unmerged | Historical content audit required |
| `research/umsd-lean-verification-stage` | `9f46972920f91889b415508f6c768efe733e9f4e` | 0 / 230 | #39 merged | Contained in PR history |
| `research/umsd-lean-verification-v1` | `979020b5cea61da71226167380b7ef4b31f8182d` | 25 / 478 | #38 closed, unmerged | Historical content audit required |
| `research/unified-intelligence-docs-candidate` | `57346a833718c8a19ba7bd39aa4f0ee6e3fec57f` | 0 / 7 | — | Contained in PR history |
| `stage` | `2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d` | 0 / 210 | — | Destination |
| `work/nnps-state-search` | `d30ef8dc33dbe86ab63b73f4104c286935f8d163` | 0 / 521 | #10 merged | Contained in PR history |
| `work/qec-discovery-constructive` | `b64ffee19b98199afd657a5d3efeb8bc4415bb0c` | 5 / 663 | #6 closed, unmerged | Historical content audit required |
| `work/qec-discovery-constructive-clean` | `b44c46101542b8cc407d0629a99908b332c4159f` | 0 / 651 | #7 closed, unmerged | Contained in PR history |
| `work/qec-general-subsystem-search` | `577e4396148fe0a176227e46cfd3be2b5a94cb7a` | 4 / 657 | — | Historical content audit required |
| `work/qec-general-subsystem-search-stage` | `a7d4be03a43adeb299be2bf67756b9bed6db8216` | 0 / 656 | #8 closed, unmerged | Contained in PR history |
| `work/qecx-independent-validation` | `0c78b090ca7209347f8ac7a2336186a75d286e9e` | 0 / 662 | #5 closed, unmerged | Contained in PR history |
| `work/scientia-x-foundation` | `71a9ef745b4eabc208fd97f8ee8e0fe216856a35` | 0 / 529 | #9 merged | Contained in PR history |
| `work/stage-review-fixes` | `d2d062fd6e26ecf6d8f5ed6e9f5668f9655b601f` | 0 / 211 | #42 merged | Contained in PR history |
| `work/state-model-default` | `829266691c7444f21949983ef02900bd38716e72` | 7 / 478 | #11 closed, unmerged | Historical content audit required |

## Mandatory ongoing control (INT-04/05/06)

At each increment refresh GitHub branch and PR lists (follow pagination),
pin every newly created candidate and its parent, verify reachability
before merging or removing it, preserve old negative evidence, and update
this register plus TODO/progress. Track candidate branches until their
reviewed content is in stage; an unmerged PR is not the same as a
missing implementation. New branch divergence requires investigation
rather than a force merge. This is a preservation and integration
register, not release authorization. No code change, stage merge, branch
deletion or new PR performed for this update.


## Owner-authorized consolidation continuation — 14 December 2026

The live GitHub branch list matched the 59-row inventory. Only the authoritative
PR branch and fused-snapshot candidate had advanced. The owner explicitly
authorized cleanup after useful content is integrated, not blind deletion.

- PR #41 at ef37f5a6 passed all seven workflows; engineering job
  151406972259 showed direct and sdist-derived 15/15 smoke checks.
- Fast-forwarded PR #41 to 87fe32a2 (two commits, no force push), including
  this register and the fused snapshot helper. New CI exposed managed
  checkpoint identity errors: geometry run 49217575304 had 2 failures,
  159 passes; discovery run 49217575276 had 1 failure, 653 passes and
  1 skip. The shared checkpoint identity and reader repair was pushed
  as c616e2d9cd6a081d3754b2d79e7005267b0d4e8c, including helper version
  binding in physical and metered ledgers. Revalidation required.
- Rechecked all 22 ancestry-contained refs against c616e2d9; all had
  zero ahead commits. Rechecked the 22 historical merged PR records:
  all exact original tip SHAs matched, merged_at was present and base
  was stage. These are integration-history findings, not claims that
  every historical file remains unchanged.
- All 13 historical audit rows received targeted source/test/document
  examination. The following table records concrete evidence and
  conservative disposition. Common changed README, workflow, metadata
  and cumulative research-charter edits are not blindly restored.
  Remaining shared-file differences and exact final-head CI must be
  checked before destructive cleanup.

| Historical branch | Evidence | Disposition |
|---|---|---|
| qec-x-ci-validation | All 162 old test lines occur in order in current 353-line test. | Superseded test branch. |
| research/umsd-002-pde-operator-algebra | Invariants/PDE implementations, tests and both dedicated docs match blob SHA. | Superseded by merged clean PDE and invariant PRs. |
| research/umsd-006-system-equivalence | All old substantive test lines retained; same public definitions and larger exact budgeted implementation; revised direction doc exact. | Retain stronger successor. |
| research/umsd-013-polyhedral-counterexamples-rebased | All old substantive test lines retained; all old definitions retained with newer coefficient and arithmetic guards. | Retain stronger successor. |
| research/umsd-014-polyhedral-crossvalidation | Original 40 mixed-domain fixtures absent as a test module; newer cross-check has different seeded coverage. | Restore tests with current Z3 oracle; see [historical cross-validation](umsd_polyhedral_crossvalidation_v0.1.md). |
| research/umsd-015-polyhedral-stress | Stress test blob exact; successor docs retain stress and witness checks. | Superseded. |
| research/umsd-018-frozen-cross-domain-fixtures | Frozen JSON, tests, checker script, fixture doc and delegated review all exact. | Superseded by preserved fixture set. |
| research/umsd-019-fundamental-research-architecture | Sole unique doc blob exact. | Already represented. |
| research/umsd-020-ai-review-xdomain-v1 | Sole unique review doc blob exact. | Already represented. |
| research/umsd-lean-verification-v1 | Original theorem names retained; typed generated semantic declarations replace old semanticCompatible helper; fixture/checker blobs exact. | Retain newer Lean verification and digest binding. |
| work/qec-discovery-constructive | Constructive code exact; all original substantive test lines retained. | Superseded. |
| work/qec-general-subsystem-search | Old function definitions and substantive test lines retained in expanded verifier/search code. | Retain successor; old search bounds not blindly restored. |
| work/state-model-default | Study 33 registration/results/logs and 16 evidence blobs exact; run33, tests, domain and regression driver exact; old xe.c lines retained in order; config default off, explicit off regression and newer archive boundary retained. | Preserve negative findings and useful engine repair; do not flip default. |

No final stage promotion or branch deletion is claimed here.
A full clone could not be obtained in the local environment (DNS unavailable).
GitHub connector exposes branch reads, creation and ref updates, but no
branch deletion action. An independently authorized Git client or GitHub
UI will be needed to delete audited refs after final promotion. Do not
delete changed heads or unreviewed content; retain exact SHAs above.


## Promotion and single active feature branch — 14 December 2026

PR #41 merged by owner authorization at 3f1655060c7150bfae8be48e5df1c9a539df6c58.
Exact validated candidate a0a224e546252fae3454327dceb2005ffedd55b0 has identical
file content to the merge. All seven PR workflows passed. Independent human
and scientific reviews are not claimed. Historical deletion is deferred.
Do not use the historical retirement manifest to delete a now-reused feature
ref. Refresh exact refs and review before any later retirement. Reuse
rdte-v-obstruction-synthesis for the next increment, one feature ref and one
PR to stage; do not create candidate branches or move a running CI head.

## PR #43 handoff — 15 December 2026

Owner authorizes software consolidation into stage and a single successor branch `scientia-x-todo-continuation` from the exact resulting stage head. See [frozen handoff and all 85 open TODOs](pr43_stage_handoff.md). This records the intended transition, not a completed merge. Keep exact-head CI, preserve evidence and do not close research gates by merging software. The historical branch deletion limitation remains.
