# Non-neural proposers for program search: twenty pre-registered studies

Question: can a non-neural "intuition" guide program search as well as a neural network, and does a
self-improvement loop built on it compound?

Status: a research record at toy scale. Every study fixed its pass/fail criteria before running on
fresh seeds, and every reported solution was re-executed. Last run 28 November 2026.

**Start here**

- [What goes into the final system](docs/final_system.md): every tested component in one of five categories.
- [Project log](docs/project_log.md): the path from the opening question to twenty studies.
- [Architecture](docs/architecture.md): the system drawn as a layered network, and where each part
  lives in the code.
- [Prior work](docs/prior_work.md): what was published before, with links.
- [Open questions](docs/open_questions.md): what has not been tested.
- [Study 19 as registered before the data](docs/prereg_study19.md): the context mixer on a public
  benchmark (enwik8); the results are in the write-up below.
- [Study 20 as registered before the data](docs/prereg_study20.md): a state model inside the search.
- [An outside code review, checked claim by claim](docs/review_check.md): what held, what did not,
  and the corrections it led to in studies 2, 3, 15, 16 and 17.

![The system drawn as a layered network](docs/architecture.svg)

## Using the integrated system (`src/nnps/`)

Every component that passed its tests is in one package, with one configuration and automatic
switching for the situational parts (docs/final_system.md says why each part is there).

```
cd src
python3 -m nnps plan chain                 # what the system would use here, and why
python3 -m nnps chain --pool 10            # self-improvement loop on pool 10 of the chain language
python3 -m nnps chain --pool 10 --neural   # with the small neural net allowed (trees & neural net)
python3 -m nnps deepcoder --seed 3         # DeepCoder-style language
python3 -m nnps manyops --seed 3 --K 200   # 200 operations, a fifth without training data
python3 -m nnps seq --train DIR --test DIR # learn the text files of one folder, predict those of another (study 18)
python3 test_codec.py                      # the predictor as a compressor: decoded text identical (study 19)
python3 test_nnps.py                       # fast tests
python3 -m nnps.regress chain-trees chain-nn deepcoder manyops seq   # must reproduce the studies exactly
```

```python
from nnps import System, Config, Situation
s = System(Config(neural_allowed=False))   # defaults = the core of docs/final_system.md
print(s.plan(Situation("manyops", unseen_ops=40, n_ops=200)).explain())
result = s.self_improve(pool_seed=10)      # {"curve": [...], "progs": [...], ...}
model = s.sequence_model("text").fit(list_of_files)   # long-context predictor (study 18)
bits = model.bits(new_file)                # bits per character, everything learned frozen
```

| situation | what the plan picks |
|---|---|
| no neural part allowed (default) | boosted trees on generated features |
| neural part allowed | trees & small neural net, geometric mean |
| `non_neural_ensemble=True` | trees & tensor train |
| DeepCoder-style language | per-line trees (study 16), with the network if allowed. Study 20's state model is in `distsearch.py` and not yet part of the package |
| operations without training data | description-based guide x matching (tensor train, or neural net if allowed) |
| no training data | matching only; the chain loop always starts this way |
| a stream of text that repeats itself inside documents (code, logs) | context mixer (study 18) |
| a stream of composite tokens (e.g. payments) | context mixer with side contexts; a small recurrent net if a neural part is allowed (it won there) |

The regression run reproduced, task by task, study 13's loop and study 15's trees & neural net loop
on pool 10, the trees and trees & neural net scale-test runs for seed 3, and study 9's two
200-operation hybrids for seed 3 (see
`logs/regress_*.log`), and after study 16 the default per-line guides on the DeepCoder-style language as
well (`logs/regress16_*.log`). The study scripts (`run*.py`) stay unchanged as the record of each study.

## The nineteen studies in brief

- **Study 1 (failed).** A Born-machine tensor network in chain form captured 86% / 45% of the neural
  proposer's gain over blind search (pass mark 90%).
- **Study 2 (all hypotheses passed).** The failure was specific to that design. A tensor train that
  reads all the evidence at every step ties the neural net; so do boosted trees and a log-linear
  model. Letting the interpreter carry the program state, and generating features from a small
  grammar, lifts every learner. A non-neural self-improvement loop matches the neural loop.
- **Study 3 (five further directions, fresh seeds).** A language with a loop, variables and
  conditionals does not change the picture. Look-ahead through the interpreter is the largest single
  gain per candidate checked. A neural architecture designed for raw examples learns from raw numbers
  what the hand-made and grammar features provide, which boosted trees cannot do from raw numbers.
  Backward search (in the one design tried) and an SMT solver do not help.
- **Study 4 (the system writes its own features, fresh seeds).** Features generated as tiny programs
  in the system's own language and selected from training data replace the hand-written feature set:
  +0.6, +1.9 and -0.6 points against it in three settings. The formal test came out inconclusive,
  because the third interval (-2.0 to +0.8) touches the -2 margin; nothing failed. Boosted trees on
  these features are level with the raw-number network (+1.0, +1.1, +0.8 points).
- **Study 5 (the loop on features it builds itself; its library as feature programs; fresh pools).**
  The self-improvement loop ends with more tasks solved on features the system builds from its own
  solutions than on my hand-written ones: +38, +18 and +36 of 1,000, in all 15 pools (passed).
  Adding the system's own mined library as feature programs makes the loop compound faster in the
  early rounds (passed), but random 2-3 step compositions give most of that and end level with it.
- **Study 6 (hundreds of operations).** A language of 24, 100 and 200 operations. With training data
  for every operation, all guides stay within about 2 points of each other at 200 operations
  (80-82%), so per-operation trees do not collapse as feared. For operations held out of training,
  scoring operations by a description of their behaviour is what matters: tensor train 75.4%
  against 52.9% for per-operation trees (passed); the neural net with descriptions is 2.9 points
  ahead of the tensor train (failed the like-for-like test).
- **Study 7 (the learned library as actions).** With a learned guide, the library flips from harmful
  (blind search: -77 tasks of 1,000) to helpful on tasks with recurring structure: +32 with the
  tensor train and +23 with trees at the end of the loop, in all five pools (passed). On tasks
  without recurring structure it hurts slightly. Trees beat the tensor train inside the loop (failed).
- **Study 8 (a guide with no training).** Describe the transformation still needed and what each
  operation does in the same features, and rank operations by agreement. With no training at all
  it solves 70% at 200 operations (blind 21%, trained guides 80-82%) and beats trained
  per-operation trees on new operations (+16.6, passed). Started from it, the loop solves 2.7 times
  as many tasks in round 0; the head start is +32 tasks averaged over rounds and fades to +4 by
  round 5 (inconclusive: four of five pools).
- **Study 9 (hybrid guides).** A tensor train trained with id dropout, multiplied by the
  training-free matching guide, is level with the neural net with descriptions at 200 operations:
  +0.7 points with all operations trained and +1.0 on unseen operations (T1 passed). Given the same
  hybrid treatment, the neural net is level again (-0.1, -1.0; intervals include zero). Matching on
  generated features instead of hand-written ones falls 2.8 points short (T2 failed), though it
  still needs neither training nor hand-written features (66.7% against 23.2% blind).
- **Study 10 (everything in one loop).** Built features, the library as actions and as feature
  programs, and matching in round 0. It gets there faster (+24.4 tasks averaged over rounds, all
  five pools) but ends level with the best earlier loop (-1.4 at round 5; T3 failed).
- **Study 11 (scale test: a standard benchmark language).** A DeepCoder-style language with 38
  functions and programs of 3-5 lines. Boosted trees on features the system generates from the
  language itself solve 70.8% of 900 test tasks within 10,000 candidates, against 68.6% for
  DeepCoder's neural architecture trained on the same 30,000 programs (+2.2, -0.2 to +4.7; S11
  passed), and are ahead at 1,000 candidates (+4.3, +1.6 to +7.0). A Tsetlin machine (rules in
  propositional logic, written for this project) solves 55.7%: it learns, but is 15 points behind
  the trees.
- **Study 12 (practice tasks in the loop).** Adding random practice programs sampled from the
  system's own action distribution (DreamCoder-style dreams) to the combined loop lifts its end from
  about 907 to 942 of 1,000, ahead of the best earlier loop in all five pools (+33.8; T3b passed).
  Most of that is compute: the same loop without practice tasks given 600 candidates per task, so
  at least the same executions, ends at 936 (+5.8 for practice tasks, ahead in 3 of 5 pools; T3d
  inconclusive). The ceiling of about 910 in studies 5 and 10 was the search budget, not the method.
- **Study 13 (hybrids of the best parts).** An ensemble of boosted trees and the neural net
  (geometric mean of their predictions) solves 74.4% of the scale test, +3.7 over trees alone
  (+2.0 to +5.3; H1a passed). The all-non-neural ensemble of trees and Tsetlin machine is level with
  the neural net (+1.1; H1b passed) but no better than trees alone. Every winning loop part together
  (library as actions, matching round 0, practice tasks, 600 candidates) ends at 961.8 of 1,000,
  ahead of every other loop in all five pools (H2 passed), including the loop without practice
  tasks given the same executions (942.8, +19.0; H2c passed).
- **Study 14 (quantum-inspired sequence models over programs).** The models of a proposed
  quantum-inspired language model (Kraus/HQMM models with real or complex operators, a mixed-state
  version, a DMRG-trained matrix product state) against Kneser-Ney n-grams, an HMM, a spectral
  automaton and a small recurrent net, scored on held-out solved programs. The 4-gram predicts best
  (3.16 bits per token); the best Kraus model is 0.13-0.19 bits behind; complex beats real only at
  the smallest size; the DMRG-trained MPS is worse than the Kraus model at ten times the
  parameters. Used in the loop, neither as practice-task sampler nor as prior does any model beat
  study 13's loop (mean -3.4 to +1.0).
- **Study 15 (hybrids of the tested solutions).** The trees & neural net ensemble inside the loop
  ends at 965.4 against 961.8 (+3.6, ahead in 2 of 5 pools; inconclusive), trees & tensor train at
  963.4 (+1.6; inconclusive). Combining the 4-gram with a quantum-inspired model (four operators per
  symbol, D=12) predicts programs better than the 4-gram alone (+0.054 bits per token; passed),
  though that model alone loses to the 4-gram (failed), and practice tasks drawn from the
  combination do not help the loop (-2.0; failed). The categorised result is in
  [docs/final_system.md](docs/final_system.md).
- **Study 16 (depth-specific guides, from a Microsoft patent).** On the DeepCoder-style language a
  guide per program line (which function fills line k) solves 73.0% against 70.8% for the guide
  that predicts functions anywhere in the program (+2.2, +0.9 to +3.7; D2 passed), and with the
  network 75.4%, the best result so far; it is now the default there. In the loop, separate guides
  per depth band change nothing (961.8 against 961.8; D1 inconclusive).
- **Study 17 (one real dataset: BankSim card payments).** Rules found by the system's search are
  readable (three rules, e.g. "amount >= 244.54") but reach F1 0.725 against 0.891 for boosted
  trees (R1 failed) and 0.736 for a depth-3 tree (R1b failed). Scoring each payment by how
  surprising it is in the customer's history, the purified-state model beats the 4-gram and the
  HMM (S1, S2 passed), though not by much over plain category rarity. Exploratory: that surprise
  score as an extra feature lifts boosted trees from F1 0.891 to 0.907 (AP 0.956 to 0.966); the
  pre-registered choice picked the rarity score instead, which did not help.
- **Study 18 (why the system falls behind; long-context prediction).** Measured causes: the sequence
  models use almost no context, accuracy falls from 86% at three program lines to 41% at five, the
  readable rules are a smaller model than a 13-leaf tree, and everything runs at small scale. One fix
  built and tested: a context-mixing predictor with no hidden layer (count tables, counts inside the
  current document, match models, one logistic regression). On unseen program text it needs 1.08
  bits per character against 1.62 for the best n-gram and 1.61 for a small recurrent net, and gets
  80% of next characters right against 69% (L1-L3 passed). On payment tokens it gains only 0.02 bits
  on the n-gram and loses to a small recurrent net by 0.08 (L2 failed); hand-made side contexts
  close half of that gap. As a fraud feature it helps boosted trees a little (0.895-0.904 against
  0.891).
- **Study 19 (the context mixer on a public benchmark).** enwik8, 100 MB of Wikipedia text,
  registered before the file was read. As a real compressor, checked by decompression, the mixer
  writes 18,707,732 bytes: 12.5% smaller than ppmd (C1 passed), 4.1% larger than lpaq9m, the
  published design closest to it (C2 failed), and 18-28% behind the heavy context mixers and the
  Transformer-based compressor. On the split of the neural language-modelling papers it needs
  1.444 bits per character frozen and 1.406 while it keeps learning, against 1.24 and 1.08 for a
  recurrent net with 46 million weights (L1 and L2 failed, as expected).
- **Study 20 (a state model inside the search).** The guides never look at what a line of a program
  produced. A second model does: boosted trees on relations between the state after a line and the
  target, trained on the search's own traces. On 900 fresh tasks of 4 and 5 lines the best guide
  solves 37.6% within 10,000 candidates and 69.1% with the state model (D1 passed, +31.6 points); at
  equal CPU time 37.9% against 63.2% (D2 passed). A model trained only on programs of at most 3 lines
  keeps most of the gain (D3 passed), the network adds nothing once the state model is there (D4
  passed), and the gain holds when a solution must also be right on 20 fresh inputs (D5 passed). 41%
  of the 5-line tasks stay unsolved. The relations are hand-written for this language, which is the
  main limit. An outside code review arrived during development; its valid points went into the
  test design and into corrections of earlier studies.
- Nothing here is a new principle (see [prior work](docs/prior_work.md)), and nothing here says
  anything about superintelligence. It is a controlled toy-scale measurement; at this scale blind
  search run to completion is itself only about 10-20x slower in total time than the learned forward
  search.

## Repository layout

| Folder | Contents |
|---|---|
| `src/` | All code. Run every command from this folder. Scripts read and write their result files in `results/` (see `src/paths.py`). |
| `results/` | Raw per-task results (`results*.json`, including every program found), `summary*.json`, the analysis outputs `analysis*_output.txt`, and the development records `lab_dev*.jsonl`. |
| `logs/` | Console logs of every run, development runs included. |
| `scripts/` | The run queues of the studies. |
| `docs/` | Project log, architecture, prior work, open questions. |

The full write-up of each study follows, newest first.

# Study 20: a state model inside the search (`distsearch.py`, `treeval.c`, `run20.py`, `analyze_study20.py`)

Registered before the test data: [docs/prereg_study20.md](docs/prereg_study20.md) (commit `db7736f`).
Raw results: `results/results20_test_{6,7,8}_0of1.json`, `results/summary_study20.json`.

**Why.** Study 18 measured where the search of the DeepCoder-style language stops: the guides say which
function is likely at which line, and the search never looks at what a line produced. Solved tasks
fall from 86% at 3 lines to 41% at 5, and a perfect guide of that kind still leaves a third of the
5-line tasks unsolved.

**What was built.** A second model reads the state a line produced next to the target.

- 42 relations between one variable and the target, averaged over the five examples: same multiset,
  prefix, suffix, constant difference, how many target elements one arithmetic step reaches, and so
  on. A state has 89 features: the best value of each relation over its variables, the relations of
  its newest variable, five facts about the target. No depth, no program text.
- Boosted trees, on-path against off-path, trained on the search's own traces: 3,000 fresh tasks per
  seed, searched with the non-neural guide. About 196,000 states per seed, 9,500 of them on-path.
  321 to 435 trees; on held-out trace tasks the model ranks an on-path state above an off-path one
  88% to 90% of the time.
- In the search a state with score z adds `4 x (8 - z)` to the cost of its children. One candidate is
  still one executed line.

**An outside review during development.** The user forwarded a code review while the settings were
being chosen. Its valid points went into the registration: two faults of the search engine are fixed
for every arm, the test set has 150 tasks of each length, and every solution is also run on 20 fresh
inputs. [docs/review_check.md](docs/review_check.md) lists every claim with its verdict.

## Result (seeds 6, 7, 8; 1,350 tasks, 450 of each length)

Solved within 10,000 candidates, in percent.

| arm | guide | state model | 3 lines | 4 lines | 5 lines | 4-5 lines | all |
|---|---|---|---|---|---|---|---|
| A0 | per-line trees & network, engine of studies 11-16 | no | 87.8 | 42.4 | 29.3 | 35.9 | 53.2 |
| A | per-line trees & network (best guide of study 16) | no | 90.0 | 44.4 | 30.7 | 37.6 | 55.0 |
| **B** | per-line trees & network | **yes** | **95.3** | **79.3** | **58.9** | **69.1** | **77.9** |
| C | per-line trees & network | trained on short programs only | 94.7 | 75.1 | 55.3 | 65.2 | 75.0 |
| D | per-line trees (no network) | no | 87.6 | 44.7 | 30.0 | 37.3 | 54.1 |
| E | per-line trees (no network) | yes | 95.8 | 79.3 | 58.9 | 69.1 | 78.0 |

| arm | within 0.112 s, 4-5 lines | within 0.112 s, all | solved and right on 20 fresh inputs, 4-5 lines | same, all | µs per candidate |
|---|---|---|---|---|---|
| A0 | 36.3 | 53.6 | 31.8 | 49.6 | 10.9 |
| A | 37.9 | 55.3 | 33.2 | 51.3 | 10.7 |
| **B** | **63.2** | **73.3** | **60.4** | **71.0** | 24.2 |
| C | 59.8 | 71.0 | 57.1 | 68.7 | 21.4 |
| D | 37.4 | 54.1 | 33.1 | 50.4 | 10.7 |
| E | 63.6 | 73.7 | 61.2 | 71.7 | 24.5 |

**Registered tests** (900 tasks of 4 and 5 lines; 95% interval from a paired bootstrap over tasks
within seed):

- **D1 passed.** State model on the best guide: 69.1% against 37.6%, **+31.6 points** (+28.4 to
  +34.8). 294 tasks gained, 10 lost.
- **D2 passed.** The same at equal CPU time, 0.112 s per task: 63.2% against 37.9%, +25.3 (+22.3 to
  +28.4).
- **D3 passed.** A state model that never saw a task longer than 3 lines or a state deeper than 2:
  65.2% against 37.6%, +27.7 (+24.7 to +30.8).
- **D4 passed.** No network anywhere, against the best guide with the network: 69.1% against 37.6%,
  +31.6 (+28.4 to +34.8).
- **D5 passed.** Counting only solutions that also give the reference program's output on 20 fresh
  inputs: 60.4% against 33.2%, +27.2 (+24.1 to +30.4).

Per seed, 4-5 lines: 35.0, 39.7, 38.0 without the state model; 65.3, 71.0, 71.0 with it.

## What else the data shows (no pass mark)

- **By length.** +5.3 points at 3 lines (+2.9 to +8.0), +34.9 at 4 lines (+30.2 to +39.6), +28.2 at
  5 lines (+24.0 to +32.4). Over all 1,350 tasks 77.9% against 55.0%.
- **Candidates.** On 4-5-line tasks the search with the state model solves after 296 candidates what
  the best guide alone solves after 10,000. Solved after 100 / 1,000 / 10,000 candidates: 25.3 / 48.0
  / 69.1% against 16.2 / 25.7 / 37.6%.
- **Time.** A candidate costs 24 µs with the state model and 11 µs without. In 0.112 s the baseline
  executes about 10,000 candidates and the state model about 4,600.
- **The network adds nothing once the state model is there.** With it 69.1%, without it 69.1% (+0.0,
  -1.2 to +1.2, 4-5 lines). Without the state model the network adds nothing on these tasks either
  (-0.2, -1.6 to +1.1).
- **Trained on short programs only:** 3.9 points below the full model (-5.9 to -1.9), 27.7 above no
  model. Most of what the model knows does not depend on program length.
- **The two engine fixes:** +1.9 points over all tasks (+1.2 to +2.6). Real, and small next to the
  state model's +22.8.
- **Fresh inputs.** 97% of the solutions of 3-line tasks hold on 20 fresh inputs, 92-94% at 4 lines,
  81-82% at 5 lines, the same with and without the state model. Five examples leave room for programs
  that fit them and nothing else, more so for long tasks.
- **Solutions are often shorter than the reference.** Of the 1,051 solutions with the state model,
  549 are shorter than the reference program, 430 as long, 72 longer (best guide alone: 491, 252, 0).
  "A 5-line task" means the generator used 5 lines, not that 5 are needed.
- **Passing the cost on is the mistake to avoid** (development seed). Added to a state's children
  only: 63.7% of 4-5-line tasks. Added to all descendants as well: 36.3%, about the same as no model
  (34.7%). The steps-to-go heuristic of study 2 was built the second way.
- A second round of traces, collected under the state model, did not help (62.7% against 65.3% on
  the development seed). A model trained on the other guide's traces works as well (65.0%).
- 5,325 solutions re-executed.

## What this does and does not show

- **It moves the wall study 18 measured, and does not remove it.** 79% of the 4-line tasks solved
  instead of 44%, 59% of the 5-line tasks instead of 31%. 21% and 41% stay unsolved within 10,000
  candidates.
- **The relations are hand-written for this language.** Studies 4 and 5 had the system generate its
  own features; here it does not. Several relations look one arithmetic step ahead. Whether the
  system can build such relations itself for a new language is untested and is the next question.
- **Known idea, non-neural form.** A model over the states of a partial program is what PCCoder and
  the value functions of Ellis et al. do with networks (see [prior work](docs/prior_work.md)). New
  here is only that boosted trees on relations do it for this system, trained on its own traces.
- **One language, 38 functions, at most 5 lines.** No published benchmark was run.
- **Times belong to this implementation:** search loop and relations in Python, tree evaluation in
  C. The candidate counts do not depend on it.
- **The engine is about ten times faster than in studies 11-16 for every arm** (11 µs per candidate
  against about 120): the ordered list of possible lines is built once per type sequence, each state
  carries the set of its variables, and the cyclic garbage collector is off during a search. With
  default settings it executes the same candidates as study 16's search.
- **Not in the package yet.** `nnps` still plans the per-line guide alone for this language.
- **Deviation from the registration:** the test of seed 8 ran while the second core was idle (seeds
  6 and 7 ran side by side). Time per candidate was the same (10.5 against 10.8 µs).

Reproduce: `scripts/queue_study20.sh 6 7 8`, then `python3 src/analyze_study20.py`. Checks of the new search
(same candidates as study 16 with default settings, features and trees in C against Python and
LightGBM, every returned program solves its task): `python3 src/test_distsearch.py`.

# Study 19: the context mixer on a public benchmark, enwik8 (`run19.py`, `test_codec.py`, `analyze_study19.py`)

Study 18 compared the context mixer with references trained here. This study places it against
numbers other people published, on the file they all use: enwik8, the first 10^8 bytes of the
English Wikipedia dump of 3 March 2006. Protocol, the choices allowed on the first 10 MB, the
published reference numbers and the pass marks were committed before the file was read
([docs/prereg_study19.md](docs/prereg_study19.md), commit `43c834d`).

- **The file.** The benchmark's own host is blocked from this workspace, so a copy from GitHub was
  used (`lucidrains/x-transformers`, `data/enwik8.gz`, 36,548,940 bytes). Unpacked it has the
  official size, MD5 and SHA-1. It is not in this repository.
- **A real compressor.** `ctxmix.c` got a binary arithmetic coder. The model starts empty, learns
  while it codes and writes a file; a second empty model decodes it. The result counts only if the
  decoded file is identical.
- **Choices, on the first 10 MB only.** Articles as streams with immediate learning (1.6425 bits per
  character) beat one stream (1.6798) and adding each article to the tables when it ends (1.6599).
  None of ten single changes saved more than the 0.002 bits the rule asked for (the best, a larger
  mixer step, saved 0.0018), so the text setting of study 18 ran unchanged.

## Protocol C: compression of the whole file

100,000,000 bytes became **18,707,732 bytes** (1.497 bits per character). The decoded file is
identical to enwik8 (SHA-1 `57b8363b...9076b2`). 721 s to compress and 729 s to decompress on one
core, 4.4 GB of memory.

| program | kind | bytes | bits per character |
|---|---|---|---|
| gzip -9 | LZ77 | 36,445,248 | 2.916 |
| xz -9e | LZ77 | 24,703,772 | 1.976 |
| ppmd J1 | PPM | 21,388,296 | 1.711 |
| **context mixer (this study)** | context mixing, no hidden layer | **18,707,732** | **1.497** |
| lpaq9m | context mixing, light | 17,964,751 | 1.437 |
| paq8px_v206fix1 | context mixing, heavy | 15,849,084 | 1.268 |
| nncp v3.2 | Transformer trained while compressing | 14,915,298 | 1.193 |
| cmix v21 | context mixing with neural models | 14,623,723 | 1.170 |

Published sizes from the benchmark page, read 27 November 2026. As a check of the file and the
method, xz at preset 9e gives 24,831,648 bytes here and bzip2 -9 gives 29,008,758.

- **C1 passed**: 12.5% smaller than ppmd J1.
- **C2 failed**: 4.1% larger than lpaq9m, the published design closest to this one.
- Behind paq8px by 18%, nncp by 25% and cmix by 28%, as expected.
- The cost falls as it learns: 1.80 bits per character for the first megabyte, 1.64 over the first
  10 MB, 1.53 over the first 50 MB, and 1.41 for the last 5 MB.

## Protocol L: the split of the neural language-modelling papers

The first 90 MB learned (each article predicted before it is added), 5 MB validation, 5 MB test;
the setting of protocol C; validation reported and not used. Test bits per character:

| model | weights | frozen | adapting while it reads |
|---|---|---|---|
| **context mixer (this study)** | no hidden layer | **1.444** | **1.415** (the compression run's last 5 MB: 1.406) |
| multiplicative LSTM | 46M | 1.24 | 1.08 |
| AWD-LSTM | 47M | 1.23 | |
| LSTM, 4 layers | 96M | 1.155 | 1.020 |
| Transformer-XL, 12 layers | 41M | 1.06 | |
| Transformer-XL, 24 layers | 277M | 0.993 | 0.940 |
| Compressive Transformer | 277M | 0.97 | |

- **L1 failed**: the frozen mixer needs 1.444 bits per character against 1.24 for the multiplicative
  LSTM (validation 1.479).
- **L2 failed**: while it keeps learning it needs 1.406 at best (the compression run's last 5 MB;
  1.415 when it learns article by article, validation 1.458) against 1.08 for the same network with
  dynamic evaluation.
- Both were expected to fail; the distance is 0.20 bits frozen and 0.33 while learning. It
  learned the 90 MB in 899 seconds on one CPU core.

## Reading

- On prose the predictor is a sound classical compressor, between PPM and the light context-mixing
  program it was modelled on. It is not at the level of the heavy context mixers, and the neural
  language models are far ahead on their own split.
- Study 18's large margin on program text does not carry over in size: Wikipedia text has far less
  literal repetition inside a document than a source file has.
- The setting came from 6 MB of program text and survived a sweep on 10 MB of this file unchanged.
  lpaq and paq were tuned on this very file for years; closing the 4% was not attempted.
- For the system this changes no category: the mixer stays "situational", for streams that repeat
  themselves, at megabyte scale on a CPU.

## Limits

- One file, one run per protocol; no intervals (the references are single published numbers).
- The decompressor's size is not counted, as in the benchmark's enwik8 column.
- 139 KB per second and 4.4 GB of memory; no attempt at speed.
- Before the file arrived, a 100 MB stand-in of local Python files compressed to 10.46 MB (0.84 bits
  per character) in 682 s; its decoding was cut off when the session paused. The 3 MB stand-ins and
  enwik8 itself decoded identically.

# Study 18: why the system falls behind, and long-context prediction (`diag18.py`, `ctxmix.c`, `ctxmix.py`, `tokctx.py`, `run18.py`, `analyze_study18.py`)

Question put to the project: why is the system behind, and how can it use more tokens or characters
of context and stay accurate? Part 1 measures where it falls behind, from results already on disk.
Part 2 builds and tests one fix, for the "more context" part.

## Part 1: four measured causes (`diag18.py`, `results/diag18.json`)

**The sequence models remember almost nothing.** Bits per payment token by how many earlier payments
of the customer the model has seen (study-17 models and protocol):

| earlier payments | 0 | 1-3 | 4-15 | 16-63 | 64+ |
|---|---|---|---|---|---|
| Kneser-Ney 4-gram | 4.41 | 3.54 | 3.13 | 2.98 | 2.98 |
| purified state (best of study 17) | 4.42 | 3.38 | 2.98 | 2.86 | 2.87 |
| recurrent net, 32 units, trained on 32-token pieces | 4.46 | 3.48 | 3.01 | 5.29 | 6.73 |

Nothing improves after about 16 payments. Part 2 shows that on this stream that is mostly the data,
not the models (see "what the payment stream contains" below).

**Accuracy collapses with program length.** DeepCoder-style language, seeds 3-5, solved within 10,000
candidates: 86.0% of 664 three-line tasks, 46.8% of 190 four-line tasks, 41.3% of 46 five-line tasks
(per-line trees & network, the best guide). The headline 75% is mostly three-line programs. The guide
on this language never sees intermediate results.

**The readable rules are too small a model, and the covering search wastes rules.** BankSim test F1:
one tree with 7 leaves 0.736, 13 leaves 0.767, 44 leaves 0.822, 196 leaves 0.844; boosted trees with
about 9,300 leaves 0.880; the system's 3 rules 0.725, 10 rules 0.735 (below a 13-leaf tree).

**Scale.** About 700 programs for the sequence models, 30,000 for the guides, 10,000 candidates per
task in Python on two CPU cores.

## Part 2: a long-context predictor without hidden layers

Instead of squeezing the past into a small state, look it up. `ctxmix.c` is a context-mixing
predictor in the style of the PAQ compressors, written for this study:

- count tables for the last 0-10 symbols, for the current word, the previous word, the line so far,
  the character above, the indentation;
- the same kind of tables kept only inside the current document or customer ("local"), emptied at
  every stream boundary;
- two match models that find the longest earlier occurrence of the last few symbols (in the training
  text or in the same document) and predict what followed;
- a calibration table per model, and ONE logistic regression that mixes all predictions, with its
  weight vector chosen by (longest context seen, match length, bit position), trained online in one
  pass (Adagrad). A symbol is predicted bit by bit.

There is no hidden layer and no backpropagation. The compression literature nevertheless calls this
mixer a single-layer neural network, and the strictly count-based baseline here is the n-gram.
Everything learned is frozen for the test; inside a test document the local tables and the match
models keep running, the way a recurrent network keeps a state.

**Pre-registered** (before any test data was scored): L1 mixer against the best Kneser-Ney n-gram;
L2 against a small recurrent net trained on this CPU; L3 against the same mixer limited to the last
3 symbols. Pass if fewer bits per symbol with the 95% interval above 0 (resampling files or
customers), fail if more on average. Settings on validation only. Added before they were computed:
F1 and F2 (fraud, below).

### Stream A: characters of program text

The `.py` files of this machine's CPython 3.13.18 standard library, without tests, codec tables and
bundled data (no download; file list and SHA-256 in `results/results18_corpus_A.json`). Split by
file: 305 files / 6.05 MB training, 30 files / 0.50 MB validation, 42 files / 1.00 MB test. The test
files are unseen files of the same code base.

| model | bits per character | next character right |
|---|---|---|
| gzip -9, test files alone | 1.947 | |
| bzip2 -9, test files alone | 1.610 | |
| xz -9e, after reading the training text | 1.417 | |
| Kneser-Ney n-gram (order 16 and discount 0.95 chosen on validation) | 1.625 | |
| recurrent net (GRU, 256 units, 329,000 weights, 40 minutes on one core) | 1.605 | 69.4% |
| context mixer limited to the last 3 characters | 2.097 | 60.7% |
| **context mixer, frozen** | **1.083** | **80.0%** |
| context mixer that keeps learning after each test file (reported separately) | 1.067 | |

- **L1 passed**: 0.542 bits better than the n-gram (0.461 to 0.625), a third fewer bits.
- **L2 passed**: 0.522 bits better than the recurrent net (0.452 to 0.602).
- **L3 passed**: 1.013 bits better than itself with 3 characters of context (0.955 to 1.082).
- The right character gets at least 90% probability at 55.0% of positions (n-gram 42.5%, recurrent
  net 42.4%).
- Cost: the mixer learns the 6 MB in 73 seconds on one core, the recurrent net trained 2,400 seconds;
  the mixer's tables take 2.6 GB (0.8 GB costs 0.005 bits on validation), the net 1.3 MB.

What each part adds (validation, bits per character):

| inputs | bits |
|---|---|
| last 1 / 2 / 3 / 4 / 6 / 8 characters only | 3.63 / 2.77 / 2.17 / 1.95 / 1.81 / 1.76 |
| every table learned from the training text (10 characters, words, lines) | 1.658 |
| + match models, no local tables | 1.270 |
| + local tables, no match models | 1.214 |
| everything | **1.136** |
| everything, trained the usual way (each file added to the tables while it is predicted) | 1.219 |

- **Most of the gain is the document itself.** Without the local tables and the match models the
  mixer (1.66) is level with the n-gram (1.68) and the recurrent net (1.67). Reading its own document
  takes it to 1.14: names and idioms defined earlier in the file.
- **Training must match use.** Predicting each training file before adding it to the tables is worth
  0.08 bits, because that is the situation at test time. The step size of the mixer matters about as
  much: 1.226 at the first setting, 1.165 with the best constant step, 1.158 with Adagrad.
- By position in the file the mixer's lead over the n-gram grows from 0.33 bits (first 1,000
  characters) to 0.57 (after 16,000).
- Exploratory, after the registered test: a second weight vector chosen by the bits of the character
  decided so far (still one linear layer) gives 1.112 on validation and 1.061 on the test files
  (80.2% next-character accuracy).

### Stream B: payment tokens (BankSim, token = category x amount quartile, time split as in study 17)

Test period, 147,874 tokens of 4,099 customers, bits per token:

| model | bits |
|---|---|
| Kneser-Ney n-gram (order 3) | 2.883 |
| context mixer limited to the last 3 tokens | 2.874 |
| context mixer (registered setting) | 2.864 |
| context mixer + side contexts (added arm, see below) | 2.823 |
| **recurrent net (GRU, 64 units, 20,000 weights, 10 minutes on one core)** | **2.780** (second run 2.784) |

- **L1 passed, by little**: 0.019 bits better than the n-gram (0.016 to 0.021), 0.6%.
- **L2 failed**: the recurrent net is 0.084 bits better than the mixer (0.082 to 0.087).
- **L3 passed, by little**: 0.010 bits (0.008 to 0.011). Long context adds almost nothing here.

**What the payment stream contains** (`explore18_decomp.py`, validation). Splitting each model's loss
into three decisions: is the payment transport or not (0.53-0.56 bits), which other category (0.33-0.38),
and the amount quartile (1.93 bits for every model). Two thirds of the bits are the amount, which no
model predicts beyond the category. The recurrent net's lead is entirely on non-transport payments.
Two things explain it:

1. **Views of the past that whole-token contexts cannot express**: which categories occurred among
   the last 8 or 32 payments in any order and whatever the amounts; the last non-transport category
   and how long ago. Added as side contexts (`tokctx.py`), on validation only and before any
   test-period number of this stream was looked at: 2.876 to 2.838 on validation.
2. **Drift**: the share of food payments rises with the position in a customer's stream, from 1.6%
   (first 10 payments) to 5.7% (payments 110-119). The recurrent net tracks it (it predicts 5.1% food
   on validation, truth 5.4%); the mixer, whose tables average the whole training period, predicts
   4.0%. Position as a context or as a numeric input to the mixer recovered only 0.005 bits.

Added arm (**L4a failed, L4b passed**): with the side contexts the mixer is 0.041 bits better than
without (0.039 to 0.043) and still 0.044 behind the recurrent net (0.041 to 0.046). Habit contexts
per category, joint contexts and another binary code moved validation by less than 0.005 bits. The
rest of the gap is features the net learns and the hand-made contexts do not contain.

### The mixer as a fraud signal (protocol of study 17: learn from one half of the customers, score the other)

| model | test bits per token | fraud score AP |
|---|---|---|
| Kneser-Ney 3-gram | 2.951 | 0.100 |
| HMM, 32 states | 2.944 | 0.111 |
| purified state (best of study 17) | 2.894 | 0.128 |
| context mixer | 2.870 | 0.112 |
| context mixer + side contexts | 2.828 | 0.134 |

- The mixer predicts payments better than every sequence model of study 17 (with side contexts 0.065
  bits better than the purified state, 0.064 to 0.067).
- **F1 not confirmed**: as a fraud score the mixer with side contexts is +0.006 AP against the
  purified state (-0.004 to +0.017, inconclusive); without them it is worse (-0.016, failed).
- **F2 mixed**: as one extra feature for boosted trees (F1 0.891 alone), the surprise of the plain
  mixer gives 0.904 (+0.013, +0.005 to +0.021, passed); of the mixer with side contexts 0.895 (+0.004,
  inconclusive). The registered rule picks the setting with the better validation bits, which is the
  second. Study 17's purified-state surprise gave 0.907 (exploratory).
- A better predictor of payments is not a better fraud detector. Three different sequence models
  lift the trees by 0.004 to 0.016.

## Reading

- Where a stream repeats itself inside a document (program text here), looking the past up beats both
  an n-gram and a small recurrent net by a third, at a fraction of the training time. This is the
  answer to "use more characters": 80% of next characters right instead of 61% with 3 characters of
  context.
- Where the structure is in features of the past that nobody wrote down (payment tokens), a small
  recurrent net wins. A count model sees only what its contexts expose; finding those contexts by hand
  closed half of the gap.
- The diagnosis of part 1 needs one correction: on the payment stream the plateau after 16 payments
  is mostly the data. Two thirds of the bits are amounts that nothing predicts.
- Scale: on the public 1 GB text benchmark the top entries all use Transformer networks, with pure
  context mixing behind them (see docs/prior_work.md). Nothing here contradicts that. The claim is
  for megabytes of data and a CPU.

## Changes to the plan, all before the test data was scored

- The recurrent net trained on one core for 40 minutes (stream A) instead of two cores for 20, so the
  other core could run the rest. The first attempt mis-measured its step time (JAX returns before a
  step has finished) and was stopped after two minutes; the budget is now counted in training seconds.
- The n-gram baseline got orders up to 16 and five discounts, because its validation loss was still
  falling at order 10.
- Mixer training (each file predicted before it is added), the step rule and all settings came from
  validation sweeps (`results/results18_dev_*.json`, `logs/run18_dev_*.log`).
- The side-context arm for stream B (L4) and the fraud tests (F1, F2) were added after validation
  analysis and before any test-period number of stream B was computed.

## Limits

- One code base and one simulated payment set. The recurrent nets are small and trained for minutes on
  a CPU; a larger net trained longer would do better on both streams.
- The test files of stream A come from the same library as the training files.
- The mixer needs gigabytes of tables for megabytes of text, and its contexts for text were chosen by
  hand (words, lines, indentation).
- No standard benchmark was run (that needs a download).

# Study 17: one real dataset, BankSim card payments (`banksim.py`, `run17.py`, `explore17_rules.py`)

BankSim (Lopez-Rojas and Axelsson 2014) simulates card payments from real bank data: 594,643 payments
by 4,112 customers at 50 merchants, 7,200 frauds (1.2%). The file is CC BY-NC-SA and is not in this
repository (`BANKSIM_CSV` points to it; here a public GitHub copy of the Kaggle file, SHA-256
ae8a3ec9...a1187daa). Split by time: steps 0-119 training, 120-139 validation (every choice), 140-179
test (147,874 payments, 1,600 frauds). Every feature of a payment uses only its customer's earlier
payments. Intervals resample whole customers.

**Part A, readable rules** (best-first search over rule sets of up to 3 rules of up to 3 conditions,
every candidate checked exactly; 100 conditions; 15,000 candidates in 29 s):

| method | precision | recall | F1 |
|---|---|---|---|
| boosted trees on the same information | 0.882 | 0.901 | **0.891** |
| decision tree, depth 3 | 0.823 | 0.665 | 0.736 |
| rules from the system's search | 0.763 | 0.690 | 0.725 |

- Rules: IF amount >= 244.54; IF merchant = M980657600; IF category = es_leisure AND amount >= 79.65.
- **R1 failed**: rules minus boosted trees -0.167 F1 (-0.185 to -0.149; margin -0.05).
- **R1b failed**: rules minus depth-3 tree -0.011 (-0.019 to -0.004).
- Exploratory, after the test: up to 10 rules reach only 0.735. Rules can only add cases (an OR of
  ANDs); the trees also carve exceptions out of the amount threshold, merchant by merchant.

**Part B, sequence likelihood without labels** (token = category x amount quartile, 60 symbols; models
trained on one half of the customers score the other half; score = surprise of the payment given the
customer's history):

| model | validation AP | test AP | test AUC |
|---|---|---|---|
| purified state (Kraus, 4 operators, D=8) | 0.116 | **0.128** | 0.913 |
| unigram (category x amount rarity, no history) | 0.125 | 0.120 | 0.941 |
| HMM, 32 states | 0.106 | 0.111 | 0.895 |
| 4-gram & purified state | 0.100 | 0.108 | 0.899 |
| Kneser-Ney 4-gram | 0.092 | 0.093 | 0.892 |
| Kraus, complex, D=8 (pure) | 0.090 | 0.093 | 0.929 |
| recurrent net, 32 units | 0.052 | 0.053 | 0.745 |

- **S1 passed**: purified state minus 4-gram +0.034 AP (+0.027 to +0.043), minus HMM +0.016 (+0.011
  to +0.022). **S2 passed**: 4-gram & purified state minus 4-gram +0.014 (+0.011 to +0.018).
- **Correction (28 November 2026, from an outside review, [checked here](docs/review_check.md)).** The
  recurrent net's row is a training artefact, not a measure of the method. It was trained on pieces of
  32 tokens, each ending with the end symbol, and then scored on whole customer streams: it learned to
  expect the end after 32 tokens (study 18 measured 5.3 to 6.7 bits per token beyond 16 payments). A
  recurrent net trained on whole streams was the best model on these tokens in study 18. All other
  models here saw the same pieces; they cannot count to 32, so for them the cost is a slightly inflated
  end probability. S1 and S2 did not involve the recurrent net.
- Without labels every score is far below boosted trees (AP 0.956); history-based models are hurt
  because a third of customers have several frauds, so later frauds look familiar. The planned
  purified state at D=12 would have taken hours per fold on this CPU; D=8 with 1,500 training chunks
  was used (changed before any test score was computed).

**Part C, hybrids.** The pre-registered rule picked the sequence score with the best validation AP,
the unigram: as a rule condition it changed nothing (H-a inconclusive, +0.000) and as a feature it
did not help boosted trees (H-b failed, -0.006 F1). Exploratory, with the purified-state score
instead: boosted trees reach F1 0.907 against 0.891 (+0.016, +0.007 to +0.025) and AP 0.966 against
0.956. The context-aware score adds information the trees lack, but standalone AP was the wrong way
to pick it; this needs confirming on fresh data before it counts.

# Study 16: depth-specific guides (`nnps` with `depth_guides`, `run16_scale.py`, `analyze16d.py`)

From Microsoft's neural-guided deductive search patent (US 11,132,180): the scoring model is chosen by
the level of the decision in the search tree. Built as a switch on the integrated system.

**D2, DeepCoder-style language** (seeds 3-5, 900 test tasks; development seed 100 chose the form: per
line 69.3%, per line x presence 66.7%, presence 62.3%). The per-line guide is 38 boosted-tree models
of "function f at line k" on (task features, k); the search takes each candidate line's probability
from the row of the line it would fill (`nnps.domains.search_lines`, identical to the normal search
when every row is the same).

| guide | solved @1,000 | @10,000 | per seed @10,000 |
|---|---|---|---|
| per-line trees & network | **55.1%** | **75.4%** | 74.7, 73.7, 78.0 |
| trees & network (study 13) | 52.8% | 74.4% | 74.3, 71.7, 77.3 |
| per-line trees | 52.4% | 73.0% | 75.0, 69.7, 74.3 |
| per-line x presence trees | 51.4% | 72.8% | 75.0, 68.7, 74.7 |
| presence trees (study 11) | 49.2% | 70.8% | 72.0, 67.3, 73.0 |
| network (study 11) | 44.9% | 68.6% | 67.0, 66.7, 72.0 |

- **D2 passed**: per-line minus presence trees +2.2 (+0.9 to +3.7); at 1,000 candidates +3.2.
- Per-line trees & network against trees & network +1.0 (-0.2 to +2.2), level; against per-line
  trees alone +2.4 (+0.8 to +4.1).
- Presence trees and trees & network reproduced study 13 exactly on all three seeds.
- The integrated system now uses the per-line guide by default on this language (with the network
  when one is allowed).
- *Notes of 28 November 2026 ([review check](docs/review_check.md)).* (1) The network here and in study
  11 encodes values clipped to +-64, as DeepCoder's encoding does for its own value range, while the
  trees' features see exact values; a third of the tasks have output values beyond the limit. Raising
  the limit to 256 or 1,024 changed the network guide by -1.4 to +2.4 points on development seed 100
  (`explore20_nnclamp.py`, exploratory), so no handicap was measured, but the comparison was not
  like for like. (2) There is no per-line network to match the per-line trees. (3) These 900 test
  tasks are 664 / 190 / 46 tasks of 3 / 4 / 5 lines, so the table is mostly about 3-line programs;
  study 20 uses 150 of each length. (4) The search told apart the same lines in a different order
  and tried functions of the wrong type on the last line; fixing both adds about one point (study 20).

**D1, the loop** (pools 10-14; development pool 100: plain 957, depth bands 947, depth bands &
shared 954). Trees for depths 0, 1-2 and 3 or more, combined with the shared trees by a geometric
mean: 966, 960, 959, 961, 963 against 966, 962, 964, 954, 963; mean 961.8 against 961.8
(**D1 inconclusive**). The loop's guide already has the depth as a feature; splitting the data adds
nothing. 4,809 + 3,915 reported solutions re-executed.

# Study 15: hybrids of the tested solutions (`run10_loop.py` LOOP_GUIDE and SEQ_DREAM ensembles, `run15_seqhyb.py`, `analyze14o.py`, `analyze20.py`)

Hybrid versions of the components that had none, each pre-registered against the best existing
version. Loop results against study 13's all-parts loop (961.8), pools 10-14; development pool 100
chose and gated the variants (plain loop 957, trees & neural net 964, trees & tensor train 959).

| variant | end per pool | mean | against study 13 |
|---|---|---|---|
| guide: trees & neural net (geometric mean) | 974, 962, 962, 967, 962 | 965.4 | +3.6 (H5 inconclusive, ahead in 2 of 5) |
| guide: trees & tensor train (geometric mean) | 969, 964, 964, 959, 961 | 963.4 | +1.6 (H5 inconclusive, ahead in 3 of 5) |
| practice tasks from the 4-gram & Kraus ensemble | 966, 953, 960, 960, 960 | 959.8 | -2.0 (H6c failed) |

Sequence models, offline on study 14's splits (964 held-out programs):

| model | bits per token | against the 4-gram |
|---|---|---|
| 4-gram & recurrent net (neural reference) | 3.053 | +0.109 |
| 4-gram & Kraus, 4 operators per symbol, D=12 (geometric mean) | 3.108 | +0.054 (+0.039 to +0.069; H6a passed) |
| 4-gram | 3.162 | |
| Kraus, 4 operators per symbol, D=12 (locally purified state) | 3.223 | -0.060 (-0.092 to -0.028; H6b failed) |

- Development pool only: Kraus with 4 operators at D=16, 3.329 bits (D=12: 3.322); Kraus started as an
  exact smoothed bigram (D=25), 3.420 real and 3.338 complex; averages instead of geometric means were
  slightly worse for every pair.
- **Correction (28 November 2026, from an outside review, [checked here](docs/review_check.md)).** The
  "bigram start" was not the bigram model. With one operator per symbol a bigram is not a valid
  starting point, and the orthonormalisation step that makes it valid changes it: on a random table
  with 25 symbols the starting predictions are 1.76 bits per symbol away from the bigram's. An exact
  start needs as many operators per symbol as there are states. The two numbers above therefore say
  nothing about starting from a bigram. No registered test used this start.
- The geometric-mean ensemble of guides was the form that won on the scale test (study 13); inside the
  loop its gain is small and uneven across pools.
- 19,252 reported solutions re-executed.

# Study 14: quantum-inspired sequence models over programs (`seqmodels.py`, `run14_offline.py`, `analyze14o.py`, `analyze19.py`)

Tests the models of the quantum-inspired language-model proposal (MMLM-QI-001) and of a second design
(MPS trained by DMRG sweeps), with programs in place of text: 24 primitives plus an end symbol,
programs of at most 7 steps. Corpus per pool: the programs study 13's loop solved, split 72/8/20
(training, validation for early stopping, test). Sizes and settings chosen on development pool 100.

| model (pools 10-14, 964 test programs) | bits per token | parameters |
|---|---|---|
| Kneser-Ney 4-gram | **3.162** | 2,705 |
| small recurrent net (GRU, 32 units) | 3.164 | 5,945 |
| Kneser-Ney 3-gram | 3.173 | 1,380 |
| Kraus, complex, D=8, two operators per symbol (mixed states) | 3.290 | 6,416 |
| HMM, 32 states | 3.310 | 1,856 |
| Kraus, real, D=11 | 3.348 | 3,036 |
| Kraus, complex, D=8 | 3.353 | 3,216 |
| Kraus, complex, D=4 | 3.411 | 808 |
| spectral weighted automaton, rank 16 | 3.445 | 6,201 |
| Kraus, real, D=6 | 3.486 | 906 |
| MPS (Born machine), DMRG-style sweeps, bond dimension 16 | 3.566 | 33,545 |
| unigram | 4.021 | 25 |

- Kraus models: P(s | rho) = Tr(K_s rho K_s^dagger), sum K^dagger K = I kept exactly by a QR
  parametrisation trained with Adam; every next-symbol distribution checked to sum to 1. Cayley
  retraction on the Stiefel manifold (Adhikary et al. 2020) with a fixed step converged worse on the
  development pool (4.23 against 3.48 bits at D=4).
- **Q1 failed** at the main size: complex D=8 minus real D=11, -0.005 bits (-0.034 to +0.025). At
  the small size complex helps: complex D=4 against real D=6, +0.075 (+0.043 to +0.106).
- **Q2 failed**: the 4-gram is 0.191 bits per token better than complex Kraus D=8 (0.152 to 0.228),
  with fewer parameters.
- **Q5 failed**: the DMRG-trained MPS is 0.213 bits worse than complex Kraus D=8 (0.153 to 0.273)
  with ten times the parameters; position-specific tensors overfit about 700 training programs.
  Entanglement entropy across its cuts is highest between the first positions (2.4-3.4 bits) and
  falls towards the end. Each sweep step is a local gradient step on the merged pair of tensors.
- Mixed states help: two operators per symbol beat one by 0.063 bits (0.041 to 0.085), at twice the
  parameters.

**In the loop** (study 13's all-parts loop, pools 10-14, end of loop against 961.8):

| variant | end per pool | mean | against study 13 |
|---|---|---|---|
| practice tasks sampled from complex Kraus D=8 | 973, 955, 966, 958, 962 | 962.8 | +1.0 (Q3 inconclusive, ahead in 3 of 5) |
| practice tasks sampled from the 4-gram | 957, 961, 958, 956, 960 | 958.4 | -3.4 (Q3 failed) |
| 4-gram prior multiplied into the guide (weight 0.25) | 964, 959, 965, 962, 958 | 961.6 | -0.2 (Q4 failed) |

- Practice tasks sampled symbol by symbol start slower (880 against 903 after round 1) and catch up.
  The guide already sees the previous action and the depth, so a prior over the whole prefix adds
  little.
- 19,223 reported solutions re-executed.
- Not tested here: language or equation corpora, tree networks and MERA, pregroup grammars,
  PPMI/SVD initialisation, and the proposals' scaling and hardware claims.

# Study 13: hybrids of the best parts (`run11.py` ensemble arms, `run10_loop.py` ALLd with B_ROUND=600; `analyze16-18.py`)

**Guides on the scale test (H1).** Ensembles combine the guides' presence probabilities, as a
geometric mean (`a&b`) or an average (`a|b`). Development seed 100 chose the form: trees & neural net
70.3%, average 70.0%, with the Tsetlin machine added 70.0%, trees & Tsetlin 62.7% (trees alone 62.3%,
neural net 61.7%). Seeds 3-5, 900 test tasks, single guides re-run in the same process (identical to
study 11):

| guide | solved @1,000 | @10,000 | per seed @10,000 |
|---|---|---|---|
| trees & neural net | **52.8%** | **74.4%** | 74.3, 71.7, 77.3 |
| trees alone | 49.2% | 70.8% | 72.0, 67.3, 73.0 |
| trees & Tsetlin machine | 43.2% | 69.7% | 71.3, 65.7, 72.0 |
| neural net alone | 44.9% | 68.6% | 67.0, 66.7, 72.0 |
| Tsetlin machine alone | 32.1% | 55.7% | 59.0, 53.3, 54.7 |

- **H1a passed**: trees & neural net minus trees +3.7 (+2.0 to +5.3); at 1,000 candidates +3.6
  (+1.6 to +5.6); against the neural net alone +5.9 (+4.0 to +7.8).
- **H1b passed**: trees & Tsetlin minus the neural net +1.1 (-1.2 to +3.4). But the ensemble is 1.1
  points below trees alone: the Tsetlin machine adds nothing, and the pass comes from the trees.
- 3,052 reported programs re-executed.

**The loop (H2, H2c).** Every part that won in studies 7-12 together: library as actions, matching
for round 0, practice tasks, and 600 candidates per unsolved task per round. Pools 10-14.

| loop (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 | executions |
|---|---|---|---|---|---|---|---|
| all winning parts | 674.0 | 902.8 | 940.2 | 951.6 | 958.0 | **961.8** | 780k |
| without practice tasks, 800 candidates | 688.8 | 874.6 | 920.4 | 932.6 | 939.2 | 942.8 | 740k |
| practice tasks, 300 candidates (study 12) | 622.2 | 865.0 | 909.4 | 927.2 | 936.8 | 941.8 | 597k |
| without practice tasks, 600 candidates | 674.0 | 855.2 | 908.0 | 923.2 | 931.8 | 936.0 | 619k |

- **H2 passed**: above both the practice-task loop at 300 (+15 to +22) and the 600-candidate loop
  without practice tasks (+19 to +48) in all five pools.
- **H2c passed**: above the loop without practice tasks at 800 candidates, which used 5% fewer
  executions, in all five pools (+20, +20, +20, +18, +17; mean +19.0).
- Reading: at 300 candidates practice tasks were worth only +5.8 at equal compute (study 12); at the
  larger budget they are worth +19. Extra search alone flattens out (936 at 600, 943 at 800);
  practice tasks keep the guide improving as the budget grows.
- 14,198 + 9,523 reported solutions re-executed.

# Study 12: practice tasks in the loop (`run10_loop.py` arms ALLd and ALLf; `analyze12-14.py`)

Each round, the combined loop of study 10 also trains on 3,000 practice tasks: random programs
sampled from the system's own action distribution (actions weighted by how often its solutions use
them, lengths drawn from its solutions), run on random inputs and kept if the outputs are
informative. Executions spent making them are counted. Pools 10-14, idiom regime, 7-step programs,
1,000 tasks, 300 candidates per unsolved task per round unless stated.

| solved of 1,000 (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 | executions |
|---|---|---|---|---|---|---|---|
| combined loop + practice tasks | 622.2 | 865.0 | 909.4 | 927.2 | 936.8 | **941.8** | 597k (291k making practice tasks) |
| combined loop (study 10) | 622.2 | 807.8 | 866.0 | 889.8 | 900.6 | 906.6 | 396k |
| study 5's best loop | 231.2 | 696.2 | 856.6 | 887.2 | 900.8 | 908.0 | not recorded |
| combined loop, 450 candidates | 651.2 | 835.0 | 896.6 | 915.8 | 921.6 | 924.4 | 511k |
| combined loop, 600 candidates | 674.0 | 855.2 | 908.0 | 923.2 | 931.8 | 936.0 | 619k |

- **T3b passed**: ends higher than study 5's best loop in all five pools (+56, +29, +33, +22, +29;
  mean +33.8).
- **T3c passed, but under-matched**: higher than the 450-candidate loop in all five pools (+17.4),
  which used 17% fewer executions.
- **T3d inconclusive**: against the 600-candidate loop, which used 4% more executions, +5, +2, +26,
  -1, -3 (mean +5.8, ahead in 3 of 5).
- Reading: practice tasks are a cheap way to spend compute, worth a few tasks at equal executions;
  the jump above 910 comes mostly from compute. The 600-candidate loop also took less wall time
  (about 500 s against 720-970 s per pool, on a shared machine), because training on practice tasks
  costs time that executions do not count.
- **Development pool only (pool 100)**: practice tasks chosen at the frontier, asymmetric self-play
  style (9,000 drawn, those the previous guide cannot solve in 30 candidates kept first), ended at
  941, the same as plain practice tasks (941), after 2.8 times the executions. Not run on test pools.
- All 13,782 + 9,331 + 9,389 reported solutions re-executed on regenerated pools.

# Study 11: scale test on a DeepCoder-style language (`deepcoder.py`, `run11.py`, `tsetlin.py`, `analyze11.py`)

38 functions (HEAD, LAST, TAKE, DROP, ACCESS, MINIMUM, MAXIMUM, REVERSE, SORT, SUM, ten MAPs, four
FILTERs, four COUNTs, five ZIPWITHs, five SCANL1s), integer and list inputs, values -20..20,
straight-line programs. As in DeepCoder, a guide predicts from the input-output examples which
functions the program uses, and best-first search enumerates programs in that order. Training: 30,000
programs of 1-5 lines; test: 300 programs of 3-5 lines per seed, seeds 3-5. Budget 10,000 candidates.

| guide | solved @1,000 | @10,000 | 5-line programs | vs neural net @10,000 (95% interval) | training |
|---|---|---|---|---|---|
| boosted trees on generated features | 49.2% | **70.8%** | 37.0% | +2.2 (-0.2 to +4.7) | 229 s |
| DeepCoder's neural architecture | 44.9% | 68.6% | 39.1% | | 93 s |
| trees x matching | 48.6% | 70.3% | 39.1% | +1.8 (-0.7 to +4.2) | 229 s |
| neural net x matching | 45.7% | 68.0% | 39.1% | -0.6 (-1.4 to +0.2) | 93 s |
| Tsetlin machine | 32.1% | 55.7% | 30.4% | -12.9 (-15.8 to -10.1) | 96 s |
| matching, no training | 28.6% | 45.3% | 28.3% | -23.2 (-26.4 to -20.0) | 0 |
| blind | 21.6% | 38.1% | 26.1% | -30.4 (-33.7 to -27.2) | 0 |

- **S11 passed**: trees minus the neural net, lower end of the interval above -2 points. At 1,000
  candidates the trees are clearly ahead (+4.3, +1.6 to +7.0).
- Features: feature programs over the language's own list functions (study 4 style, with an exact
  difference template added), 592 per input slot; no hand-written features, no neural network.
- The neural net is DeepCoder's architecture (value embeddings, three dense layers, averaged over
  examples) trained on CPU on the same 30,000 programs, not DeepCoder's full-scale training, so this
  is parity with that baseline, not with published DeepCoder numbers.
- **Tsetlin machine** (written for this project in C, no library): one machine per function on its
  own 128 most informative bits of the generated features, 200 clauses, automata with 256 states;
  vote counts made into probabilities by a logistic fit on validation data. Best of six settings on
  development seed 100 (45.3%, 45.7%, 47.3%, 48.3%, 43.7%, 34.3% there). Against trees -15.1 (-17.8
  to -12.6). Its rules are readable conjunctions of feature tests, but they rank the functions less
  sharply than the trees' probabilities.
- 3,751 reported programs re-executed on regenerated test tasks.

# Study 10: everything in one loop (`run10_loop.py`)

Each round: mine the library; use it as actions (study 7) and as feature transforms (study 5);
select 120 + up to 40 built features (studies 4-5); train per-action trees on the loop's own
solutions. Round 0 is searched by training-free matching on generated features (study 9), so no
hand-written feature appears anywhere in the guide. Compared with study 5's best loop (built
features + library as features, primitive actions) on pools 10-14, idiom regime, 7-step programs.

| solved of 1,000 (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| combined loop | 622.2 | 807.8 | 866.0 | 889.8 | 900.6 | 906.6 |
| study 5's best loop | 231.2 | 696.2 | 856.6 | 887.2 | 900.8 | 908.0 |

- **T3 failed**: at the end the combined loop is -1.4 tasks on average (+11, -5, -1, -15, +3).
- It gets there faster: +24.4 tasks averaged over rounds 1-5, ahead in all five pools.
- Development pool: adding the hybrid guide (trees x matching) in every round lowered the end to
  893 (against 905); look-ahead was not added because it wins only by running every operation at
  every step.
- Reading: on this budget the loops converge to about 910 of 1,000; the parts that each helped
  change how fast the loop gets there, not where it ends.

# Study 9: hybrid guides (`run9.py`, `manylearn.Mix`)

Same 200-operation language, data and test tasks as study 6 (seeds 3-5), so every result pairs
task by task with studies 6 and 8. Two changes, both fixed on development seed 100:

- **Id dropout**: while training the tensor train, the identity of 30% of the operations is hidden
  at random in every step, so the description path has to carry the score (a standard zero-shot
  training trick). Operations without training data are scored as "unknown".
- **Hybrid**: p = p_tensor-train x p_matching^0.25, renormalised (both experts must agree).

| solved within 1,000 (900 tasks) | all trained | 40 unseen |
|---|---|---|
| tensor train (study 6) | 81.0% | 75.4% |
| tensor train with id dropout | 80.0% | 77.3% |
| **hybrid: tensor train with id dropout x matching** | **82.9%** | **79.3%** |
| neural net with descriptions (study 6) | 82.2% | 78.3% |
| neural net with id dropout | 82.0% | 78.1% |
| hybrid with the neural net instead | 83.0% | 80.3% |
| per-operation trees (study 6) | 80.0% | 52.9% |

- **T1 passed**: hybrid minus neural net with descriptions +0.7 (95% interval -1.1 to +2.3) all
  trained, +1.0 (-0.7 to +2.7) unseen; the rule asked for a point estimate of zero or more and a
  lower end above -2 in both.
- Fairness check: the same hybrid built on the neural net is level with it (-0.1, -1.0; both
  intervals include zero). The non-neural guide is level with the neural one, not ahead.
- At 100 candidates the hybrid solves 62.1% / 59.4% against 61.0% / 54.7% for the neural net with
  descriptions.
- **T2 failed**: matching on generated features (programs over the 24 primitives with the generic
  kit plus an exact-difference template, 673 features, sharpness 0.03 from the development seed)
  solves 66.7% on unseen operations against 69.4% for matching on hand-written features: -2.8
  (-4.4 to -1.1), beyond the -2 margin. Against blind: +43.4. Two variants tried afterwards on the
  development seed (one-sided comparisons; a target fixed-point test for every operation) did not
  improve it (69.3%, 69.0% against 69.0%) and were not run on the test seeds.

# Study 8: a guide that needs no training (`manylearn.Match`)

**Idea.** The search row describes the transformation still needed (current state to target) with
the 60 hand-written + grammar features and the exact-difference block. An operation's description
is the same features computed on what it does: run it on three fixed batteries of five random lists,
and describe each (input, output) pair. A training-free guide scores each operation by agreement:
every feature on which the two agree adds -log(share of operations with that description value), so
rare agreements count more, averaged over the batteries; p(op) is proportional to exp(0.5 x score).
The sharpness 0.5 was chosen on the development seed. Nothing is trained on any task.

This is the program-search version of attribute-based zero-shot classification (classes described by
attributes; Lampert, Nickisch and Harmeling, 2009). Related synthesis work samples operators'
input-output behaviour to learn abstract transformers (Atlas, Wang, Dillig and Singh 2018). I did not
find this exact training-free matching in program synthesis; the search was not exhaustive.

**Z1, zero-shot search** (study-6 test tasks, seeds 3-5, 900 per setting, solved within 1,000 candidates):

| | 24 operations | 100 | 200 | 200, 40 held out |
|---|---|---|---|---|
| blind | 50.7% | 24.1% | 21.0% | 23.2% |
| matching, no training | 92.9% | 74.2% | 70.1% | 69.4% |
| per-operation trees, trained on 20,000 tasks | 99.6% | 86.2% | 80.0% | 52.9% |
| best trained guide | 99.6% | 87.3% | 82.2% | 78.3% |

Matching minus blind: +42.2, +50.1, +49.1, +46.2 points; minus per-operation trees on held-out
operations: +16.6 (95% interval +13.1 to +19.8). Passed. At 100 candidates on held-out operations
matching (48.1%) equals the trained tensor train (48.6%) and beats per-operation trees (33.0%).

**Z2, the loop started from matching** (idiom regime, 7-step programs, pools 10-14, the study-7 loop
with round 0 searched by matching instead of blind search):

| solved of 1,000, mean of 5 pools | round 0 | round 1 | round 2 | round 3 | round 4 | round 5 |
|---|---|---|---|---|---|---|
| trees + library, started blind | 231.2 | 649.0 | 801.0 | 846.6 | 864.4 | 872.6 |
| trees + library, started from matching | 628.6 | 768.0 | 828.8 | 851.6 | 867.8 | 876.4 |
| trees, primitives, started blind | 231.2 | 623.0 | 771.0 | 824.2 | 840.8 | 849.4 |
| trees, primitives, started from matching | 628.6 | 762.8 | 814.6 | 842.8 | 857.6 | 864.8 |

- Round 0: matching solves 615-645 tasks per pool before anything is learned, against 225-237 for
  blind search, close to what the learned loops reach after one round of learning (601-649 on average).
- Primary test (trees + library): +31.8 tasks averaged over rounds 1-5, ahead in four of five pools
  (pool 14: -3.6). Inconclusive by the rule. End of loop: +3.8.
- Trees on primitives: +46.8 over rounds, five of five; +15.4 at the end. Tensor train + library:
  +37.2, four of five; +10.4 at the end.
- In development, multiplying the trained guide by matching in every round hurt (800 against 873).

**Reading.** A system can search usefully before it has learned anything, and can use operations it
has never seen, if it describes "what is needed" and "what this operation does" in the same terms.
Inside the loop this is a head start, not a higher ceiling.

# Study 7: the learned library as actions (`run7_loop.py`)

Loop rules of studies 1, 2 and 5 (1,000 tasks, round 0 blind, five rounds of learning from own
solutions, 300 candidates per task per round). Actions: the 24 primitives, or the primitives plus a
library re-mined every round (study-2 miner, up to 24 two- or three-step sequences). A library action
counts as one candidate; primitive executions are reported too. Training rows come from the system's
own solutions segmented into the current actions. Situation features are identical in every arm.
Fresh pools 10-14.

| end of loop (mean of 5 pools) | idiom, 7 steps | uniform, 5 steps |
|---|---|---|
| blind, primitives | 346.8 | |
| blind, primitives + library | 269.6 | |
| per-action trees, primitives | 849.4 | 877.2 |
| per-action trees, primitives + library | 872.6 | 867.8 |
| tensor train over action descriptions, primitives | 825.6 | 862.8 |
| tensor train over action descriptions, primitives + library | 857.6 | 849.4 |

- **H7a passed** (idiom): the library as actions with the tensor train, +36.4 averaged over rounds
  and +32.0 at the end, five of five pools. With trees: +25.0 and +23.2, five of five.
- **H7b failed**: inside the loop the tensor train is behind per-action trees (-27.0 over rounds,
  ahead in no pool). The loop trains on a few hundred to a few thousand rows, where the trees do better.
- Blind search with the library is 77 tasks worse than without it, as in study 2: without a guide,
  a bigger action space only dilutes the budget.
- Uniform regime (no recurring structure to find): the library hurts slightly (trees -9.4, tensor
  train -13.4 at the end).
- Gains sit in long programs: 6-7 step tasks solved 66.6% (trees, primitives) against 71.8% (trees +
  library). The library arm used about 10% more primitive executions (0.70M against 0.63M per pool).

# Study 6: hundreds of operations (`manyops.py`, `manylearn.py`, `run6.py`)

**Language.** The 24 primitives plus families with an argument (add k, multiply by k, keep values
above k, take k, rotate by k, clamp at k, ...): 223 behaviourally distinct operations, none of which
lengthens a list. Languages of 24, 100 and 200 operations (each contained in the next), programs of
1-4 steps, 1,000 candidates per task.

**Operation descriptions.** Computed from behaviour only: the situation features of (battery,
operation(battery)) on three fixed batteries; 87, 132 and 154 informative columns.

**Guides** (situation features identical everywhere; only the representation of an operation changes):
per-operation trees (LightGBM multiclass); ranking trees over (situation, description, id); a tensor
train over situation x operation (a matrix product state on each side, contracted through a bond
matrix; configuration fixed on the development seed: bond 32, no per-step renormalisation, so it
behaves like an Exponential Machine, Adam); a neural net with an id-only output layer; a neural net
that also sees the descriptions. Cold start: 40 of the 200 operations held out of training and
validation, every test task uses at least one.

| solved within 1,000 (seeds 3-5, 900 tasks) | 24 | 100 | 200 | 200, cold start |
|---|---|---|---|---|
| blind | 50.7% | 24.1% | 21.0% | 23.2% |
| per-operation trees | 99.6% | 86.2% | 80.0% | 52.9% |
| ranking trees | 99.4% | 87.0% | 79.2% | 71.7% |
| tensor train (description + id) | 99.6% | 86.1% | 81.0% | 75.4% |
| neural net (id only) | 99.4% | 87.3% | 81.8% | 69.2% |
| neural net (description + id) | 99.2% | 86.8% | 82.2% | 78.3% |

- **S1 not passed**: at 200 operations with all trained, tensor train minus per-operation trees
  +1.0 (95% interval -0.7 to +2.7). All guides are within about 2 points; the neural net (id only)
  is 1.8 ahead of per-operation trees (-3.4 to -0.1). My earlier worry, that separate trees per
  operation would fall apart at hundreds of operations, did not materialise when every operation
  has training data.
- **S2 passed**: on held-out operations the tensor train is +22.6 ahead of per-operation trees
  (+19.4 to +25.6); ranking trees +18.8.
- **S3 failed**: with descriptions on both sides, the neural net is ahead of the tensor train on
  held-out operations by 2.9 points (-4.6 to -1.3), beyond the -2 margin; at 200 operations all
  trained the gap is -1.2 (-2.8 to +0.3).
- Descriptions help the neural net only for new operations (+9.1), not when all are trained (+0.4).
- Cost: ranking trees score every operation separately, 3-13 ms per candidate against 0.3-1.5 ms
  for the others. The tensor train takes the longest to train (210-450 s; the others 30-330 s).
- Development: the tensor train first used per-step renormalisation (77.7% at 200 operations);
  removing it gave 80.7-82.0%. Five tensor-train configurations were tried on the development seed;
  the neural nets kept the defaults of the earlier studies.

# Study 5: the loop on features it builds itself, and its library as feature programs (`run5_loop.py`)

Two questions. Does the self-improvement loop of studies 1-2 still work, and work better, when the
features are built by the system from its own solutions instead of written by me (H-A)? And when the
system mines a library from its solutions, do the library's operations, used as feature programs,
make the loop compound faster (H-B)?

## Setup

- **Loop**, unchanged from studies 1-2: a pool of 1,000 tasks, no reference programs shown; round 0
  is blind search with 300 candidates per task; then five rounds of (learn only from the system's own
  solutions, 300 more candidates on every unsolved task). Boosted trees and the 24 primitives as
  actions in every arm; only the features differ.
- **Fresh pools 3-7**, five per setting (pools 0-2 were used by studies 1-2; pool 100 is development).
  Settings: idiom regime (tasks composed from 24 hidden idioms) with programs up to 5 and up to 7
  steps; uniform regime up to 5 steps.
- **Arms**
  - *hand-written*: the 60 hand + grammar features (the study-2 loop, repeated on these pools).
  - *built*: 160 features synthesised from the primitives (study 4, one-sided pool), re-selected
    every round from the solutions found so far.
  - *built + library*: the 120 best built features, plus up to 40 features that use a library
    operation as their transform. The library is re-mined every round with the study-2 miner (the
    up-to-24 n-grams, n = 2 or 3, that save the most steps in the system's own solutions); sequences
    that behave like the identity, a primitive or an earlier entry are dropped. The 40 are chosen
    stage-wise (`featsynth.select_added`): candidates enter boosted trees together with the 120 base
    features and the ones with the largest gain are kept, so nothing is displaced.
  - *built + random compositions* (control, 7-step idiom setting only): the same, with every mined
    sequence replaced by a random sequence of the same length.

## Criteria fixed before the fresh-pool runs

- **H-A** per setting: pass if *built* ends with more tasks solved than *hand-written* in all five
  pools; fail if fewer on average; otherwise inconclusive.
- **H-B** in the 7-step idiom setting, on the mean number solved over rounds 1-5: pass if
  *built + library* beats *built* in all five pools and beats the random control in at least four
  of five pools with a positive mean difference; fail if it does not beat *built* on average;
  otherwise inconclusive. End-of-loop counts and the other two settings reported alongside.

## Results (5 fresh pools per setting, tasks solved of 1,000, mean over pools)

| end of loop (after round 5) | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| blind search, same total budget | 358.2 | 512.4 | 407.6 |
| hand-written features | 846.6 | 941.6 | 869.2 |
| built features | 884.6 | 960.0 | 905.6 |
| built features + own library | 898.4 | 963.0 | 914.0 |
| built features + random compositions | 903.6 | not run | not run |

| mean over rounds 1-5 | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| hand-written features | 779.9 | 901.8 | 827.5 |
| built features | 816.9 | 918.0 | 855.3 |
| built features + own library | 837.9 | 925.6 | 869.2 |
| built features + random compositions | 828.6 | not run | not run |

Round by round, idiom regime, 7 steps (every arm starts from the same blind round, 244.4):

| | round 1 | round 2 | round 3 | round 4 | round 5 |
|---|---|---|---|---|---|
| hand-written | 625.8 | 772.2 | 817.8 | 837.2 | 846.6 |
| built | 648.6 | 816.6 | 859.0 | 875.8 | 884.6 |
| built + own library | 682.2 | 840.4 | 877.0 | 891.4 | 898.4 |
| built + random compositions | 657.4 | 822.4 | 868.4 | 891.2 | 903.6 |

- **H-A: passed in all three settings.** *Built* minus *hand-written* at the end of the loop, per
  pool: +40, +50, +63, +27, +10 (idiom 7); +13, +25, +8, +15, +31 (idiom 5); +35, +30, +23, +58, +36
  (uniform). Means +38.0, +18.4, +36.4; ahead in 15 of 15 pools.
- **H-B: passed by the rule, with a qualifier.** Mean over rounds, *built + library* minus *built*,
  per pool: +25.2, +28.8, +2.8, +19.8, +28.2 (mean +21.0, five of five). Against the random control:
  +5.4, +17.6, +5.0, +6.0, +12.4 (mean +9.3, five of five). The qualifier: the advantage is a head
  start. At the end of round 5 the library arm is +13.8 ahead of *built* (four of five pools) but
  -5.2 behind the random control (ahead in one of five).
- Secondary settings: idiom 5 steps, library minus built +7.6 over rounds (four of five pools),
  +3.0 at the end (three of five). Uniform, where no hidden library exists: +13.9 over rounds (five
  of five), +8.4 at the end (four of five).
- The gains sit in long programs. Solved at the end among 6-7 step tasks (idiom 7): hand-written
  66.4%, built 72.9%, built + library 75.4%, built + random 76.6%.

## Reading

1. The loop no longer needs my features. It builds its own each round from whatever it has solved,
   and ends higher in every pool.
2. Library operations used as feature programs speed up the early rounds: after round 2 the library
   arm has solved 840 tasks, a level the hand-written loop reaches between rounds 4 and 5.
3. Most of that is multi-step look-ahead as such, not the learned library. Random 2-3 step
   compositions give +11.7 of the +21.0 over rounds and all of the end-of-loop gain. Mined sequences
   help in the uniform regime too, where there is nothing to recover. Only 3-5 of the ~23 mined
   entries behave like a hidden idiom in the 7-step setting (5-7 in the 5-step setting); the rest
   are equivalent forms and fragments.
4. Almost none of the added features is the obvious one, "this library operation applied to the
   state gives the target" (0.1%). They are softer comparisons such as
   `min(tgt) - min([cumsum>sort](cur)) constant?`: 48% apply the operation to the state only,
   41% to the target only, 11% to both.

## Cost

Equal candidates in every arm; wall-clock per pool is not equal.

| seconds per pool (mean) | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| hand-written | 102 | 51 | 79 |
| built | 224 (47 selecting) | 133 (49) | 193 (45) |
| built + library | 284 (99 selecting) | 201 (104) | 231 (98) |
| built + random compositions | 294 (98) | | |

## Development-pool observations (pool 100 only, not confirmed)

- Letting library features compete with ordinary ones for the same 120 slots made the loop worse:
  872 against 900 at the end (7 steps), 964 against 974 (5 steps). The same happened with random
  compositions (883 / 976) and with the true hidden idioms (870 / 969). Hence the stage-wise design.
- Supplying the true hidden idioms as the library (stage-wise) did no better than the mined one:
  876 against 910 (7 steps), 977 against 971 (5 steps).
- 120 against 160 built features: 974 / 969 (5 steps), 900 / 896 (7 steps).
- Arms that should behave alike differed by up to about 20 tasks on one 7-step pool.

## Limits

- Five pools per setting. The pool is the independent unit, because all tasks in a pool share one
  learner; the task-level intervals in `results/analysis5_output.txt` understate loop-to-loop
  variation.
- *Built* features include one-sided ones (one step of look-ahead), which my hand-written set never
  had. H-A compares what the system chooses to build with what I wrote, not equal information.
- The library is used only as feature programs. Using it as actions is the classic route (the
  Exploration-Compression algorithm, DreamCoder); in study 2 macro-actions without a learned policy
  hurt, and macro-actions with a learned policy were not tested here.
- The neural loops of study 2 were not repeated on these pools.
- All 51,824 reported solutions were re-executed on regenerated pools (`recheck5.py`).

# Study 4: can the system produce its own features? (`featsynth.py`)

Study 3 left one clear neural advantage: a network with a shared encoder learns from raw numbers
what boosted trees only get from features I supplied (15 hand-made ones plus a 45-feature grammar
with hand-picked aggregates and predicates such as "all even", "ascending", "number of distinct
values"). This study removes that supply without using a neural network.

## Method

A candidate feature is a tiny program assembled from two sources.

- **From the language itself (generated, not chosen):** a transform `T`, which is the identity or one
  operation of the language. List language: its 24 primitives. Loop language: every grammatical loop
  body of at most 2 tokens that emits something, used as a list-to-list function, with bodies that
  behave identically on a random battery merged; 41 remain. They are compiled to Python functions
  and checked against the interpreter on all 16,044 bodies of up to 3 tokens (`test_featsynth.py`).
- **A fixed kit, generic to lists of integers:** six reducers (len, sum, min, max, first, last), six
  list relations (equal, prefix, suffix, subsequence, sub-multiset, subset), and five templates:
  the order of `r(T(target))` against `r(T(state))`; whether that difference is zero / the same in
  every example / varying; a list relation between `T(target)` and `T(state)`; elementwise order;
  and the fixed-point test `T(x) == x`. Every feature is pooled over the five examples.

"State" is whatever the interpreter exposes at a search node: the current list in the list language;
the emitted list, the two variable traces, the guard-selected elements and the input in the loop
language (the same objects the study-3 features and the raw-number network were given).

- **Symmetric pool** (same `T` on both sides; describes the pair, as my hand-written set does):
  523 candidates in the list language, 4,236 in the loop language.
- **One-sided pool** (also `T` on one side only, so `T(state)` against the target is one step of
  look-ahead): 1,435 and 12,026 candidates.
- **Selection, training tasks only** (2,500 tasks in the list language, 1,200 in the loop language):
  rank by mutual information with the next token, drop identical columns keeping the simplest, keep
  300, fit boosted trees, keep the 120 with the largest split gain.

Everything else is the study-3 forward system unchanged: boosted trees, the same 20,000 training
tasks, best-first search, 1,000 candidates, the same 900 test tasks per setting (seeds 6-8), so each
result pairs task by task with study 3. All design choices were made on development seed 100. The
study-3 hand-feature runs were repeated inside this study and reproduce the stored results exactly
(7 of 7 repeated runs).

## Criteria fixed before the fresh-seed runs

- **F1** synthesised (symmetric pool) against hand-written features: pass if the 95% interval of
  the paired difference lies above -2 points in all three settings; fail if the difference is below
  -2 in any; otherwise inconclusive.
- **F2** synthesised beats boosted trees on raw numbers, interval above zero (list, 5 steps).
- **F3** against the raw-number network (DeepSets): reported, no pass/fail.
- **F4** the kit cut down to "length, first, last, equal, greater/less": reported as a cost.
  One-sided features reported separately because they carry look-ahead information.

## Results (seeds 6-8, 900 test tasks per setting, solved within 1,000 candidates)

| | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| blind | 35.2% | 24.3% | 32.7% |
| boosted trees on raw numbers (study 3) | 86.7% | not run | 76.0% (one seed) |
| boosted trees, hand-written features (study 3) | 97.1% | 84.6% | 86.0% |
| **boosted trees, synthesised features, symmetric pool** | **97.7%** | **86.4%** | **85.4%** |
| boosted trees, synthesised features, one-sided pool | 98.0% | 89.1% | 87.2% |
| boosted trees, synthesised, cut-down kit, symmetric | 96.4% | 82.8% | 86.4% |
| boosted trees, synthesised, cut-down kit, one-sided | 98.1% | not run | not run |
| boosted trees, 60 synthesised features (symmetric) | 96.2% | not run | not run |
| DeepSets on raw numbers (study 3) | 96.7% | 85.3% | 84.7% |
| hand-written features + look-ahead scorer (study 3) | 99.2% | 95.1% | 91.1% |

Paired differences in points, 95% bootstrap intervals over tasks:

| | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| F1 synthesised - hand-written | +0.6 (-0.3 to +1.4) pass | +1.9 (+0.2 to +3.6) pass | -0.6 (-2.0 to +0.8) inconclusive |
| same, at 100 candidates | +3.1 (+1.1 to +5.1) | +4.2 (+2.0 to +6.4) | +0.4 (-1.3 to +2.1) |
| F2 synthesised - raw-number trees | +11.0 (+9.0 to +13.1) pass | | +9.7 (+6.3 to +13.3), one seed |
| F3 synthesised - DeepSets | +1.0 (-0.1 to +2.1) | +1.1 (-1.1 to +3.2) | +0.8 (-1.1 to +2.7) |
| one-sided - DeepSets (not like for like) | +1.3 (+0.2 to +2.4) | +3.8 (+1.8 to +5.7) | +2.6 (+0.8 to +4.4) |
| F4 cut-down kit - full kit | -1.2 (-2.2 to -0.3) | -3.7 (-5.3 to -2.1) | +1.0 (-0.4 to +2.4) |
| cut-down kit - hand-written | -0.7 (-1.8 to +0.4) | -1.8 (-3.6 to -0.1) | +0.4 (-1.0 to +1.9) |
| one-sided - symmetric | +0.3 (-0.4 to +1.2) | +2.7 (+1.1 to +4.2) | +1.8 (+0.6 to +3.0) |
| one-sided - hand-written | +0.9 (-0.1 to +2.0) | +4.6 (+2.8 to +6.3) | +1.2 (-0.3 to +2.8) |
| one-sided - look-ahead scorer | -1.2 (-2.1 to -0.3) | -6.0 (-7.8 to -4.3) | -3.9 (-5.6 to -2.2) |

- **F1: inconclusive by the rule as written.** Two settings pass. In the loop language the interval's
  lower end is exactly -2.0 (18 wins, 23 losses of 900) and the rule required it to lie above -2.0.
  No setting failed, and on 7-step programs the synthesised set is ahead of the hand-written one.
- **F2: pass.** The gap that boosted trees showed on raw numbers is closed by features the system
  built itself.
- **F3:** level with the raw-number network in all three settings (all intervals include zero,
  all point estimates positive).
- **F4:** the size of the supplied kit matters in the list language (up to -3.7 points on 7-step
  programs) and not in the loop language. With one-sided transforms the cut-down kit loses nothing
  on 5-step programs (+0.1, interval -0.8 to +1.0, against the full kit one-sided).
- With 60 features, the same count as the hand-written set, the synthesised set is 0.9 points behind
  it (interval -2.0 to +0.1). It needs roughly twice as many features to match.
- One-sided features recover part of the study-3 look-ahead gain inside the ordinary forward search
  (7 steps: 84.6% hand-written, 89.1% one-sided, 95.1% look-ahead scorer).

## Cost

| mean over seeds | build + select | features | search time per candidate | fit |
|---|---|---|---|---|
| list 5 steps, hand-written | 0 s | 60 | 374 us | 29 s |
| list 5 steps, synthesised | 20 s (523 candidates) | 120 | 509 us | 38 s |
| list 5 steps, synthesised one-sided | 32 s (1,435) | 120 | 589 us | 43 s |
| list 5 steps, 60 synthesised | 19 s | 60 | 360 us | 28 s |
| list 7 steps, hand-written | 0 s | 60 | 360 us | 36 s |
| list 7 steps, synthesised | 22 s | 120 | 602 us | 52 s |
| loop language, hand-written (seed 6 only) | 0 s | 225 | 902 us | 191 s |
| loop language, synthesised | 39 s (4,236) | 120 | 945 us | 94 s |
| loop language, synthesised one-sided | 83 s (12,026) | 120 | 949 us | 101 s |

Search is 1.4-1.7x slower per candidate in the list language and about equal in the loop language;
selection adds 20-80 s once. For reference, the study-3 DeepSets runs took 99 / 136 / 329 s to train
and 10 / 39 / 61 s to search 300 tasks, against 10 / 38 / 57 s of search for the synthesised features
(different runs, so only roughly comparable).

## What the system chose

- The choice is stable: of the 120 features, 84 / 89 / 66 (list 5, list 7, loop) were selected in
  all three seeds.
- It rediscovered most of what I had written by hand, as fixed points and comparisons of its own
  operations: `sort(tgt) == tgt` (my "ascending"), `evens(tgt) == tgt` ("all even"),
  `abs(tgt) == tgt` ("non-negative"), `dedup(tgt) == tgt` ("no duplicates"),
  `len(dedup(tgt)) <=> len(dedup(cur))` ("number of distinct values"),
  `sort(tgt) equal of sort(cur)` ("permutation"), `sum(abs(tgt)) <=> sum(abs(cur))`.
- It also kept features I had not written, e.g. `sq(tgt) subset of sq(cur)` (same values up to
  sign), `sum(cumsum(tgt)) <=> sum(cumsum(cur))`, `max(sq(tgt)) <=> max(sq(cur))`.
- It has no counterpart of my "all multiples of 3" and "all perfect squares" predicates: no
  operation of the language computes them in one step.
- Loop language: 79% of kept features compare a reducer of a short loop body run on the target with
  the same body run on one of the exposed objects (emitted list, a variable trace, the guard-selected
  elements, the input), e.g. `len({if x>0:; emit x}(tgt)) <=> len({if x>0:; emit x}(emitted))`.

Notation: `a <=> b` is the pooled order of a against b; `constant?` asks whether a difference is the
same in every example; `X subset of Y` etc. are the list relations.

## Development-seed observations (seed 100, 300 tasks, not confirmed on fresh seeds)

- Transforms of depth 2 (421 behaviourally distinct compositions, 8,860 candidates) did not help:
  95.3% against 95.0% at depth 1, at twice the cost per candidate.
- Number of features kept, list 5 steps: 30 -> 91.7%, 60 -> 95.3%, 120 -> 95.0-95.7%, 240 -> 95.7%.
- One-sided pool in the loop language: 83.3% against 82.7% symmetric (it was then run on fresh seeds, table above).
- Compiling the loop-body feature programs changed no result (`results/results4_loop_100_dev.json`
  and `results/results4_loop_100_dev2.json` hold identical candidates and features) and halved the
  search time.

## What is still supplied by hand

1. The kit of reducers, relations and templates. It is generic to lists of integers, not to the
   tasks, and F4 measures what cutting it costs.
2. Which objects the interpreter exposes (in the loop language: traces, emitted list, guard-selected
   elements). The raw-number network was given the same objects.
3. Three numbers: 300 candidates after the first filter, 120 features kept, size of the selection
   sample. They were set once on the development seed and not tuned.

The neural route has its own manual supply, the architecture: on the same raw numbers a plain
one-hot MLP reached 80.0% (one seed), a small transformer 86.3% (development), and the hand-designed
shared-encoder network 96.7%.

## Limits

- This works because the tasks are programs in a known language, so features that predict the next
  step can be written in that language. Images or audio come with no such vocabulary, and nothing
  here shows the approach works there.
- Seeds 6-8 had already been used by study 3 for other methods. The method tested here was fixed on
  the development seed before it was run on them.
- Toy scale, as in the earlier studies.

# Study 3

Fresh seeds 6-8, 900 test tasks per setting unless stated, solved within 1,000 candidates
(a candidate = one executed prefix). All tests were stated before the runs.

## A. A language with a loop, two variables and conditionals (`reglang.py`)

`a = 0; b = 0; for x in xs: <body of 1-5 tokens>; return emitted list`, 28 tokens (updates of `a` and
`b`, emits, one-statement guards). Reference bodies are minimal (deleting any token changes the
output). A partial body does not walk towards the target, so the execution-guided protocol compares
the trace of each variable, the emitted list and the guard-selected elements with the target
(4 x 45 grammar features + task features + history). No sound duplicate-state merging exists here.

| | solved <= 100 | solved <= 1,000 | 3 / 4 / 5 tokens | fit (s) |
|---|---|---|---|---|
| blind search | 8.3% | 32.7% | 13 / 8 / 2 | |
| prefix only / boosted trees | 65.3% | 79.0% | 99 / 70 / 26 | 54 |
| prefix only / neural MLP | 62.4% | 78.4% | 99 / 68 / 26 | 43 |
| trace features / naive Bayes | 35.6% | 55.1% | 65 / 31 / 14 | <1 |
| trace features / boosted trees | 72.1% | 86.0% | 99 / 84 / 46 | 255 |
| trace features / neural MLP | 67.7% | 83.9% | 98 / 80 / 41 | 88 |
| raw numbers / DeepSets (neural) | 70.1% | 84.7% | 99 / 79 / 45 | 329 |
| raw numbers / boosted trees (seed 6 only) | | 76.0% | | 159 |
| trace features / look-ahead scorer (boosted trees) | 78.4% | 91.1% | 99 / 93 / 62 | 47 |

- A1 passed: trace-guided beats prefix-only by +7.0 points (95% CI +5.2 to +8.8) for boosted trees,
  +5.4 (CI +3.7 to +7.2) for the MLP.
- A2 passed: boosted trees vs MLP on the same trace features, G = 1.041 (CI 1.013-1.072); the trees
  are ahead by +2.1 points (CI +0.7 to +3.7).

## B. Backward search through invertible steps (`bidir.py`)

Eight of the 24 list primitives have exact inverses. A bidirectional policy (24 forward moves, 8
"strip the last step" moves, trained on every prefix / invertible-suffix split) was compared with the
forward policy on 7-step programs: 82.2% vs 84.6%, a difference of -2.3 points (CI -4.0 to -0.8).
**It hurts.** The larger action space costs more than the easier sub-problems return.

*Note of 28 November 2026 ([review check](docs/review_check.md)).* This holds for this design: one
policy receives the forward move and the backward move as two labels for the same situation, so it
must split its probability between them, and both kinds of move share one queue. It is not a result
about searching from both ends in general.

## C. Look-ahead (`lookahead.py`, `run3_reglook.py`)

Execute every successor, score the resulting state with a boosted-tree scorer shared across
primitives (trained on 8,000 tasks; 6,000 for the loop language).

| setting | forward policy | look-ahead | difference at 1,000 | difference at 100 |
|---|---|---|---|---|
| list language, 5 steps | 97.1% | 99.2% | +2.1 (CI +1.1 to +3.2) | +10.9 |
| list language, 7 steps | 84.6% | 95.1% | +10.6 (CI +8.6 to +12.7) | +19.9 |
| loop language | 86.0% | 91.1% | +5.1 (CI +3.3 to +7.0) | +6.3 |

The gain is per candidate checked. Each expansion executes 24 primitives, so per primitive execution
the forward policy is ahead (7 steps: 84.6% vs 78.2% within 1,000 executions, 92.7% vs 89.9% within
6,000). In wall-clock on the 7-step set the two are level up to 1 s per task (90.0% vs 90.6%) and
look-ahead is ahead at 3 s (95.1% vs 92.7%, same total time of 234 s vs 233 s for a forward policy
given 6,000 candidates). In the loop language look-ahead search took 6x longer (1,200 s vs 206 s).

## D. A neural architecture designed for raw examples (`rawnet.py`)

No features. Learned integer embeddings plus numeric side-channels, one encoder shared across the
five examples, mean and max pooling, small head; 363k parameters (747k for the loop language),
trained with Adam and backprop in JAX.

| solved <= 1,000 | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| blind | 35.2% | 24.3% | 32.7% |
| boosted trees on raw numbers | 86.7% | | 76.0% (one seed) |
| plain one-hot MLP on raw numbers (seed 6 only) | 80.0% | | |
| DeepSets on raw numbers | 96.7% | 85.3% | 84.7% |
| boosted trees on hand + grammar features (forward) | 97.1% | 84.6% | 86.0% |
| boosted trees on features + look-ahead | 99.2% | 95.1% | 91.1% |

- D1 passed: DeepSets beats boosted trees on the same raw numbers by +10.0 points (CI +8.0 to +12.1)
  on the list language and +8.3 (CI +5.0 to +11.7, one seed) on the loop language. The development
  observation that trees beat a *plain* MLP on raw numbers also holds on a fresh seed (86.7% vs 80.0%).
- D2 passed: against the feature-based boosted trees DeepSets has G = 0.993 / 1.013 / 0.975; the
  differences (-0.4, +0.8, -1.3 points) all have intervals that include zero. It ties the feature
  system without being given any features.
- A 2-layer transformer encoder (82k parameters) reached 86.3% in development with 4,000 training
  tasks, against 93.0% for DeepSets, and took 16x longer to train; it was not run on fresh seeds.

## E. Constraint solver (`z3syn.py`)

All 24 primitives encoded as SMT relations over bounded symbolic lists (each relation checked against
the interpreter), Z3 with iterative deepening and counter-example guided refinement, 20 s per task,
first 60 test tasks of the 5-step set.

| | solved | median time when solved | total time |
|---|---|---|---|
| Z3 | 51.7% (by length: 100 / 100 / 88 / 32 / 9%) | 2.3 s | 766 s |
| blind search to completion, duplicate states merged | 100% | 0.04 s | 19 s |
| forward policy (boosted trees, features) | 100% | 0.005 s | 1 s |
| look-ahead | 100% | 0.012 s | 1 s |

**Scale caveat.** Blind search to completion also solves 38 of 40 seven-step tasks within 20 s each
(54 s total, against 4 s for either learned search), because merging duplicate states collapses the
list language's search space. In the loop language, where no sound merging exists, it solves 25 of
30 tasks within 20 s (2 of 7 five-token bodies), against 28 of 30 for look-ahead.

## What study 3 changes

1. Loops, variables and conditionals did not separate neural from non-neural learners. The interface
   (expose variable traces) mattered again: +7 points.
2. The neural network's real advantage showed up where expected: it learns features from raw
   numbers. Boosted trees need the feature grammar; DeepSets does not.
3. The largest gain came from a non-neural idea, look-ahead through the interpreter, and it stacks on
   top of features: it is ahead of raw DeepSets by +2.6, +9.8 and +6.4 points.
4. Not run: look-ahead with a neural scorer on raw states; a tensor train in the loop language
   (`tt.py` is tied to 24 classes and its cost grows with the 228 inputs); automatic search for
   features as the non-neural counterpart of representation learning (the last of these is study 4).

# Study 2

## What changed

1. **Direct access to evidence.** Study 1's chain pushed all features through one 32-dim memory
   vector and had to carry the prefix in that vector too. Study 2's tensor train has one small
   matrix per input value and reads every input at every step:
   `score(x) = A_1[x_1] ... A_N[x_N] W`, `p = softmax(score)`. The score is linear in each core, so
   the loss is convex in each core; training is alternating convex optimisation (L-BFGS on one core
   at a time, right-to-left sweeps, early stopping). No end-to-end backprop. With bond >= 25 the
   train is initialised to reproduce the plain log-linear model exactly, so sweeps only add
   interactions.
2. **Execution-guided protocol.** Instead of (task features + prefix tokens), the proposer sees
   features of (current intermediate lists -> target) + previous token + depth. The interpreter
   carries the state.
3. **Grammar-generated features.** 45 features from four templates (`autofeat.py`) in addition to
   the 15 hand-made ones.
4. **Search.** Same best-first search for everyone, now with duplicate-state pruning.

## Confirmatory results (seeds 3-5, 900 test tasks per regime, solved within 1,000 candidates)

G = (model - blind) / (neural - blind), neural = 2x256 MLP with identical inputs and search.

| protocol / model | idiomatic | G | uniform | G | fit time (s) |
|---|---|---|---|---|---|
| blind search | 41.9% | | 35.7% | | |
| prefix / Born chain (study-1 design, re-run) | 86.2% | 0.828 | 57.1% | 0.461 | 42 / 22 |
| prefix / neural MLP | 95.4% | | 82.2% | | 37 / 22 |
| prefix / boosted trees | 95.9% | 1.008 | 81.3% | 0.981 | 41 / 24 |
| prefix / tensor train | 93.6% | 0.965 | 79.6% | 0.943 | 71 / 131 |
| exec, hand features / naive Bayes | 96.2% | 0.964 | 87.1% | 0.922 | <1 |
| exec, hand / associative memory | 98.0% | 0.996 | 89.0% | 0.956 | 1 / 3 |
| exec, hand / hypervector prototype | 90.9% | 0.870 | 82.3% | 0.837 | <1 |
| exec, hand / log-linear + conjunctions | 98.3% | 1.002 | 92.3% | 1.016 | 42 / 39 |
| exec, hand / boosted trees | 98.4% | 1.004 | 92.2% | 1.014 | 28 / 20 |
| exec, hand / tensor train | 98.0% | 0.996 | 91.7% | 1.004 | 43 / 93 |
| exec, hand / neural MLP | 98.2% | | 91.4% | | 42 / 22 |
| exec, hand + grammar / boosted trees | 99.0% | 1.000 | 96.2% | 1.013 | 40 / 28 |
| exec, hand + grammar / neural MLP | 99.0% | | 95.4% | | 25 / 23 |
| exec, hand / tensor train, Born read-out (seed 3 only) | 96.0% | 0.966 | 90.0% | 0.933 | 60 / 149 |
| exec, hand / tree tensor network (seed 3 only) | 98.0% | 1.000 | 93.3% | 0.994 | 110 / 242 |

Hypotheses fixed before the run, all passed:

- H1 tensor train, prefix protocol, G >= 0.90: 0.965 / 0.943 (it is still 1.9 / 2.7 points below the
  MLP there; intervals exclude zero).
- H2 tensor train, execution-guided, G >= 0.90: 0.996 / 1.004.
- H3 boosted trees and log-linear, execution-guided, G >= 0.90: 1.004 / 1.014 and 1.002 / 1.016.
- H4 grammar features: +4.0 points for boosted trees in the uniform regime (95% CI +2.7 to +5.4);
  boosted trees vs neural on the same features G = 1.000 / 1.013 (difference +0.0 / +0.8 points,
  intervals include zero: a tie, not a win).
- H5 best non-neural system vs prefix-protocol neural: +3.6 points (CI +2.3 to +4.9) idiomatic,
  +14.0 points (CI +11.8 to +16.3) uniform.
- H6 loop: boosted-trees loop keeps 101% / 103% of the neural loop's gain over blind search.

## Self-improvement loop (same pools and budget as study 1; mean solved of 1,000 after 6 rounds)

| | idiomatic | uniform |
|---|---|---|
| blind search, same total budget | 527 | 420 |
| study 1: Born chain loop | 657 | 397 |
| study 1: neural loop (prefix protocol) | 797 | 623 |
| boosted trees loop (exec, hand + grammar) | 953 | 882 |
| neural loop, same inputs | 947 | 868 |
| count-based learner (AODE) updated after every solution | 894 | 775 |
| neural net updated after every solution | 923 | 824 |
| library learning only (macros mined from own solutions, no learned prior) | 414 | 284 |

The online learners solve 800 / 636 (count-based) and 782 / 613 (neural) in the very first pass,
against 371 / 275 for blind search. Gains shrink every round in every loop. Study-1 loops used the
earlier search without duplicate-state pruning (its blind control was 515 / 404).

## Limits from study 1, and what testing them showed

| limit | test | result |
|---|---|---|
| one memory vector | tensor train with direct access (H1, H2) | passes; ties the MLP when execution-guided |
| chain, not tree | tree tensor network, m = 26 | same as the chain (one seed) |
| bond size | bond 26 / 32 / 48 (dev) | 91.3 / 90.7 / 91.0%: no effect |
| interference | Born vs softmax read-out | Born slightly worse (one seed; dev agrees) |
| toy scale: length | programs up to 7 steps (dev, budget 3,000) | boosted trees 76.3 vs MLP 75.3 (hand); 84.3 vs 84.7 (hand + grammar); blind 19.0 |
| toy scale: data | 2,500 / 20,000 / 80,000 training tasks (dev) | boosted trees 87.3 / 92.7 / 93.0, MLP 88.0 / 92.7 / 93.3, naive Bayes 83.0 / 84.7 / 85.3 |
| hand-made features | 45 grammar-generated features (H4) | +4.0 points uniform; half of boosted-tree split gain |
| perception | raw clipped numbers, no features (dev, one run) | boosted trees 85.7 vs one-hot MLP 74.7 |
| hypervector memory | prototype classifier; exact associative memory | G 0.87 / 0.84; 0.996 / 0.956 |
| library learning | macros from own solutions, no prior | below blind search with the same budget |
| checked self-rewriting | rewrite rules, bounded-exhaustive check | 178 of 576 token pairs redundant, 0 of 10,000 programs broken; helps blind search only |

*Note of 28 November 2026 ([review check](docs/review_check.md)).* The steps-to-go heuristic added its
cost to a state and to everything below it. Study 20 measured that form on another language: it loses
almost the whole gain of a state model (36% against 64%; without a model 35%). So the line below is
not evidence against a distance heuristic.

Also tried in development without gain: steps-to-go heuristic, geometric-mean ensembles, a longer
token history, retraining on the system's own shorter solutions (median effort down, solve rate at
1,000 unchanged). The tensor train with 9 grammar features chosen by boosted-tree importance reached
93.7% on dev uniform (hand only: 90.7%); it was not run with all 60 features because its training
cost grows with inputs x bond^2 x classes.

## Not tested in study 2

Bidirectional search, look-ahead, constraint solvers, a language with loops and variables, and a
neural architecture for raw examples were all taken up in study 3. Still untested: stochastic
program search beyond a simple distance-guided baseline (58% on dev uniform), real code, anything
above toy scale.

## Prior work

The full map, with links, is in [docs/prior_work.md](docs/prior_work.md).

Feeding the interpreter's state back to the proposer is execution-guided synthesis (Chen, Liu and
Song, ICLR 2019). A tensor-train model of all feature-interaction orders is the Exponential Machine
(Novikov, Trofimov and Oseledets, 2016); the alternating convex training used here differs from
their Riemannian optimisation. Averaged one-dependence estimators are due to Webb, Boughton and Wang
(2005). Whether boosted trees or neural nets are better on tabular features is debated in the
literature.

The overall loop (search for programs, a learned guide, a library grown from solutions) is the
Exploration-Compression algorithm (Dechter, Malmaud, Adams and Tenenbaum, IJCAI 2013; guide = a
stochastic grammar, no neural network) and DreamCoder (Ellis et al., PLDI 2021; neural guide).
Non-neural learned guides for program search from features of the examples go back to Menon et al.
(ICML 2013; a library of "clues" and a log-linear grammar) and Euphony (Lee, Heo, Alur and Naik,
PLDI 2018; probabilistic higher-order grammar).

Study 4 is closest to property signatures (Odena and Sutton, ICLR 2020): properties are small
programs in the same language as the programs being synthesised, generated at random, pruned, and
fed to a neural network; BUSTLE (Odena et al., ICLR 2021) applies them to intermediate values in
bottom-up search. What differs here: features compare the current state with the target at every
step of a forward search, selection is by mutual information and tree gain, the consumer is boosted
trees, and the result is tested pairwise against hand-written features and a raw-number network.
Generating features from a domain's own vocabulary and selecting a few is also Deep Feature Synthesis
(Kanter and Veeramachaneni, 2015) for relational data and Bonet, Frances and Geffner (AAAI 2019) for
planning. I found no earlier use of a tensor network as the guide in program search; that search was
not exhaustive.

# Study 1

### Setup

- **Task.** Find a list-processing program (1-5 steps from 24 primitives) from 5 input/output
  examples. Two regimes: `idiom` (programs reuse a hidden library of idioms and wrapper pairs)
  and `uniform` (random programs).
- **Inputs.** Every learned proposer gets the same 15 hand-made discrete features of the examples.
- **Search.** Best-first over program prefixes ordered by prefix probability. Cost unit: one
  executed prefix ("candidate"). All methods share one sound pruning rule (no primitive lengthens
  a list) and the same 2% uniform smoothing.
- **Proposers.**
  - `blind`: uniform enumeration, shortest first.
  - `born_tn`: Born-machine MPS in isometric form, bond dimension 32 (a 5-qubit memory register,
    simulated exactly), 136,497 parameters. Trained by local sweeps: one tensor at a time, line
    search for feature tensors, Riemannian steps with polar retraction for the isometries.
    Conditionals are exact; the distribution is exactly normalised for every feature vector.
  - `nonneg_chain`: identical shapes, non-negative entries, linear probabilities (an input-output
    hidden Markov chain). Removes interference. Trained with Adam on log-parameters.
  - `neural_mlp`: 2x256 ReLU MLP, 115,481 parameters, Adam and backprop (scikit-learn), early
    stopped on validation log-loss. Default settings, not tuned.
- **Data.** 20,000 training tasks, 2,000 validation, 300 test tasks x 3 seeds per regime.
- **Primary metric.** Share of test tasks solved within 1,000 candidates, as guidance gain
  G = (born_tn - blind) / (neural_mlp - blind).

### Head-to-head (seeds 0-2, 900 test tasks per regime)

| | Idiomatic | | | Uniform | | |
|---|---|---|---|---|---|---|
| | solved <=1,000 | bits/program | median candidates | solved <=1,000 | bits/program | median candidates |
| blind | 46.6% | 19.87 | 1,693 | 32.4% | 19.82 | >3,000 |
| nonneg_chain | 84.8% | 11.08 | 46 | 48.0% | 16.39 | 1,154 |
| born_tn | 90.0% | 9.78 | 16 | 53.3% | 17.30 | 780 |
| neural_mlp | 97.3% | 6.42 | 4 | 78.6% | 11.53 | 85 |

- G at 1,000 candidates: idiomatic 0.856 (95% bootstrap CI 0.822-0.887; per seed 0.865, 0.853,
  0.848); uniform 0.453 (CI 0.405-0.501; per seed 0.459, 0.396, 0.511).
- Seen vs novel reference programs, solved within 1,000 (born_tn / neural_mlp):
  idiomatic seen 97.7% / 99.6%, novel 63.2% / 89.6%; uniform seen 95.7% / 99.2%, novel
  36.3% / 70.2%.
- Interference ablation (born_tn minus nonneg_chain, solved within 1,000): +5.2 points
  (CI +3.8 to +6.9) idiomatic, +5.3 points (CI +3.4 to +7.3) uniform. The two were trained with
  different optimisers, so this is suggestive rather than clean.
- Cost, single thread: training 51 s / 27 s (born_tn) vs 34 s / 26 s (neural_mlp). Search time per
  candidate 43.5 / 45.2 microseconds vs 56.6 / 70.2 (blind: 37.2 / 31.7).

### Self-improvement loop (1,000 tasks per pool, 3 pools per regime)

No reference programs are shown. Round 0 is blind search with 300 candidates per task; in each of
5 further rounds the proposer is trained only on programs it has found, then spends 300 more
candidates on each unsolved task. Control: blind search with the same total budget (1,800).

Mean solved after each round:

| | Idiomatic | Uniform |
|---|---|---|
| blind, same budget | 371, 438, 467, 482, 495, 515 | 275, 341, 362, 380, 392, 404 |
| born_tn loop | 371, 543, 590, 624, 646, 657 | 275, 331, 361, 378, 390, 397 |
| neural_mlp loop | 371, 620, 720, 765, 783, 797 | 275, 469, 564, 595, 613, 623 |

Final counts per pool: idiomatic born_tn 685, 639, 647 vs blind 530, 507, 508 vs neural 818, 773,
799; uniform born_tn 351, 448, 392 vs blind 378, 426, 409 vs neural 603, 660, 605.

### Development-phase notes (separate seeds 100-102, before the criteria were fixed)

- Bond dimension 64 (504k parameters) lowered training loss to 11.7 bits but left validation at
  16.3 bits in the uniform regime: more memory was spent on memorising.
- Replacing the matrix-product feature encoder with a product-form (CP) encoder changed nothing.
- `fchain.py`, a factored variant (diagonal token gates plus rotations, memory 64, 31k
  parameters), removed the train/validation gap but underfit and trained about ten times slower;
  search results were no better. It was not carried into the confirmatory run.
- An untuned global-gradient (Adam) run of the same tensor network did worse than the sweeps.

### Limits listed after study 1

- Toy scale: 5-step programs, 24 primitives, 20,000 training tasks.
- The features were hand-made, so the experiment says nothing about perception from raw data.
- One tensor-network topology (a chain) was confirmed; trees were not tested.
- The neural baseline is a small default MLP, not a tuned model or a transformer.
- Both implementations are by the same author; three seeds per regime.
- The hypervector memory, library learning and proof-gated self-rewriting parts of the design
  were not tested here.

## Reproduce

Requires Python 3.13, numpy, scipy, scikit-learn, lightgbm; study 3 also needs jax and z3-solver;
studies 4 and 5 need nothing beyond lightgbm. The versions used are in `requirements.txt`. All
commands run from `src/`.

```
cd src
python3 test_chain.py && python3 test_fchain.py && python3 test_lab.py && python3 test_study3.py && python3 z3syn.py   # checks
# study 1
for r in idiom uniform; do for s in 0 1 2; do OMP_NUM_THREADS=1 python3 run_main.py $r $s; done; done
for r in idiom uniform; do for k in born_tn neural_mlp; do for s in 0 1 2; do
  OMP_NUM_THREADS=1 python3 run_boot.py $r $k $s; done; done; done
python3 analyze.py
# study 2
for r in idiom uniform; do for s in 3 4 5; do OMP_NUM_THREADS=1 python3 run2_main.py $r $s
  OMP_NUM_THREADS=1 python3 run2_chain.py $r $s; done; done
for r in idiom uniform; do for s in 0 1 2; do
  OMP_NUM_THREADS=1 python3 run2_boot.py $r $s gbt_both,mlp_both,aode_online,mlp_online,library; done; done
python3 analyze2.py
# study 3 (seeds 6-8)
for s in 6 7 8; do python3 run3_reglang.py $s; python3 run3_reglook.py $s; python3 run3_raw.py reglang $s deepsets
  TN_MAXLEN=7 python3 run3_list.py $s fwd,bidir,fwdlong,look; TN_MAXLEN=5 python3 run3_list.py $s fwd,fwdlong,look
  python3 run3_raw.py list $s deepsets,gbt; TN_MAXLEN=7 python3 run3_raw.py list $s deepsets 20000 _L7
  python3 run3_blind.py $s; TN_MAXLEN=7 python3 run3_blind.py $s; done
python3 run3_raw.py reglang 6 gbt; python3 run3_raw.py list 6 mlp
python3 run3_z3.py 60 20; TN_MAXLEN=7 python3 run3_blindL7.py; python3 run3_blindreg.py
python3 analyze3.py
# study 4 (seeds 6-8; needs the study-3 result files for pairing)
python3 test_featsynth.py
for s in 6 7 8; do
  TN_MAXLEN=5 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1,full:minimal:1,sym:full:1:60
  TN_MAXLEN=7 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1
  python3 run4.py loop $s sym:full:1,sym:minimal:1,full:full:1; done      # add "hand," for the reproducibility check (seed 6 here)
TN_MAXLEN=5 python3 recheck4.py list; TN_MAXLEN=7 python3 recheck4.py list; python3 recheck4.py loop
python3 analyze4.py
# study 5 (fresh pools 3-7)
for s in 3 4 5 6 7; do
  TN_MAXLEN=7 python3 run5_loop.py idiom $s blind,hand,P160,L+,R+
  TN_MAXLEN=5 python3 run5_loop.py idiom $s blind,hand,P160,L+
  TN_MAXLEN=5 python3 run5_loop.py uniform $s blind,hand,P160,L+; done
TN_MAXLEN=7 python3 recheck5.py idiom; TN_MAXLEN=5 python3 recheck5.py idiom; TN_MAXLEN=5 python3 recheck5.py uniform
python3 analyze5.py
# studies 6-8 (see scripts/queue6_*.sh, queue7_*.sh, queue8.sh for the exact runs)
for s in 3 4 5; do for K in 24 100 200; do python3 run6.py $s $K blind,tt,nn_id,nn_desc,perop,rank; done
  python3 run6.py $s 200 blind,tt,nn_id,nn_desc,perop,rank 20000 "" cold; done
for s in 10 11 12 13 14; do TN_MAXLEN=7 python3 run7_loop.py idiom $s P_tt,L_tt,P_tree,L_tree,L_blind,blind
  TN_MAXLEN=5 python3 run7_loop.py uniform $s P_tt,L_tt,P_tree,L_tree
  TN_MAXLEN=7 python3 run7_loop.py idiom $s L_tree+m0,L_tt+m0,P_tree+m0 _m0; done
for s in 3 4 5; do for K in 24 100 200; do python3 run6.py $s $K blind,match:beta=0.5 2000 _match; done
  python3 run6.py $s 200 blind,match:beta=0.5 2000 _match cold; done
python3 recheck6.py; TN_MAXLEN=7 python3 recheck7.py idiom; TN_MAXLEN=5 python3 recheck7.py uniform; TN_MAXLEN=7 python3 recheck8.py
python3 analyze6.py; python3 analyze7.py; python3 analyze8.py
# studies 9-10 (scripts/queue9_*.sh, queue10.sh)
for s in 3 4 5; do A="tt_drop,prod(tt_drop,match,0.25),nn_drop,prod(nn_drop,match,0.25)"
  python3 run9.py $s 200 "$A"; python3 run9.py $s 200 "$A" 20000 "" cold
  BETA_GEN=0.03 python3 run9.py $s 200 matchgen 1000 _gen cold; done
for s in 10 11 12 13 14; do TN_MAXLEN=7 python3 run10_loop.py idiom $s ALL; TN_MAXLEN=7 python3 run5_loop.py idiom $s L+ _s10; done
python3 analyze9.py; TN_MAXLEN=7 python3 analyze10.py
```

Files, all in `src/`: `dsl.py` (DSL, tasks, hand features), `autofeat.py` (grammar features), `chain.py` /
`fchain.py` (study-1 Born chains), `tt.py` (tensor train and tree tensor network), `lab.py`
(protocols, all other learners, shared search), `rules.py` (rewrite-rule discovery),
`proposers.py` (study-1 baselines and search), `reglang.py` (loop language), `bidir.py`, `lookahead.py`,
`rawnet.py`, `z3syn.py`, `klearn.py` (study 3), `featsynth.py` (study 4: feature synthesis), `run4.py`,
`recheck4.py`, `test_featsynth.py`, `fs_dev.py` / `fs_dev2.py` (study-4 development runs; logs in
`logs/fsdev*.log`, `logs/run4_*_dev.log`), `run5_loop.py`, `recheck5.py` (study 5; development runs in
`logs/run5_*_100_dev*.log` and `results/results5_loop_*_100_dev.json`), `manyops.py` (the 223-operation language and operation
descriptions), `manylearn.py` (per-operation trees, ranking trees, tensor train and neural two-tower
guides, training-free matching), `run6.py`, `run7_loop.py` (studies 6-8), `run9.py`, `run10_loop.py` (studies 9-10), `run*.py`, `analyze*.py`,
`lab_dev*.py` (development runs; records in `results/lab_dev*.jsonl`, `logs/labdev*.log`,
`logs/scale_*.log`), `paths.py` (sends every script's result files to `results/`).

Study 19: `run19.py` (`check`, `sweep`, `compress`, `decompress`, `lm`, `dry`; run with `python3 -I`, the file is passed as an
argument), `test_codec.py`, `analyze_study19.py`. enwik8 is not in the repository.

Study 18: `diag18.py` (the diagnosis), `ctxmix.c` / `ctxmix.py` (context mixer), `tokctx.py` (side contexts for token
streams), `ngram_np.py` (Kneser-Ney baseline), `gru_char.py` (recurrent-net reference), `run18.py` (`prep`, `kn A|B`,
`dev A|B <stage>`, `gru A|B`, `test A|B`, `fraud`), `run17.py hybrid-18 <cm|cm_plus>`, `explore18_decomp.py`,
`explore18_node_A.py`, `analyze_study18.py`; integrated as `nnps/sequence.py`. Stream B needs the BankSim file (see study 17).

In `results/`: `results*.json` (raw per-task results including every program found), `summary*.json`,
`analysis*_output.txt`.
