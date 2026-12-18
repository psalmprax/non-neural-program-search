# Project log

How the project got from its opening question to thirty-three studies, and what each step settled.
Full tables are in the [README](../README.md); this page is the short path through them.

## The opening question

What would a self-improving system look like that uses no neural networks and no transformers, is
better and faster, and mimics a quantum computer in classical form?

Two premises were corrected at the start.

- Large language models are not small quantum computers. They are classical programs.
- A classical machine cannot mimic quantum computation in general. Tensor networks are the classical
  tool that comes closest: they represent the weakly entangled part of quantum states efficiently,
  and that part is what this project borrowed.

## The design that was proposed

Four parts, none of them neural. The deciding experiment was chosen up front: can a tensor-network
"intuition" guide program search as well as a neural one?

| Part | What happened to it |
|---|---|
| Tensor network as the intuition that proposes the next step | Study 1: the first design (a Born-machine chain) failed. Study 2: a redesigned tensor train tied the neural net. Study 6: a tensor train over situation x operation scores operations it was never trained on (75.4% against 52.9%), though a neural net with the same inputs is 2.9 points ahead; in the study-7 loop trees beat it. |
| Hypervector memory | Tested in study 2 as a hypervector classifier and as an associative memory: 90.9% / 82.3% and 98.0% / 89.0% solved, against 98.4% / 92.2% for boosted trees. It works and was not the best. |
| A program library that grows | Study 2: mined sequences used as extra actions, without a learned guide, hurt (414 against 527 solved). Study 5: the same library used as feature programs gives the loop a head start. Study 7: as actions with a learned guide it helps on tasks with recurring structure (+23 to +32 of 1,000). |
| Gated self-rewriting | Not built. What exists is narrower: each round the loop rebuilds its own features, trees and library from its own solutions. It does not rewrite its own code. |

## The thirty-three studies

Every study fixed its pass/fail criteria before running on fresh seeds, and every reported solution
was re-executed.

1. **Study 1: tensor-network proposer against a neural proposer. Failed.** The Born-machine chain
   kept 86% and 45% of the neural net's gain over blind search in the two task regimes; the pass
   mark was 90% in both.
2. **Study 2: was the failure about tensor networks, or about that design? All hypotheses passed.**
   A tensor train that reads all the evidence at every step ties the neural net (94% to 100% of its
   gain). So do boosted trees and a log-linear model. Two interface changes lift every learner:
   letting the interpreter carry the program state, and generating features from a small grammar.
   A non-neural self-improvement loop matches the neural loop (953 / 882 against 947 / 868 solved of
   1,000).
3. **Study 3: five untested directions.** A language with a loop, variables and conditionals does
   not change the picture. Look-ahead through the interpreter is the largest single gain (84.6% to
   95.1% on 7-step programs). A neural net designed for raw examples learns from raw numbers what
   boosted trees need features for (96.7% against 86.7%). Backward search and a constraint solver
   do not help.
4. **Study 4: can the system produce its own features?** Yes, as tiny programs in its own language,
   selected from training data. Against the hand-written set: +0.6, +1.9 and -0.6 points. The formal
   test was inconclusive because the third interval touches the margin; nothing failed. Boosted
   trees on these features are level with the raw-number neural net.
5. **Study 5: the loop on features it builds itself, and its library as feature programs.** The
   loop ends higher on its own features in all 15 pools (+38, +18, +36 of 1,000). Library operations
   used as feature programs speed up the early rounds, but random 2-3 step sequences give about half
   of that and end level with it.
6. **Study 6: can the language grow to hundreds of operations?** Yes. With training data for every
   operation, all guides stay within about 2 points at 200 operations (80-82%), so the feared
   collapse of separate per-operation models did not happen. For operations held out of training,
   describing each operation by its behaviour is what matters: the tensor train reaches 75.4%
   against 52.9% for per-operation trees. The neural net with the same descriptions stays 2.9
   points ahead of the tensor train there.
7. **Study 7: the learned library as actions.** With a learned guide the library turns from harmful
   (study 2) to helpful on tasks with recurring structure: +23 to +32 tasks of 1,000 at the end of
   the loop, in every pool. On tasks without recurring structure it hurts slightly. Inside the loop,
   trees beat the tensor train.
8. **Study 8: a guide with no training.** Describing the transformation still needed and what each
   operation does in the same features, and ranking operations by agreement, solves 70% at 200
   operations with no training at all (blind 21%), beats trained per-operation trees on new
   operations, and lets the loop solve 2.7 times as many tasks before it has learned anything. In
   the loop this is a head start that fades by round 5.
9. **Study 9: hybrid guides.** A tensor train trained with id dropout, multiplied by the matching
   guide, is level with the neural net at 200 operations, with all operations trained and on unseen
   ones. Matching on generated features instead of hand-written ones falls 2.8 points short.
10. **Study 10: everything in one loop.** Faster to get there, same place at the end: about 910 of
   1,000, like the best earlier loop.
11. **Study 11: scale test on a standard benchmark language.** In a DeepCoder-style language of 38
   functions, boosted trees on features generated from the language itself are level with
   DeepCoder's neural architecture trained on the same data (70.8% against 68.6% within 10,000
   candidates) and ahead at a small budget. A Tsetlin machine written for the project learns
   (55.7%, against 38.1% blind) but is 15 points behind the trees.
12. **Study 12: practice tasks in the loop.** Training on random programs sampled from the system's
   own action distribution lifts the loop's end from about 907 to 942 of 1,000. Given the same
   number of executions as extra search instead, the loop without practice tasks reaches 936, so
   most of the gain is compute. The 910 ceiling of studies 5 and 10 was the search budget.
13. **Study 13: hybrids of the best parts.** Trees and the neural net together beat either alone on
   the scale test (74.4% against 70.8% and 68.6%). Every winning loop part together ends at 962 of
   1,000, 19 above the same compute spent on search alone.
14. **Study 14: quantum-inspired sequence models over programs.** The models of two proposed
   quantum-inspired language models, trained on solved programs: the Kneser-Ney 4-gram predicts
   them best, complex numbers help only at the smallest state size, and the DMRG-trained MPS
   overfits. In the loop, none of them beats the existing practice-task sampler or guide.
15. **Study 15: hybrids of the tested solutions.** Ensemble guides inside the loop add a few tasks
   but not in every pool (inconclusive). A quantum-inspired sequence model adds information to the
   4-gram (passed offline) but not to the loop. The components are now sorted into what goes into the
   final system (docs/final_system.md).
16. **Study 16: depth-specific guides.** An idea from a Microsoft patent: a guide per program line on
   the DeepCoder-style language beats the guide for the whole program (73.0% against 70.8%), and with
   the network reaches 75.4%, the best result so far. In the self-improvement loop, guides per depth
   band change nothing.
17. **Study 17: one real dataset (BankSim card payments).** The system's rule search finds readable
   fraud rules quickly, but three rules reach F1 0.725 against 0.891 for boosted trees. Scoring
   payments by surprise in the customer's history, the purified-state model beats the 4-gram and
   the HMM; as an extra feature for boosted trees it looks useful (exploratory, 0.907), not yet
   confirmed.
18. **Study 18: why the system falls behind, and long-context prediction.** Asked to look critically
   at why the system lags, the first step was to measure it: the sequence models use almost no
   context, accuracy falls from 86% at three program lines to 41% at five, the readable rules are a
   smaller model than a 13-leaf tree, and everything is small. One fix was built and tested, a
   context-mixing predictor with no hidden layer. On unseen program text it needs a third fewer bits
   than both the best n-gram and a small recurrent net (80% of next characters right against 69%),
   mostly by reading its own document. On payment tokens it gains almost nothing and a small
   recurrent net wins; analysing where the net wins showed that two thirds of that stream is
   unpredictable amounts, and that the rest needs views of the past (which categories recently, a
   drift with position) that whole-token contexts do not have. Hand-made side contexts close half of
   the gap.
19. **Study 19: the predictor on a public benchmark.** To compare with numbers other people
   published, the mixer was turned into a real compressor and run on enwik8, 100 MB of Wikipedia
   text, with the protocol and pass marks committed before the file was read. It writes 18.71 MB:
   smaller than PPM, 4% larger than the light context-mixing program it resembles, and far behind
   the heavy context mixers and neural compressors. On the neural papers' split it needs
   1.444 bits per character where a recurrent net with 46 million weights needs 1.24. The large
   margin of study 18 was specific to program text, which repeats itself inside a file.
20. **Study 20: the search looks at what a line produced.** The user objected that every proposal for
   the search engine so far had been a known method, and asked for ideas from the engine's own
   failures. The measured failure: the guides say which function is likely at which line and never
   see the result of a line, and even a perfect guide of that kind fails a third of the 5-line tasks.
   The fix tested: a second model that reads the state after each executed line next to the target,
   trained on the search's own traces, its cost added to the state's children. On 900 fresh tasks of
   4 and 5 lines the best guide solved 37.6% and 69.1% with the state model; all five registered
   tests passed, including equal CPU time, a model trained on short programs only, and solutions
   checked on fresh inputs. The idea is the non-neural form of a known one, and its relations are
   hand-written for this language, so the open question moved: can the system build them itself?
   An outside code review arrived during development. Its claims were checked one by one
   ([review check](review_check.md)); the valid ones changed the test design (two engine faults fixed,
   balanced program lengths, a fresh-input check) and corrected the record of studies 2, 3, 15, 16
   and 17.
21. **Study 21: the system builds those relations itself.** The feature generator of study 4, unchanged,
   was pointed at (variable, target) pairs, with the language's own functions as transforms and a
   selection on the search's traces. On 900 fresh tasks of 4 and 5 lines it solved 61.6% against
   34.3% with no state model and 64.8% with the hand-written relations: most of the gain, not all of
   it, and the registered comparison with the hand-written set stayed inconclusive (-3.2 points
   against a margin of 3). A graded variant added during development was level with the hand-written
   set. Two things were learned on the way: running the language's functions on a state's variables
   for the relations is a hidden look-ahead and adds nothing over transforming the target alone; and
   the generated relations cost two to three and a half times the hand-written ones in time, which at
   equal CPU time leaves them far behind. A second review of study 20 arrived meanwhile; its four
   findings held on the stored results, and its cheap fixes gave 1.7 points on the development seed.
22. **Study 22: the generated relations made fast.** The reviewer's advice, and study 21's two side
   results, pointed at one combination: graded pooling, transforms on the target only, compiled code.
   It costs exactly what the hand-written relations cost per candidate. At equal CPU time it beats no
   state model by 22 points and study 21's version by 11, and it is still 4.4 points behind the
   hand-written relations, with the whole gap on 5-line tasks. So speed was half of the problem. A
   further audit, received while the test ran, named a likely cause of the other half (numbers and
   lists share the same slots) and something larger: the guides of studies 11 to 22 were trained on
   sets in which one program in 200 has five lines.
23. **Study 23: two results at once.** The state model looked at one variable at a time, and the stored
   results showed where that hurts: programs whose last line adds, subtracts or multiplies two computed
   lists. The reviewer advised taking this first, with every hidden cost counted, and a public
   benchmark after it. Three things were built on top of a bundle of the audit's small fixes:
   relations between two variables and the target that need no function run, an explicit look-up of
   the missing partner with inverse rules the program finds by trying, and a version in which the
   system picks its pair relations itself. On 900 fresh tasks of 4 and 5 lines the pair relations
   lifted the solved share from 68.1% to 75.3%, and from 41.3% to 66.3% on the tasks they were aimed
   at; they hold at equal CPU time and on fresh inputs. Seven of the ten registered tests passed and
   three were inconclusive. The look-up found programs and cost more than it found. The system's own choice of pair relations came within 1.7 points of the hand-chosen
   one, and for the first time an arm with no hand-written relation beat study 20's hand-written
   system at equal CPU time (+3.9). Every result is still on one generator and one vocabulary.
24. **Study 24: another group's tasks.** The audit of study 23 asked for a public benchmark and for five
   checks before it. The benchmark chosen has this language's 38 functions and was written by
   another group's generator: 6,000 tasks with 3 examples, short lists and a value bound of 50. Its
   reference programs were re-executed first (all agree once Take and Drop accept negative numbers
   and values are held within 50), and the study was registered before any search ran on its tasks.
   The system of study 23 was not changed. Two things came out. The state model carries over: on
   the 2,000 registered tasks it adds 12 points right on fresh inputs with study 23's models
   untouched and 14 after retraining on the format, and it takes the benchmark's 4-line tasks from
   1% to 45%. And the project's own tasks had been easier than their name: the benchmark's programs
   are shortest programs, the project's are not, and three quarters of the "5-line tasks" solved in
   study 23 were solved by shorter programs. On tasks that need five lines the system gets 10%.

   *After study 24 (30 November, exploratory, no study registered).* Three outside reviews asked
   for checks before study 25. The stored results show that a rule for shorter programs cannot help
   on 5-line tasks and that unread inputs cost only about 2 points. On development tasks that need five lines, a
   second round of traces with the state model on adds 4.3 points (11.3 → 15.7%), about half of
   which more traces of the old kind also give; choosing among several fits by their agreement on
   made-up inputs adds nothing. The comparison still missing is a plain bottom-up enumerator at equal
   CPU time.
25. **Study 25: a plain enumerator.** Every learned search so far had been compared with other learned
   searches. Three outside reviews asked for the standard search that learns nothing: a bottom-up
   enumerator that keeps each distinct value once. Written in C, with an exhaustive variant that also
   certifies that a task needs its length, it was set against study 24's system on 800 new tasks.
   Both sides of the comparison came out clearly. Per executed line the learned search is far ahead:
   within 100,000 lines it gets 30% of the 5-line tasks right, the enumerator none. Per CPU second,
   as built, the enumerator is far ahead (44% against 10% within 0.31 s), because it is 700 times
   faster per line, and a learned search 10 times faster than this one would still be 14 points
   behind. So the 5-line wall of study 24 was mostly a wall of speed: in one second the enumerator
   gets 46% of fresh 5-line tasks and 45% of the benchmark's 5-line file right. What it cannot do
   either is choose among the programs that fit three examples: about half of them are wrong, about
   as many as a uniform pick would give.
26. **Study 26: learning inside the fast search.** Study 25 had compared a learned search in Python
   with a plain one in C. An outside review asked for the comparison with everything else held fixed.
   The bottom-up search was rebuilt to work through cost buckets, so a guide could set function
   costs and a value scorer could delay values, all in the same C binary. The scorer had 64 small
   trees on 50 relations to the target. The tasks had five examples and needed six lines, where the
   plain search had not finished within a second. There the value scorer got 14.0% right within one
   CPU second against 0.2%, and 25.3% against 11.6% within three. It cost 12% of the speed and had
   never seen a 6-line program. On 5-line tasks, which the plain search finishes, it only bought
   speed. The guide's function costs helped alone but hurt on top of the scorer. A bug surfaced in
   the test (a number and a one-element list looked alike on the last line); it was fixed and the test
   rerun from the start.
27. **Study 27: relations made from the language.** Study 26's scorer read relations written for this
   language. An outside review asked whether relations the system makes itself would do, before
   trying a second vocabulary. The system passed the target through each of the language's 30
   one-argument functions, compared a new value with each result by 16 generic comparisons, and kept
   the 50 of these 292 relations that boosted trees used most. On 450 new tasks this scorer beat the
   plain search per CPU second on 6-line tasks (10.7 points at 1 s, 14.4 with the benchmark's
   habits, in every run) but stayed 5 points behind the hand-written relations, about half of that
   because it is slower. Knowing which function made the value was worth 5.6 points. The same study
   settled study 26's puzzle in development: of four proposed causes only the guide's cost scale
   mattered, and scaled by 0.25 the guide added 4.0 points on top of the scorer instead of costing
   6.7.
28. **Study 28: three new vocabularies.** Everything so far was one vocabulary, so a skeptic could call it
   tuning to DeepCoder. The search was rebuilt as one engine into which a vocabulary is plugged. It
   reproduces the old engine exactly on DeepCoder. Three new vocabularies were written for it: integer
   lists with values up to ±10,000, strings, and 32-bit bit-vectors. The method was redone on each
   vocabulary's own development seed, with nothing carried over but the procedure and one generic set of
   comparisons. On 600 new tasks it paid most on strings: 31.7% of 6-line tasks right within a second
   against none for the plain search. It paid on integer lists (+20.0 at 3 s) and not on bit-vectors, where a
   line is so cheap that the plain search out-runs any scorer, although the scorer is ahead per line there
   too. The question of a hybrid had a clear answer. One scorer on vocabulary-free features, trained on all
   three vocabularies, was worse than each vocabulary's own. Trained without a vocabulary at all, it still
   beat the plain search on two of the three. The test also found a flaw: the search did not read the clock
   while rejecting candidates, and two bit-vector runs hung. It was fixed without changing any finished run.
29. **Study 29: the scorer against simple learned priors.** Outside reviews asked whether the scorer only
   learned which functions are common, or which ones a task's examples point to. Both priors were built and
   given the scorer's training data: costs from function frequencies, and per-task costs predicted from the
   examples before the search (the DeepCoder idea). On 600 new tasks the scorer beat the frequency prior by
   15.3 and 27.3 points on 6-line integer lists and strings, and the per-task prior by 26.0 on strings; on
   integer lists (+7.7) and bit-vectors the tests were inconclusive after correction. The priors alone barely
   beat the plain search. Two ways of combining the plain and scored orders lost to the scorer. Pooling
   vocabularies still cost with equal own data. Development found that the search, by keeping only the first
   derivation of each value, missed some programs it should find; a restart with copies recovers 2-4 points
   where searches finish. A review also caught that the first alternation could not work; it was rewritten
   before registering.
30. **Study 30: tasks people wrote.** The search was rebuilt for BUSTLE's string language (22 operations, If,
   three types, BUSTLE's constants) in CrossBeam's baseline order, and the scorer was trained only on synthetic
   tasks made as BUSTLE makes its training data. Registered before the task files were opened. On BUSTLE's 38 and
   SyGuS's 89 tasks the scorer was ahead at 1 s (+14.9 and +7.9 points solved); at 30 s none of the four primary
   tests passed after correction, P1 missing by a hair. On BUSTLE's held-out examples the scorer's extra fits were
   mostly wrong: reordering by score gives up lightest-first, which acts as an Occam prior. The first test run was
   killed by the memory limit; a memory cap was added and all runs restarted (amendment 1). SyGuS's packaged test
   examples turned out to be its training examples.
31. **Study 31: text transformations from PROSE.** Two additions to the string search, splitting the output into
   pieces made by stored values and date/time/number views of the inputs, raised the share of 327 held-out PROSE
   tasks right from 25.1% to 43.7% at 10 s. The engine fits the training examples on 81% of tasks: choosing among
   fits is the bottleneck. A 550-billion-parameter language model, run through the owner's NVIDIA key from the
   science repository's CI, got 76.1%: on correctness the search is far behind; it is ahead on cost, speed and in
   giving a program instead of answers.

**After study 31 (5 December, unregistered).** One commit by the owner (`28761d7`, about 10,000 lines) added a
pipeline over the 8 lightest fits of the string engine (a hand-set ranker, "clicks", a small language model),
two superoptimizer modules, context-mixer extensions, a tabular demo and rules with exceptions, without a
registration or a write-up. It was checked as found ([check_28761d7.md](check_28761d7.md)) and repaired. The
check corrected study 31's reading: a perfect choice among the 8 lightest fits is right on 51.7% of PROSE tasks,
so the engine's limit is which programs it reaches, not how it chooses. The ranker lowered PROSE from 44.6% (the
lightest fit of the same pool) to 32.4%; a click turned out to be worth about one extra example; the anomaly,
tabular and base-mixing demos lost their gains against a fair baseline or on BankSim. Two things held: rules with
exceptions (BankSim F1 0.816 against 0.725 for study 17's rules; a tree of the same size 0.832), and the
superoptimizer, which after a repair proves all eight of its results and on five of them goes further than
clang -O2 does on the same programs.

**After the cross-science and QEC-X commits (7 December, unregistered).** In a day, 169 commits added a
quantum-circuit search (QPhase), a "scientific search" runner with nine adapters and a quantum error-correction
module (QEC-X), 15,571 lines in all, without a registration. They were checked as found
([check_6bbdc0d.md](check_6bbdc0d.md)) and repaired. The algebra held: every proposed code's parameters match a
brute-force count and the circuit referee agrees with exact matrices. Three things did not. The repeated-round
error-correction circuit did not measure its checks, which its own simulator cannot see, and it reported 11.7%
failures at a 0.1% fault rate where a bare qubit has 2.0%; rebuilt, it tolerates every single fault and fails
1.25% of the time against 3.34% for a bare qubit. A decoder ranked candidates by its own beliefs and turned a
single error on the Steane code into a logical error. The equation adapter divided its error by the mean of the
data and validated every candidate on pure noise. All 96 adapter tests used exact planted answers, and CI ran
none of the 108 older tests; it now does, and its first run found two C files that newer compilers refuse.
A second round the same day gave the four other fitting adapters their first noisy data. None validated
anything on a target that depends on nothing or on data from outside its family, in 1,370 runs over three
states of the code. But a planted model never came alone: every
candidate that adds a term to it was validated too, and the reaction-network adapter validated nothing once
its data had any noise, because it asked measured derivatives to conserve the elements to 1e-9. Now every term
must help on the adjudication split and on every stability split, and that data check has its own limit; at
1% noise the planted vector field, reaction network and interaction graph are each the only candidate
validated in 100 of 100 runs. One split would not have been enough: with 30 held-out samples a term that does
nothing passes it about once in a hundred times. The same round closed the runner's NaN cases, one of which
the first round's own rewrite had added.
No adapter has seen real data, and none of the three areas has been compared with an existing tool.

**Phase 0 of the implementation specification (9 December).** The continuous-inference replay that failed in CI
was repaired ([check_242bc30.md](check_242bc30.md)): events record the numbers they compute, replay recomputes
them, compares within a stated tolerance and continues from the record, and a ledger written on one machine now
reopens on another. Both CI workflows were green before the work went into `stage`.

32. **Study 32: the state-aware search through the package.** Phase 1 asked for the state model of studies 20 to
   22 as a normal package setting, behind one search contract with exact budgets, and for a registered test on
   fresh tasks at equal CPU time. On 1,350 fresh tasks at 1 s per task, the model's scoring included, it was right
   on 77.0% against 57.2% for the package's earlier search, with the gain on 4- and 5-line tasks (+32.2 and +25.1
   points) and none lost on 3-line tasks (+2.2). All four registered tests passed. It is a replication through
   the package rather than a new method, and it says nothing about C engines, which study 25 found far faster
   per CPU second ([results_study32.md](results_study32.md)).
33. **Study 33: the state model on another group's tasks, before it could become the default.** The same
   comparison on the ExeDec benchmark's 6,000 DeepCoder tasks (another generator; 3 examples per task), with the
   package trained as it ships. The state model was right on 51.9% against 43.4% (+8.6 points), ahead on 3- to
   5-line tasks and in all six files, but 5.1 points behind on 2-line tasks (-6.5 to -3.7). There it found a
   program that fits the 3 examples as often as the default search and picked a wrong one more often. The
   registered rule counts a loss that clear as a failure, so the default stays off
   ([results_study33.md](results_study33.md)).

## After Phase 1: work beside the specification (10 to 13 December 2026)

Most of the work in these days was not a numbered study. It added, with tests and CI, exact structure-checking
gates and synthetic controls for cross-domain mathematical structure (UMSD), a definition-first track with Lean
verification and bounded axiom proposers (UMSD-GEN-001), a native Rust runtime with a series of exploratory
experiments (AXIOM-X, ODE-X 002 to 014), discovery and transfer extensions to SCIENTIA-X (sparse discovery,
representation discovery RDTE I to IV, VTX pilots), and geometric and residual reasoning for the program search.
One preregistered control passed (UMSD-GEN-AXIOM-PROP-002); the rest is exploratory or software. RDTE IV works on
published physical measurements, retrospectively. The [status register](implementation_status.md) has a row for each
part, with its limits.

## Order-independent tests (18 December 2026)

A review of stage on 18 December found 20 tests that passed alone but failed when the whole suite ran in one
process, which no CI job did. Nineteen came from the GOV-09 rule that the fork-based worker refuses a process with
more than one native thread: earlier tests left threads running (OpenMP pools from LightGBM, Z3's timer threads), and
every later worker test was refused. The twentieth assumed that a 64 MiB allocation in the forked child needs new
address space, which is false once the parent has free heap. The rule stays. A refusal now says why and what to
change (an `IsolationWarning` where it becomes a report status). `conftest.py` pins BLAS pools before collection,
because numpy's OpenBLAS starts its pool on import, and runs the modules marked `fork_worker` first. The memory test
requests more than the whole inherited address space. Tests that need the optional `cryptography`, `setuptools` or
`wheel` packages skip with a reason locally and fail in CI. A new CI job runs the whole suite in one process. Outside
the tests the rule has a real cost: on a multi-core machine, importing numpy without `OPENBLAS_NUM_THREADS=1` is
enough for the fork-based worker to refuse.

## What the project supports, and what it does not

- **Supported at toy scale:** a search-based learner with no neural network can match a neural one
  on these tasks, can build its own features, can improve itself in a loop from its own
  solutions, can grow its action space with a learned library, and can search usefully before it
  has learned anything by matching what is needed against what each operation does.
- **Supported on one standard benchmark language (study 11):** the non-neural guide stays level with
  a neural guide of the published architecture trained on the same data, at about twice the
  training time on a CPU.
- **Supported on one code base (study 18):** without hidden layers, a predictor that looks the past up
  (count tables, the current document, match models) predicts program text better than a strong
  n-gram and a small recurrent net trained on the same CPU.
- **Not supported by study 18:** that counting replaces learned features. On payment tokens a
  20,000-weight recurrent net beats the same predictor.
- **Supported on another group's tasks with the same vocabulary (study 24):** the state model adds 12
  to 14 points right on fresh inputs on a public benchmark, with or without retraining. Tasks that
  need five lines are at 10%, and nothing chooses among programs that fit.
- **Supported on one language (studies 20 to 23, twelve test seeds):** a model of the state a line
  produced, built from trees on relations to the target, lifts the solved share of 4- and 5-line tasks
  from 34-38% to 65-69% and pays for its time. With relations between two variables as well, and a
  bundle of small fixes, it reaches 75% (study 23). With relations the system generates and selects
  itself it reaches 61-65% (studies 21 and 22) and 70% with pair relations (study 23); since study 22
  they cost no more time than the hand-written ones, which run in Python (study 22 also reports the comparison without their time).
- **Supported in one language (study 26):** inside the same fast bottom-up search, a small learned
  value scorer makes it better per CPU second on tasks it has not finished: +13.8 points on 6-line
  tasks within one second, trained only on programs of at most five lines. With relations the
  system makes from the language instead of hand-written ones it still does (+10.7, study 27), 5
  points less well.
- **Supported in three more vocabularies, two of three (study 28):** the same method, redone per
  vocabulary, beats the plain search per CPU second on strings (+31.7 points at 1 s on 6-line tasks) and
  integer lists with large values (+20.0 at 3 s), and not on bit-vectors (a draw). A vocabulary-free scorer
  trained on other vocabularies helps on a new one (+7.7 and +6.7), less than one trained on it.
- **Supported against simple learned priors (study 29):** the scorer beats a frequency prior on 6-line
  integer lists and strings and a per-task prior predicted from the examples on strings; on bit-vectors
  nothing is clearly ahead of anything.
- **Supported at small budgets on tasks people wrote (study 30):** trained only on synthetic tasks, the scorer
  is ahead of the plain search at 1 s on BUSTLE's and SyGuS's string tasks. **Not supported:** that it is ahead at
  30 s after correction, or that its extra fits are right on held-out examples (on BUSTLE most are not).
- **Not supported (check after study 31, exploratory):** that choosing among fits is what holds the string engine
  back on PROSE (a perfect choice among 8 fits reaches 51.7%, the language model 76.1%), or that a hand-set ranker
  or one or two "clicks" beat study 31's engine once it is given the same information. **Supported, on used data:**
  rules with exceptions over study 17's rules on BankSim (+0.091 F1), though not over a tree of the same size.
- **Not supported by study 25:** that the learned search of studies 20 to 24 is the better search
  per CPU second. Per
  executed line it is far better than a plain enumerator; written in Python with C kernels, it is far
  slower than the same enumerator written in C, and on tasks that need five lines it would stay behind
  even 10 times faster.
- **Not supported:** anything about superintelligence, about quantum-like speed, or about large scale.
  Programs are at most seven steps (five in study 11), training sets are 30,000 programs, and the
  neural baselines were trained on a CPU, not at published scale.
- **Not new:** each component that worked was published before. See [prior work](prior_work.md).

## Where to go next

See [open questions](open_questions.md).
