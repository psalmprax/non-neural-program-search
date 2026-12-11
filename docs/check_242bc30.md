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
  state event records the numbers it computed. Replay recomputes the event,
  compares its numbers with the record within a stated tolerance, checks the
  fingerprint against the state rebuilt from the record, and continues from
  the record.
- **What it restores.** The original defect, a ledger written on one machine
  being refused on another, is gone: a ledger of 47 events written with one
  set of the C library's maths routines reopens with the other, in both
  directions, and the reader ends with the writer's state.
- **What it costs.** At 256 particles and two hypotheses an observation event
  is about 12 kB and a rejuvenation event about 24 kB, against 0.8 and 1.3 kB.
  A ledger of 747 events took 34 s to write against 46 s before, and 34 s to
  reopen against 29 s (section 7).
- **A second change, to the ledger.** `EvidenceLedger` checked every earlier
  event on each read and each append. It now checks everything when it is
  opened, on `verify()`, and whenever SQLite reports a change other than the
  ledger's own last append (section 13). This narrows when the full check
  runs, so it is a commit of its own with its own tests.
- **Two older test defects.** Running the whole test directory, as the
  specification asks, found a test whose result depended on the order of
  test files and two tests that counted as passed when they had skipped
  their work. Both were already on `stage`; both are repaired (section 9).
- **Tests.** The test that failed passes unchanged. 49 tests were added in
  the same file, which now has 70, and 8 for the ledger. Breaking any one of
  18 pieces of the replay code, or of 7 pieces of the ledger's verification,
  makes at least one test fail.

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
- **B**, the state stored in the event (for the repaired code, the state
  rebuilt from the numbers the event records);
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

The changes to replay are in `src/scientia_x/continuous.py`.

**Loading is exact.** `from_dict` keeps stored weights exactly as written when
they sum to one within 1e-12, and normalises them otherwise, as before. A
belief written with `to_dict` now always loads back equal to itself.

**An event records the numbers it computes.** An observation computes two
things: the hypothesis posterior and the particle weights of the observed
experiment. Its event records them, as `state_after` with the entries
`posterior` and `weights`. A rejuvenation computes new particles, and its
event records them, as `state_after` with the entry `particles`. Everything
else in the state follows exactly from the state before. An observation
leaves particles and prior as they were and adds its measurement to the
conditioning history. A rejuvenation leaves prior and history as they were
and makes the weights uniform. The fingerprint in the event still covers
every experiment in full. These events have `schema_version` 2. Registration
events are unchanged and keep version 1.

**Replay keeps two checks apart**, as the specification asks.

1. *Integrity, exact.* The hash chain is verified before replay. The record
   must hold exactly the entries of its kind, with one weight for each
   particle (or one particle for each weight), finite numbers, no negative
   weight, and weights that sum to one within 1e-12. The state rebuilt from
   the state before and the record must have exactly the fingerprint in the
   event.
2. *Numerical agreement, within a tolerance.* Replay recomputes the update
   from the state it holds, or reruns the rejuvenation from its recorded seed
   and settings, and compares its own numbers with the recorded ones.

The archive then continues from the recorded numbers, so the next event
starts from the state its writer started from.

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
A registration event still carries whole experiments, and each must be in
canonical form: loading it and writing it out again must give the recorded
text exactly.

**A check before writing.** An event cannot be removed once written. Before
recording an event the archive rebuilds the experiment from the record it is
about to write, as a reader would, and refuses to write when the result is
not equal to the state it holds. With the old loader put back, this check
alone turns the failure of section 3 into a refusal at the moment of writing
(`refusing to record a state that would not replay: the experiment is not
rebuilt equal to itself from its weights`).

**Ledgers in the earlier form.** State events written by `72fdfb3` or earlier
have schema 1 and no state. They replay as before, by exact fingerprint, where
arithmetic matches the writer's bit for bit. Elsewhere replay stops with:

> continuous posterior replay mismatch at event 3: this event has schema 1,
> which records only a fingerprint of the state, and the state recomputed
> here has a different fingerprint. Schema 1 events replay only where
> floating-point results equal the writer's bit for bit; the writer's state
> cannot be recovered from the event, so either its contents were changed or
> it was written with a maths library that rounds differently from this one

Nothing is rewritten. New events appended to such a ledger use schema 2, and
the mixture replays.

Two other forms were written only by commits of this pull request that were
never merged. Both are refused, and the refusal says which form it met
(`earlier_ledgers.txt`):

| Written by | Form | Refusal |
|---|---|---|
| `590c440` to `242bc30` | schema 1 with a state attached | `does not have the fields of schema 1: unexpected ['state_after']` |
| `98c3659` to `2a8c953` | schema 2 with the whole experiment in every event | `state record at event 2 holds a whole experiment. Only the unmerged commits 98c3659 to 2a8c953 wrote that form under schema 2, and it is not supported` |

## 6. What was kept from commits 590c440 to 242bc30, and what was replaced

Kept: the idea of recording state in the event, the numerical comparison
of rejuvenation diagnostics, the two tests
`test_continuous_replay_comparison_tolerates_subprecision_roundoff` and
`test_persistent_archive_replays_across_small_likelihood_roundoff`, and every
change outside this module (the 28-qubit figure and its regression test, the
corrected protocol documents, the neutral name for the 15-qubit reference).

Replaced:

- **The loader**, for the reason in section 3.
- **Whole-archive snapshots in every observation event.** They were added in
  `896639b`, apparently as an attempt on the same failure. The snapshot was
  never incomplete.
- **Whole-experiment snapshots, in the first version of this repair.** Commits
  `98c3659` to `2a8c953` recorded the observed experiment in full. An
  experiment carries its conditioning history, which gains an entry with
  every observation, so each event was larger than the one before: over 160
  observations an observation event grew from 36 to 44 kB, and the ledger
  held 7.3 MB of event text against 2.7 MB now (`event_sizes.txt`). Schema 2
  was narrowed to the numbers an event computes before the pull request was
  merged, so no ledger outside this branch holds the wider form.
- **Rejuvenation replay that did not recompute.** At `242bc30` a recorded
  rejuvenation was adopted without running it. An event carrying any particles
  at all, with a matching fingerprint, would then have been accepted. Replay
  now reruns the rejuvenation and compares. The test that required it not to
  run, `test_rejuvenation_replay_restores_recorded_state_without_recomputing`,
  is replaced by
  `test_rejuvenation_replay_runs_the_rejuvenation_again_and_then_adopts_the_record`
  and by nine tests that alter a rejuvenation event.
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
it; the repaired code says why. Ledgers written by `242bc30` and by `2a8c953`
are refused with the messages of section 5.

**Size** (`timing.txt`, `event_sizes.txt`), 256 particles and two hypotheses,
with a rejuvenation after every sixth observation:

| | `72fdfb3` | Repaired |
|---|---:|---:|
| Observation event | 0.8 kB | 12 kB |
| Rejuvenation event | 1.3 kB | 24 kB |
| Registration event | 60 kB | 60 kB |
| Event text, 47 events | 99 kB | 703 kB |
| Event text, 187 events | 220 kB | 2,700 kB |
| Event text, 747 events | 704 kB | 10,524 kB |

An observation event holds 512 weights and a rejuvenation event 512 particles
of two numbers each, at about 22 bytes a number. The size of an event does
not depend on the length of the ledger: over 640 observations the smallest
observation event is 11.4 kB and the largest 12.9 kB.

**Time** (`timing.txt`), on the same ledgers:

| | `72fdfb3` | Repaired |
|---|---:|---:|
| Write 47 events | 0.7 s | 0.7 s |
| Write 187 events | 4.7 s | 3.6 s |
| Write 747 events | 45.9 s | 34.1 s |
| Reopen 47 events | 0.8 s | 0.7 s |
| Reopen 187 events | 3.0 s | 3.7 s |
| Reopen 747 events | 29.2 s | 34.0 s |

These are single runs on a shared machine. An earlier run of the same script
gave 40.2 and 33.2 s for writing 747 events and 29.3 and 35.0 s for
reopening them, so differences of a few seconds are within the noise.

Writing is no slower than before because of the ledger change of section 13.
Without it every append would check all earlier events, which now hold 15
times as much text.

Time still grows faster than the number of events, in both versions. The
profile of reopening 747 events (`profile_reopen_747_events.txt`) shows where:
the 106 rejuvenations take 134 of 150 s under the profiler and the 640
observations 12 s. A rejuvenation evaluates every particle against every
measurement in the conditioning history, so each one costs more than the one
before. That belongs to the move step itself and is the same when writing.
Replay has to run it again to check the record.

## 8. Tests

`src/test_scientia_x_continuous.py` has 70 tests. 21 are unchanged from
`242bc30`, the test that failed among them. 49 are new:

- the cause: a belief whose weights do not sum to exactly one loads back
  unchanged (found with the Mersenne Twister, division and exact summation
  only, so the same belief is found on every platform);
- state events record the numbers they compute and nothing else;
- a reopened archive holds exactly the written state, for one event, for the
  two-observation case and for a nine-step run over both experiments with a
  repeated value, censoring on both sides and two rejuvenations; recorded
  snapshots are returned bit for bit; the reopened archive goes on writing;
- replay with every log likelihood moved by one unit in the last place, with
  the noise on the writer's side and on the reader's side: the reader ends
  with the writer's fingerprint, which differs from the one it would compute
  itself. This runs with 64 particles and with 237, a count for which the
  uniform weights left by a rejuvenation sum to 1.0000000000000002;
- the same with the real routines, in a second process, where the machine
  allows it (the test skips, saying why, where it does not);
- 19 altered observation events, each written through the ledger's own
  `append` so that its hash and chain are valid: a shifted posterior, tilted
  weights, weights changed by one part in a billion, weights that do not sum
  to one, a negative weight, a missing weight, the weights of one hypothesis
  only, particles in an observation record, a whole experiment in the
  record, a wrong fingerprint, a changed measurement, an unknown experiment,
  the other experiment, a wrong event identity, an added field, a missing
  state, an unknown schema, the old schema with a state attached, and events
  out of order;
- 9 altered rejuvenation events: moved particles, changed diagnostics, a
  changed seed, a particle outside the supported range, a missing particle,
  weights in the record, a whole experiment in the record, a wrong
  fingerprint and an added field. Each of the 28 is refused with the message
  that names its fault;
- an edit of the database file is refused by the ledger before replay;
- registration accepts the same model rebuilt with last-bit differences and
  keeps the record, refuses a registration whose summary numbers do not
  follow from its particles, and still refuses six different models;
- ledgers in the earlier form replay, can be extended, and say why they
  cannot replay under other round-off;
- the archive refuses to write a record from which its state would not be
  rebuilt;
- a stale writer adds nothing and keeps its state;
- the tolerance grows with the size of the log terms and not otherwise; an
  observation 1,000 standard deviations from a tight cloud replays under
  other round-off, and a deliberate change to it is refused.

**Do the tests constrain the code?** `run_mutations.py` breaks one piece of
the implementation at a time and runs the file (`mutations.json`,
`mutations.txt`):

| Change to the implementation | Tests that fail |
|---|---:|
| None (control) | 0 of 70 |
| Loading renormalises weights again (the cause at `242bc30`) | 15 |
| Observation replay skips the numerical comparison | 4 |
| A registration need not be in canonical form | 1 |
| Observation replay skips the fingerprint check | 2 |
| Observation replay continues from its own recomputation | 7 |
| Rejuvenation replay trusts the recorded state | 3 |
| Unexpected or missing event fields are ignored | 4 |
| Registration accepts any model with the same names | 1 |
| Registration keeps the caller's numbers | 3 |
| Nothing is checked before writing | 1 |
| Tolerance loosened to 1e-3 | 6 |
| Tolerance tightened to 1e-17 | 8 |
| Fingerprint-only events accepted without their fingerprint | 1 |
| Writer records events in the old form | 27 |
| Recorded weights need not sum to one | 1 |
| Tolerance does not grow with the size of the log terms | 2 |
| The shape of a state record is not checked | 2 |
| The whole-experiment form is not recognised | 2 |

A mutation that one test notices is noticed, but narrowly. Five rows rest on
a single test each.

## 9. CI commands, the whole test directory, and the tests that skip

`run_ci_locally.sh` runs every command of both workflows and then, as a last
step that is not part of CI, the whole test directory, as section 8.2 of the
specification asks (`cd src && python -m pytest -q -rs`).
`ci_commands_run_locally.txt` holds the result for the commit that carries
this document.

The run over the whole directory found two defects in tests that were already
on `stage`. Both are repaired.

- **A result that depended on the order of test files.**
  `test_nnps.py::test_chain_loop_small` needs the chain language with
  programs of up to 7 steps. `dsl.py` fixes the length when it is first
  imported (`TN_MAXLEN`, 5 when unset), and `test_nnps.py` asks for 7 only if
  nothing has imported `dsl` before it. In a run over the whole directory
  pytest imports `test_featsynth.py` and `test_lab.py` first, both import
  `dsl`, and the test failed: 685 passed, 1 failed. CI does not run those files, so CI
  did not see it. The loop now runs in a process of its own with the length
  set; its assertions are unchanged.
- **Skips that counted as passes.** When a data file kept outside the
  repository was missing, `test_nnps.py::test_synthesize` left out its part
  with study 28's trained string scorer and `test_xe.py::test_time_limit` left
  out everything, and both counted as passed, which is what happened on CI.
  The scorer part is now a test of its own and the time limit is checked by
  one test per vocabulary. Each is skipped, with its reason, when its file is
  missing.

*Later on 9 December*, in the run over the whole directory on the Phase 1 branch,
`test_xe.py::test_time_limit_integer_lists` failed, and again in 3 of 3 runs on its own: the compiled engine
overran its 1 s time limit by up to 0.37 s on that task. It passed in the runs above, so whether it fails
depends on the machine's speed. It skips on CI. See [`open_questions.md`](open_questions.md), section 15.
Repaired the same day: the value store's table no longer hashes every stored value again when it grows
(360 of 360 searches identical to the earlier build; overruns now at most 0.025 s;
[`results/phase1/xe_time_limit.txt`](../results/phase1/xe_time_limit.txt)).

Six files named like tests, `test_chain.py`, `test_codec.py`,
`test_fchain.py`, `test_featsynth.py`, `test_lab.py` and `test_study3.py`, are
scripts whose checks run from `main()`. Pytest collects nothing from them and
CI does not run them. Run as scripts here, the first five pass.
`test_study3.py` needs jax, from the repository's `studies` extra, which
neither CI nor this check installs; it was not run.

Tests that skip themselves on a CI runner, where the data caches, the study 30
files and the WebAssembly toolchain are absent:

| Test | Reason given |
|---|---|
| `test_strings.py` (2 tests) | study 30 development files, and the study 30 scorer, are kept outside the repository |
| `test_strings.py`, `test_cmx.py` (1 each) | no clang, wasm-ld or node |
| `test_nnps.py::test_synthesize_with_the_trained_string_scorer` | study 28's trained string scorer is kept outside the repository |
| `test_xe.py::test_time_limit_bit_vectors`, `_integer_lists`, `_strings` | study 28 test tasks are kept outside the repository |
| `test_a_ledger_written_with_one_set_of_c_library_maths_routines_reopens_with_the_other` | only where the machine has no second set of maths routines to switch to |

The CI logs are kept on a storage host that this machine cannot reach, so this
list comes from the tests' own conditions and not from the logs. On this
machine every one of these tests runs.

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
- What an observation or rejuvenation leaves unchanged is not recorded. That
  is sound for this model, where an observation changes only weights and
  history. A later model in which an observation also moved particles would
  need a new schema version.
- The size and time costs of section 7. Reopening a long ledger is dominated
  by rerunning rejuvenations, and nothing here shortens that.
- The ledger no longer checks everything on every read (section 13).

## 12. How to reproduce

```
git worktree add ../at-72fdfb3 72fdfb3
git worktree add ../at-242bc30 242bc30
git worktree add ../at-2a8c953 2a8c953
bash scripts/check_242bc30/reproduce.sh python src ../at-72fdfb3/src ../at-242bc30/src results/check_242bc30 ../at-2a8c953/src
bash scripts/check_242bc30/run_ci_locally.sh python . /tmp/ci-run
```

The last argument of `reproduce.sh` is optional; without it the blocks about
`2a8c953` are left out. The whole script takes about ten minutes.
The switch of maths routines needs glibc on x86-64 and a processor with fused
multiply-add. Timings depend on the machine; the figures above are from two
cores of a Xeon that reports 2.1 GHz.

## 13. When the ledger checks its chain

`EvidenceLedger` in `src/scientia_x/core.py` used to read and check every
event, its hash and its place in the chain, on each read of `events`, each
`get_event` and each `append`. Writing n events therefore cost in proportion
to n squared, for every user of the ledger. With fingerprint-only events that
was tolerable. With events that carry numbers it was the largest part of the
writing time: 8.2 of 12.4 s for 80 observations at commit `98c3659`.

**The rule now.** The ledger remembers what SQLite reported when it last
checked everything, and checks everything again unless none of three counters
has moved:

| Counter | Moves when |
|---|---|
| `PRAGMA data_version` | another connection commits, in this process or another |
| `PRAGMA schema_version` | a table or trigger is created or dropped |
| `total_changes` of the ledger's connection | that connection inserts, updates or deletes a row |

`verify()` always checks everything, and so does opening a ledger. After its
own append the ledger keeps its earlier check only if exactly one row was
added and nothing else moved; the new event was built on the checked latest
hash inside the same transaction. Any exception discards the earlier check.

`sqlite_change_counters.txt` records how the counters behave under SQLite
3.45.1 in WAL mode. A commit by another connection, a dropped trigger, and an
update or delete through the ledger's own connection each move one of them.
The ledger's own reads and automatic checkpoints move none. A checkpoint by
another connection moves `data_version`, which costs one further full check
and nothing else.

**What this gives up.** A change made to the database file without going
through SQLite, while a ledger object is open, moves none of the counters. It
is found the next time the ledger is opened or `verify()` is called, and no
longer at the next read. The old code read every event again at each read
and could have found such a change sooner; whether it did would depend on
what SQLite had cached, and that was not measured. The ledger was never
protection against someone who can replace the file (`docs/scientia-x.md`,
"Implemented primitives"), so what it promises is unchanged, but a caller who
wants the old behaviour has to call `verify()` before reading.

**Tests** (`src/test_scientia_x.py`, eight new, 34 in the file). Appending and
reading do not recheck a ledger that nobody else changed, in memory and on
disk. A commit by another connection makes the next use check everything.
Tampering through another connection, and through the ledger's own
connection, is found at the next read or append. A deleted event is found at
the next append. A refused append makes the next use check everything. A
change that slips in while an append is in progress is found at the next use.

`run_ledger_mutations.py` breaks seven pieces of this logic one at a time and
runs the three test files that use the ledger, 112 tests
(`ledger_mutations.txt`):

| Change to the implementation | Tests that fail |
|---|---:|
| None (control) | 0 of 112 |
| Commits by other connections are not noticed | 1 |
| Rows changed through the ledger's own connection are not noticed | 2 |
| Changes of schema are not noticed | 1 |
| An append keeps the earlier check whatever else changed | 1 |
| A refused append keeps the earlier check | 1 |
| `verify()` answers from memory instead of reading the events | 2 |
| Reads and appends always check everything (the old behaviour) | 3 |
