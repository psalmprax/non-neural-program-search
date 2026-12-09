# Check of pull request head 242bc30: why continuous replay failed, and the repair

9 December 2026. This is Phase 0 of
[`implementation_and_validation_spec.md`](implementation_and_validation_spec.md):
reproduce the failing replay test, find its cause by comparison and not by
assumption, repair it without weakening the integrity check, and return both
CI workflows to green before anything new is added.

Scripts: `scripts/check_242bc30/`. Results: `results/check_242bc30/`.
`scripts/check_242bc30/reproduce.sh` regenerates every result file named
below; section 12 says how to run it.

## 1. Summary

- **The failure.** At head `242bc30`, reopening a ledger with two
  observations stopped with `continuous posterior replay mismatch at event 3`.
- **The cause.** Loading a stored belief divided its weights by their sum a
  second time. The sum of weights that are already normalised is often
  1.0000000000000002 and not 1, and dividing by it moves some weights by one
  unit in the last place. The loaded state was then no longer the stored
  state, and its fingerprint did not match. Nothing was wrong with the
  snapshot, the experiment map or the order of updates.
- **The repair.** A stored belief now loads back exactly as written. Each
  state event records the state it produced; replay recomputes the event,
  compares the result with the record within a stated tolerance, checks the
  fingerprint against the record, and continues from the record.
- **What it restores.** The original defect, a ledger written on one machine
  being refused on another, is gone: a ledger of 47 events written with one
  set of the C library's maths routines reopens with the other, in both
  directions, and the reader ends with the writer's state.
- **What it costs.** Events are about 17 times larger and writing a long
  ledger is about 12 times slower (section 7). Neither is repaired here.
- **Tests.** The test that failed passes unchanged. 40 tests were added or
  rewritten in the same file, which now has 61. Breaking any one of sixteen
  pieces of the implementation makes at least one of them fail.

## 2. Reproducing the failure

The specification records core CI run 48191967904 on `242bc30` as 190 passed,
4 skipped, 1 failed, the failure being
`test_persistent_archive_updates_hypothesis_and_parameter_posteriors_and_replays`.

The same commit was installed as CI installs it (`pip install -e
".[core-tests]"`) under Python 3.12.3, the version CI uses, with numpy 2.5.5,
lightgbm 4.7.0, z3 5.5.0 and pytest 9.2.0 on x86-64 Linux with glibc 2.39:

```
cd src && python -m pytest test_scientia_x_continuous.py -q
1 failed, 21 passed
scientia_x.core.LedgerIntegrityError: continuous posterior replay mismatch at event 3
```

The failure does not depend on the machine: it is the same test and the same
event as in CI.

## 3. Field-by-field comparison

`replay_fields.py` repeats the test's scenario: a registration, an exact
observation on the experiment `wide` (event 2) and a right-censored one on
`limited` (event 3). For each observation event it compares three versions of
the state:

- **A**, the state the writing process held after the event;
- **B**, the state stored in the event;
- **C**, the stored state after loading it with `from_dict` and writing it
  out again with `to_dict`.

At `242bc30` (`results/check_242bc30/replay_fields_242bc30.txt`):

| | Event 2 | Event 3 |
|---|---|---|
| A against B | identical | identical |
| B against C | identical | 263 values differ, all in `limited` under `H_HIGH` |
| Which values | | 256 weights (by at most 2 units in the last place) and the 7 summary numbers computed from them |
| Sum of the stored weights of `limited` under `H_HIGH` | 1.0 | 1.0000000000000002 |
| Sum of every other stored weight vector | 1.0 | 1.0 |
| Fingerprint recorded, of A and of B | `1b7c6ed7…` | `86b63414…` |
| Fingerprint of C | `1b7c6ed7…` | `3905d2e1…` |

So the snapshot was complete and was stored correctly (A equals B), and the
recorded fingerprint was the fingerprint of the stored state. What changed the
state was loading it. `CorrelatedGaussianParameterBelief.from_dict` built the
belief through the ordinary constructor, which divides the weights by their
sum. For the three weight vectors whose sum is exactly 1 that changes nothing.
For the fourth the sum is one unit in the last place above 1, the division
moves most of the 256 weights, and the fingerprint of the loaded state is a
different one. Event 2 passed only because every weight vector it stored
happened to sum to exactly 1.

After the repair (`replay_fields_repaired.txt`) B and C are identical at both
events and all four fingerprints agree, with the same weight sum of
1.0000000000000002.

Why this had not shown before: up to `72fdfb3` replay never loaded a state. It
recomputed every state from the registration and compared fingerprints. The
loader was first used on recorded states by the repair attempt in `05b01e9`.

## 4. The defect that the first repair set out to fix

Up to `72fdfb3` an event recorded only a SHA-256 fingerprint of the state,
taken over every number at full precision, and replay required the recomputed
state to have exactly that fingerprint. The C library's maths routines do not
round the last bit identically everywhere. glibc on x86-64 holds two sets,
with and without fused multiply-add, and picks one by processor; the
environment variable `GLIBC_TUNABLES=glibc.cpu.hwcaps=-FMA,-FMA4` forces the
second. Run on 300,000 arguments each (`maths_routines.txt`):

| Function | Results that differ | Largest relative difference |
|---|---:|---:|
| `exp` | 202 | 2.2e-16 |
| `log` | 6 | 2.1e-16 |
| `log2` | 22 | 2.2e-16 |
| `log1p` | 38 | 2.1e-16 |
| `erfc` | 129 | 3.1e-16 |
| `erf` | 1 | 1.1e-16 |
| `sin` | 221 | 2.2e-16 |
| `cos` | 233 | 2.2e-16 |
| `pow` | 226 | 2.2e-16 |
| `sqrt` | 0 | 0 |
| `random.gauss` | 180 | 3.6e-16 |
| `random.betavariate` | 268 | 4.7e-16 |

A difference in one result in several thousand, of one unit in the last place,
is enough to change a fingerprint. A ledger written by `72fdfb3` with one set
of routines is refused by `72fdfb3` with the other
(`earlier_ledgers.txt`), although the hypothesis posterior is the same to 16
digits. The fingerprint printed in
`docs/results_scientia_x_continuous_001.md` cannot be reproduced on another
machine for the same reason, and a note there now says so.

## 5. The repair

All changes are in `src/scientia_x/continuous.py`.

**Loading is exact.** `from_dict` keeps stored weights exactly as written when
they sum to one within 1e-12, and normalises them otherwise, as before. A
belief written with `to_dict` now always loads back equal to itself.

**An event records what it changes.** An observation event carries the
hypothesis posterior and the observed experiment; a rejuvenation event carries
the rejuvenated experiment. The fingerprint in the event still covers all
experiments. These events have `schema_version` 2. Registration events are
unchanged and keep version 1.

**Replay keeps two checks apart**, as the specification asks.

1. *Integrity, exact.* The hash chain is verified before replay. The recorded
   state must be in canonical form, meaning that loading it and writing it out
   again gives the recorded text exactly, and the fingerprint in the event
   must be the fingerprint of that state.
2. *Numerical agreement, within a tolerance.* Replay recomputes the update
   from the state it holds, or reruns the rejuvenation from its recorded seed,
   and compares the result with the recorded state.

The archive then continues from the recorded state, so the next event starts
from the numbers its writer started from.

**The tolerance** is `REPLAY_TOLERANCE = 1e-12`, measured relative to the
natural size of each quantity: relative difference for probabilities, total
variation distance for weights, the largest difference as a share of the
largest mean for particle means, and so on (the table is in
`docs/scientia-x.md`). Measurement units therefore do not matter. For an
observation it is multiplied by one plus the largest magnitude among the log
evidence and the log predictive likelihoods. `far_observation.txt` shows why:
for a particle cloud much narrower than the measurement noise, with every log
likelihood moved by one unit in the last place,

| Observation, in noise standard deviations from the cloud | Log evidence | Change in the weights (total variation) | Relative change in the smaller probability | Tolerance applied |
|---:|---:|---:|---:|---:|
| 5 | -12 | 9.7e-16 | 0 | 1.3e-11 |
| 100 | -4,972 | 4.5e-13 | 9.1e-13 | 5.0e-9 |
| 1,000 | -499,683 | 1.0e-12 | 1.2e-10 | 5.0e-7 |
| 30,000 | -4.5e8 | 0 | 0 | 4.5e-4 |

At 1,000 standard deviations the round-off exceeds 1e-12, so a fixed tolerance
would refuse a valid ledger; at 30,000 all weight sits on one particle and
round-off no longer reaches the result. The scaled tolerance stays three to
four orders of magnitude above the round-off and far below a deliberate
change. For a rejuvenation the tolerance is multiplied by one plus the moves
per particle.

**Registration.** A caller's model that agrees with the registered model
within the tolerance is accepted and the archive starts from the registered
numbers. A model that differs by more raises `LedgerConflictError` as before.

**A check before writing.** An event cannot be removed once written. The
archive loads each snapshot back before recording it and refuses to record one
that does not come back equal. With the old loader this check alone turns the
failure of section 3 into a refusal at the moment of writing.

**Ledgers in the earlier form.** State events written by `72fdfb3` or earlier
have schema 1 and no state. They replay as before, by exact fingerprint, where
arithmetic matches the writer's bit for bit. Elsewhere replay stops with:

> continuous posterior replay mismatch at event 3: this event has schema 1,
> which records only a fingerprint of the state, and the state recomputed
> here has a different fingerprint. Schema 1 events replay only where
> floating-point results equal the writer's bit for bit; …

Nothing is rewritten. New events appended to such a ledger use schema 2, and
the mixture replays. Events written by the unmerged commits `590c440` to
`242bc30` carry a state under schema 1 and are refused with `does not have the
fields of schema 1: unexpected ['state_after']`.

## 6. What was kept from commits 590c440 to 242bc30, and what was replaced

Kept: the idea of recording the state in the event, the numerical comparison
of rejuvenation diagnostics, the two tests
`test_continuous_replay_comparison_tolerates_subprecision_roundoff` and
`test_persistent_archive_replays_across_small_likelihood_roundoff`, and every
change outside this module (the 28-qubit figure and its regression test, the
corrected protocol documents, the neutral name for the 15-qubit reference).

Replaced:

- **The loader**, for the reason in section 3.
- **Whole-archive snapshots in every observation event.** They were added in
  `896639b`, apparently as an attempt on the same failure. The snapshot was
  never incomplete, and only one experiment changes per event, so only that
  one is recorded now.
- **Rejuvenation replay that did not recompute.** At `242bc30` a recorded
  rejuvenation was adopted without running it. An event carrying any particles
  at all, with a matching fingerprint, would then have been accepted. Replay
  now reruns the rejuvenation and compares. The test that required it not to
  run, `test_rejuvenation_replay_restores_recorded_state_without_recomputing`,
  is replaced by
  `test_rejuvenation_replay_runs_the_rejuvenation_again_and_then_adopts_the_record`
  and by five tests that alter a rejuvenation event.
- **A call to `self._legacy_state_digest()`**, a method that did not exist.
  It sat on the path taken when a rejuvenation event without a recorded state
  failed its fingerprint check, and would have raised `AttributeError` there.
- **Tolerances with a fixed absolute part** (`abs_tol=1e-14` on every number).
  For quantities much smaller than 1 in their unit, such a rule compares
  almost nothing. Particles are now compared relative to their own size.

## 7. Measurements

**Across maths routines** (`cross_library.txt`). With the repaired code, a
ledger of 47 events (40 observations on two experiments, exact and censored,
and 6 rejuvenations) was written with each set of routines and reopened with
both. All four combinations reopen, and each reader ends with its writer's
fingerprint (`c0762632…` for one writer, `f48ac642…` for the other). The two
writers' states differ in their last bits, as section 4 predicts.

**Earlier ledgers** (`earlier_ledgers.txt`). A 47-event ledger written by
`72fdfb3` reopens with the repaired code and ends with the same fingerprint
as with `72fdfb3` itself. With the other set of routines both versions refuse
it; the repaired code says why.

**Size and time** (`timing.txt`, `profile_80_observations.txt`), 256 particles
and two hypotheses:

| | `72fdfb3` | Repaired |
|---|---:|---:|
| Event text, 47 events | 99 kB | 1,726 kB |
| Event text, 187 events | 220 kB | 7,306 kB |
| Write 47 events | 0.7 s | 4.0 s |
| Write 187 events | 4.0 s | 49.9 s |
| Reopen 47 events | 0.4 s | 1.5 s |
| Reopen 187 events | 2.5 s | 7.5 s |

The writing time grows with the square of the number of events in both
versions, because `EvidenceLedger.append` verifies every earlier event before
it adds one. With larger events that verification dominates: 8.2 of 12.4 s
when writing 80 observations. This is a real cost of the repair and it is not
addressed in this commit.

## 8. Tests

`src/test_scientia_x_continuous.py`, 61 tests, of which 40 are new or
rewritten:

- the cause: a belief whose weights do not sum to exactly one loads back
  unchanged (found with the Mersenne Twister, division and exact summation
  only, so the same belief is found on every platform);
- what events record;
- a reopened archive holds exactly the written state, for one event, for the
  two-observation case and for a nine-step run over both experiments with a
  repeated value, censoring on both sides and two rejuvenations; recorded
  snapshots are returned bit for bit; the reopened archive goes on writing;
- replay with every log likelihood moved by one unit in the last place, with
  the noise on the writer's side and on the reader's side: the reader ends
  with the writer's fingerprint, which differs from the one it would compute
  itself;
- the same with the real routines, in a second process, where the machine
  allows it (the test skips, saying why, where it does not);
- 17 altered observation events and 5 altered rejuvenation events, each
  written through the ledger's own `append` so that its hash and chain are
  valid: a shifted posterior, tilted weights, weights changed by one part in
  a billion, moved particles, a different history, a summary number that does
  not follow, weights that are not normalised, a wrong fingerprint, a changed
  measurement, an unknown experiment, another experiment's state, a wrong
  event identity, an added field, a missing state, an unknown schema, the old
  schema with a state attached, events out of order, changed diagnostics and
  a changed seed. Each is refused with the message that names its fault;
- an edit of the database file is refused by the ledger before replay;
- registration accepts the same model rebuilt with last-bit differences and
  keeps the record, and still refuses six different models;
- ledgers in the earlier form replay, can be extended, and say why they
  cannot replay under other round-off;
- the archive refuses to write a state that would not load back;
- a stale writer adds nothing and keeps its state;
- an observation 1,000 standard deviations from a tight cloud replays under
  other round-off, and a deliberate change to it is refused.

**Do the tests constrain the code?** `run_mutations.py` breaks one piece of
the implementation at a time and runs the file (`mutations.json`,
`mutations.txt`):

| Change to the implementation | Tests that fail |
|---|---:|
| None (control) | 0 of 61 |
| Loading renormalises weights again (the cause at `242bc30`) | 12 |
| Observation replay skips the numerical comparison | 6 |
| Snapshots need not be in canonical form | 2 |
| Observation replay skips the fingerprint check | 1 |
| Observation replay continues from its own recomputation | 5 |
| Rejuvenation replay trusts the recorded state | 3 |
| Unexpected or missing event fields are ignored | 4 |
| Registration accepts any model with the same names | 1 |
| Registration keeps the caller's numbers | 3 |
| Nothing is checked before writing | 1 |
| Tolerance loosened to 1e-3 | 7 |
| Tolerance tightened to 1e-17 | 6 |
| Fingerprint-only events accepted without their fingerprint | 1 |
| Writer records events in the old form | 22 |
| An observation may change an experiment it did not observe | 1 |
| Tolerance does not grow with the size of the log terms | 2 |

## 9. CI commands, and the tests that skip

`run_ci_locally.sh` runs every command of both workflows.
`ci_commands_run_locally.txt` holds the result for the commit that carries
this document.

Four tests in the core list skip themselves on a CI runner, as they did
before this change, and one new test can:

| Test | Reason given |
|---|---|
| `test_strings.py` (2 tests) | study 30 development files, and the study 30 scorer, are kept outside the repository |
| `test_strings.py`, `test_cmx.py` (1 each) | no clang, wasm-ld or node |
| `test_a_ledger_written_with_one_set_of_c_library_maths_routines_reopens_with_the_other` | only where the machine has no second set of maths routines to switch to |

## 10. The earlier traceback from the evolutionary checkpoint

The specification asks for the earlier local traceback to be reconciled with
the checked-out commit before any change is applied. The history settles it:

| Commit | 8 December | `rng_algorithm` is a checkpoint field | `from_dict` passes it | Core CI |
|---|---|---|---|---|
| `e4f8180` | 11:29 | yes | **no** | failed |
| `4476a97` | 11:35 | yes | **no** | cancelled |
| `0d1f488` | 11:40 | yes | yes | passed |

A traceback about a missing `rng_algorithm` argument belongs to a checkout of
one of the first two commits, or to an installed copy built from one. At the
current head `from_dict` passes the field and the seven checkpoint tests pass.
No change is needed. To see which copy a local run imports:

```
git rev-parse HEAD
python -c "import scientia_x; print(scientia_x.__file__)"
```

## 11. Limits

- The tolerance is a rule about numbers, not a proof. A party able to rewrite
  the ledger together with its hash chain can move a state by up to the
  tolerance per event. The hash chain does not protect against such a party
  in any case.
- A rejuvenation move is accepted or refused by a comparison. Round-off on
  another machine could tip one, by estimate about once in 1e12
  rejuvenations. Replay would then refuse that event on that machine. This
  has not been observed and is not tested.
- The second-process test exercises two sets of routines of one C library on
  one processor family. Other libraries and ARM hardware have not been tried.
- The size and time costs of section 7.

## 12. How to reproduce

```
git worktree add ../at-72fdfb3 72fdfb3
git worktree add ../at-242bc30 242bc30
bash scripts/check_242bc30/reproduce.sh python src ../at-72fdfb3/src ../at-242bc30/src results/check_242bc30
bash scripts/check_242bc30/run_ci_locally.sh python . /tmp/ci-run
```

The switch of maths routines needs glibc on x86-64 and a processor with fused
multiply-add. Timings depend on the machine; the figures above are from a
2.3 GHz Xeon.
