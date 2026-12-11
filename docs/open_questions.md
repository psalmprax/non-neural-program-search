# Open questions

What has not been tested, in rough order of how much it could change the picture.

## 1. Scale beyond languages designed for this project

Studies 1-10 used two small languages written for the project, with programs of at most seven
steps. Study 11 rebuilt the head-to-head comparison on a DeepCoder-style language with programs of
3-5 lines (passed; see section 8). Still open: longer programs and published-scale baselines. Studies
28-29 used three more vocabularies, still with random programs from their own generators. Study 30 tested
the scorer on tasks people wrote (BUSTLE's 38 and SyGuS's 89 string tasks): ahead at 1 s, not after correction
at 30 s, and its extra fits on BUSTLE are mostly wrong on held-out examples. Open from there: (a) choosing among
fits (search on after a fit for a lighter program, or rank fits by plain weight) so the scorer keeps the plain
order's Occam prior; (b) held-out examples for SyGuS (the packaged test examples repeat the training ones; the
SyGuS-Org `.sl` files or splitting the examples would give some); (c) the `.sl` grammar constants, If built from
partial fits, and a published-model baseline run on the same machine. 6-line bit-vector tasks could not be certified here (searching every 5-line program needs more
than the machine's memory).

Engineering step that goes with it: port the hot path (interpreter, feature programs, best-first
search) to Rust as a Python extension (PyO3 with maturin), keeping experiments, learners and analysis
in Python. Results are counted in candidates, so they would not change; wall-clock would drop by an
estimated 10-100x where Python is the cost (look-ahead, feature synthesis, hundreds of operations).
The port can be checked task by task against the stored results, which hold every program found.
Faster execution also strengthens plain brute-force search, so the learned guide faces a harder
baseline.

## 2. Hundreds of operations (studies 6 and 8): what is left

Answered: with training data for every operation, all guides stay within about 2 points at 200
operations; for new operations, descriptions of behaviour carry the result (study 6); a
training-free guide that matches the needed transformation against each operation's behaviour
reaches 70% at 200 operations (study 8).

Still open:

- **Families with computed arguments.** Pick the family, then compute the argument from the
  examples (if every value grew by 3, k is 3), instead of treating add+1 ... add+15 as separate
  operations. Not built.
- **Better matching.** Matching uses one fixed sharpness and generic batteries of random lists.
  Weights learned from the loop's own solutions, or batteries drawn from the current tasks, are
  untested; multiplying a trained guide by matching in every round hurt in development.
- **Matching on features the system builds.** Matching uses the hand-written + grammar features.
  Running it on the study-4 built features would remove the last hand-written part of the guide.
- **Where the tensor train is behind.** The neural net with descriptions is 2.9 points ahead on new
  operations, and trees beat the tensor train in the small-data loop.

## 3. The library as actions (study 7): what is left

Answered: with a learned guide the library helps on tasks with recurring structure (+23 to +32 of
1,000 at the end of the loop) and hurts slightly without it. Still open: combining the library as
actions with the study-5 built features (the strongest loop so far), and libraries that keep growing
over many more rounds and longer programs.

## 4. Left over from study 3

- Look-ahead with a neural scorer on raw states.
- A tensor train in the loop language (`src/tt.py` is tied to 24 classes, and its cost grows with
  the number of inputs).

## 5. Loose ends inside the finished studies

- Study 8, test Z2, was inconclusive (four of five pools ahead; pool 14 -3.6). More pools would settle
  whether the head start from matching is reliable.
- Study 4, test F1, was inconclusive in the loop language (difference -0.6 points, interval -2.0 to
  +0.8, against a -2 margin). A replication on new seeds would settle it.
- The neural loops of study 2 were not repeated on the study-5 pools.
- In study 5 the library arm and the random-sequence control end within noise of each other. More
  pools would be needed to say whether the learned library is worth anything at the end of the loop.

## 6. Parts of the original design that were never built

- Gated self-rewriting. The loop rebuilds its features, trees and library; it does not rewrite its
  own code.
- A tensor network inside the later studies. After study 2 showed the tensor train ties the neural
  net and the trees, the cheaper trees were used.

## 7. Making the system fit perception, open-ended language, and problems without a checker

The system needs two things: a vocabulary of operations over the data, and a way to check an answer.
Where neither exists, it has to be supplied or borrowed.

**Perception (images, audio, signals)**

- Supply a vocabulary of classical operations (images: filters, edge detection, connected
  components, colour histograms; audio and signals: FFT, band-pass filters, onset detection) and
  search for pipelines, with labelled examples as the check. Searching for image-processing
  pipelines this way is decades old (genetic programming of image filters); it works for structured,
  low-level tasks and does not reach deep networks on natural photos.
- Carry study 4 over: generate many random small programs over signal operations, keep the
  informative ones, feed them to boosted trees. Precedent: ROCKET classifies time series with
  thousands of random, untrained convolution kernels and a linear model, and is competitive with deep
  networks there.
- Hybrid: a pretrained network turns pixels or audio into objects or tokens, and this system searches
  for programs over those. No longer non-neural, but the search and reasoning stay inspectable (the
  usual neurosymbolic design).

**Open-ended language.** Conversation is out of reach. Realistic: text with structure (extraction,
parsing and reformatting from examples, as in FlashFill), and pairing with a language model, which
proposes while this system searches and verifies in domains with checkers (code with tests, math with
verifiers, data with schemas).

**No way to check an answer.** Build a check, accepting that each is weaker than an exact match:
held-out examples (does the program generalise?), invariants and round trips (encode then decode,
conservation rules, unit consistency), simulators (planning and control), agreement among
independently found programs, and occasional human labels. Statistical checks can be overfitted by
searching harder, so strict hold-out data is required.

**Proposed test.** Time-series classification with a signal-operation vocabulary: built features plus
boosted trees, against ROCKET and a neural net on the raw series. The closest measurable step toward
perception here, and directly relevant to trading and transaction data.

## 8. Tests and implementations that would decide whether the system is worth pursuing

Assessment as of 26 November 2026: promising as a practical tool for problems that come with a
vocabulary of operations and a way to check answers; no evidence yet that it is a route to general
intelligence. It ties neural guides on every task tested here, improves itself in a loop, runs on
CPUs and produces readable programs, but all results are at toy scale, no component is new, and it
ties rather than wins on accuracy.

**Results of the three targets set on 26 November (studies 9 and 10)**

- **T1, close the neural gap: reached.** The hybrid guide (tensor train with id dropout x
  training-free matching) is level with the neural net with descriptions at 200 operations: +0.7
  points all trained, +1.0 on unseen operations. The neural net given the same hybrid treatment is
  level again, so this is parity, not superiority.
- **T2, nothing hand-written in the guide: not reached.** Matching on generated features is 2.8
  points behind matching on hand-written features (66.7% against 69.4%), though it needs neither
  training nor hand-written features. The missing information is probably properties that no
  primitive computes in one step (multiples of k, squares, exact ratios).
- **T3, a better loop: not reached.** The combined loop gets there faster (+24 tasks averaged over
  rounds) but ends level with the best earlier loop (-1.4). At this budget all loops converge near
  910 of 1,000.

**Alternatives tried for T2 and T3 (26 November)**

- **T3 with practice tasks (study 12): the loop ends higher (942 against 907-908; T3b passed), but
  most of the gain is compute.** At equal executions the loop without practice tasks reaches 936
  (T3d inconclusive, +5.8). Frontier practice tasks (asymmetric self-play style) did no better on the
  development pool at 2.8 times the executions. The roughly 910 ceiling was the search budget.
- **T2, development seeds only:** matching with a per-operation fixed-point test (symfix) is 2.2
  points behind hand-written features averaged over three development seeds (sym: -3.3), still just
  outside the margin; not run on test seeds. Untried: bottom-up search (BUSTLE-style), a richer kit
  (multiples of k, ratios, squares), constraints learned from failed candidates (Popper-style).

**Decisive tests**

1. **Scale: done (study 11), passed.** In a DeepCoder-style language of 38 functions, boosted trees
   on generated features are level with DeepCoder's neural architecture trained on the same data
   (+2.2, -0.2 to +4.7) and ahead at 1,000 candidates (+4.3). Still open: longer programs,
   more training data, the neural net trained at published scale, and a GPU comparison of cost.
   The Tsetlin machine written for the project is 15 points behind the trees; evolution strategies
   and lexicase-selection search are untried.
2. **One real dataset: done (study 17, BankSim card payments).** The system's rules are readable
   but 0.167 F1 behind boosted trees (R1 failed) and level with a depth-3 tree (R1b failed). The
   purified-state surprise score beat the 4-gram and the HMM (S1, S2 passed); as a feature for
   boosted trees it gave +0.016 F1, exploratory. Still open: confirm that gain on fresh data; rules
   with exceptions (decision lists); a second dataset (sensor time series or intrusion logs).
3. **Why it falls behind, and long context: done in part (study 18).** Measured: sequence models
   that use almost no context, accuracy that falls from 86% at three program lines to 41% at five,
   rules smaller than a 13-leaf tree, small scale. A context mixer without hidden layers fixes the
   context part for program text (1.08 bits per character against 1.62 for the n-gram and 1.61 for
   a small recurrent net; L1-L3 passed) and does not for payment tokens (L2 failed: a small
   recurrent net is 0.08 bits better; hand-made side contexts close half). Still open, in order of
   expected value:
   - **A guide that sees the intermediate results at every step** on the DeepCoder-style language,
     for programs of four lines and more (PCCoder reports 90% against 11% at length 8 for this
     change with a neural guide). The largest gap in the core system.
   - **Side contexts found by search**: let the system's own feature search (study 4) propose
     contexts for the mixer and keep those that lower validation bits. Nine contexts written by
     hand gave 0.04 bits; whether search finds them, and the drift the net tracks, is untested.
   - **A public benchmark: done (study 19).** enwik8 in 18.71 MB as a verified compressor: C1
     passed (smaller than ppmd), C2 failed (4.1% larger than lpaq9m); 1.444 bits per character
     frozen on the neural papers' split against 1.24 for a recurrent net (L1, L2 failed).
   - **Decision lists** for the readable rules (rules with exceptions), from study 17.
   - **A time-ordered, always-learning run** of the mixer on the payment stream: the frozen tables
     average the training period, and the stream drifts.

**Hybrid tests of the best parts (started 26 November)**

- **H1, ensembles of guides on the scale test.** Trees and neural net (geometric mean or average of
  presence probabilities), trees and neural net and Tsetlin machine, trees and Tsetlin machine. The
  development seed picks the form; seeds 3-5 test it. H1a: the best ensemble beats trees alone (pass
  if the lower end of the 95% interval is above 0; fail if the mean is below 0). H1b: trees and
  Tsetlin machine, an all-non-neural ensemble, against the neural net (pass if the lower end is above
  -2). **Done (study 13): H1a passed** (+3.7, +2.0 to +5.3; 74.4% against 70.8%); **H1b passed**
  (+1.1 against the neural net), but trees & Tsetlin is 1.1 below trees alone.
- **H2, every winning loop part together.** Library as actions, matching round 0, practice tasks and
  600 candidates per task, pools 10-14. Pass if it ends above both the practice-task loop at 300
  candidates (941.8) and the 600-candidate loop without practice tasks (936.0) in all five pools;
  fail if below 936.0 on average. Executions reported alongside. **Done (study 13): passed**
  (961.8), and **H2c passed**: +19.0 in all five pools against the loop without practice tasks at
  800 candidates, about the same executions.
- **Ensembles inside the loop: done (study 15).** Trees & neural net +3.6 and trees & tensor train
  +1.6 against study 13 (both inconclusive). Still open: weights other than equal for the ensemble;
  budgets above 600 with practice tasks; more pools to decide the +3.6.

**Quantum-inspired language-model proposals (study 14, 26 November)**

- Tested on programs: Kraus/HQMM models (real, complex, mixed), a DMRG-trained MPS, against
  n-grams, an HMM, a spectral automaton and a small recurrent net; as practice-task sampler and as
  prior in the loop. The n-gram wins offline; nothing beats study 13's loop.
- Left for MMLM (APEDP-X), not this repo: the same comparison on equation corpora and on byte-level
  text (WikiText-2, Penn Treebank), where the proposal's hypotheses H1-H3 are actually about.
  Carry over: compare Kraus models with automata of equal parameters; test complex against real at
  several sizes (here the gain vanished by D=8); give an MPS shared tensors or strong regularisation
  on small corpora; mixed states were worth +0.06 bits.
- A third design (a tensor-network language model, with its author's own correction and a
  TinyStories prototype) reached the same result on text: the 4-character n-gram beat every
  tensor-network model, and locally purified states were the best of the family. Two independent
  tests, on different data, show the same pattern. To do from it, in order of value:
  1. **Keep the stop rule as a standing gate.** Any future sequence model or proposer must beat
     the Kneser-Ney 4-gram and an HMM at equal size, or it stops. The 4-gram (3.162 bits per token
     on study 14's held-out programs) is the fixed sequence baseline.
  2. **Close the locally-purified-state question: done (study 15).** Four operators per symbol at
     D=12 is 0.060 bits behind the 4-gram (H6b failed); D=16 and a bigram warm start were no better
     on development. Combined with the 4-gram it adds +0.054 bits (H6a passed), but practice tasks
     drawn from the combination do not help the loop (H6c failed).
  3. **Conditioning on any position (idea only, not to build now).** A uniform MPS can score a
     program given its last steps as well as its first. Useful only if the search ever works from
     both ends at once (meet in the middle), which it does not.

**Ideas for the search engine, derived from its own failures (27 November; idea 1 tested in study 20, see below)**

Measured first (`explore20_distance.py oracle`, 60 tasks per length, 10,000 candidates): a *perfect* guide of the
present kind, one that knows exactly which functions the program uses, solves 100% at three lines, 100% at four
and 67% at five. The real guides solve 86%, 47% and 41%. So at four lines the loss is the guide's accuracy, and at
five lines even a perfect guide of this kind fails a third of the time: knowing which functions is not enough,
the order and the wiring are the search.

1. **Distance, not direction.** Instead of predicting the next line, learn how many lines apart two values
   are under the language (state and target), from cheap relations between them, on self-generated programs
   (every pair of values along a random program is a free training example). Use it as the cost-to-go in the
   search and to join a forward frontier with the target (meet in the middle without inverse functions, which
   failed in study 3). First check (`explore20_distance.py`, `results/explore20_distance.json`): a boosted-tree
   model trained on programs of at most 3 lines ranks the on-path state of fresh 4- and 5-line programs among 200
   random states of the same depth in the top 5 in 82-83% of tasks with one line to go, and in the top 20 in
   62-65% with two lines to go and 47-54% with three (chance: 2.5% and 10%). A model trained on all lengths is no
   better, so the signal carries over from short to long programs. Limits of the check: the competitors are random
   states, the real frontier is harder; 4,000 training tasks; 52 five-line test tasks. Known relatives: value
   functions over execution states (Ellis et al. 2019, neural, trained by reinforcement learning) and hindsight
   relabelling (CodeIt 2024, language models). The conditional code length of the target given the state under
   the context mixer of study 18 is a natural extra feature (a bound on "how short a program maps one to the
   other").
2. **Count the programs you never run.** Map states to a small set of abstract states *relative to the target*
   (the relations of idea 1, made discrete), count how each function moves between abstract states, and compute
   by exact dynamic programming (a product of transfer matrices) how far every abstract state is from "equal to
   the target". This is the pattern-database heuristic of puzzle solving; no use of it in example-based program
   synthesis was found in a first search. It is the classical version of the project's opening idea: all
   continuations evaluated at once, in the abstract space.
3. **Learn what never to try.** The loop only ever adds actions (macros). Its dual: mine prohibitions, pairs
   and triples of lines that always equal a shorter form on random inputs, and ban the longer form. Known
   relatives: rewrite-rule inference and Popper's constraints from failures (already on this list for T2).

**After studies 20, 21 and 22 (28 November): what is open now**

Twelve test seeds on this project's own tasks and one public benchmark: a state model lifts the solved
share of 4- and 5-line tasks from 34-38% to 65-69% (study 20). Its relations can be generated and
selected by the system (studies 21, 22). Relations between two variables bring it to 75% (study 23).
On another group's tasks with the same vocabulary the state model adds 12 to 14 points right on fresh
inputs, and tasks that need five lines are at 10% (study 24). A plain enumerator written in C, which
learns nothing, gets 44% of fresh 5-line tasks right within 0.31 CPU seconds against 10% for the
learned search, while the learned search is far ahead per executed line (study 25). What is open, in
the order I would take it:

0. **Learning inside a fast search: (a) done in studies 26 and 27.** A value scorer of 64 small trees
   inside the C bottom-up search adds 13.8 points on 6-line tasks within one CPU second and costs 12%
   of the speed (study 26). With relations the system makes from the language it adds 10.7 and is 5
   points behind the hand-written relations, about half of it speed (study 27). The guide's loss on
   top of the scorer was its cost scale: scaled by 0.25 it adds 4.0 (study 27). Open from there:
   a second vocabulary: **done in study 28** with three (integer lists with values up to ±10,000,
   strings, bit-vectors) on one engine (`xe.c`). The method pays on strings and integer lists and not
   on bit-vectors, where lines are too cheap; one scorer for all vocabularies is worse than each one's
   own, and one trained without the vocabulary still helps on two of three. Open from there: making
   the scorer cheap enough for vocabularies with cheap lines (score only some values, or fewer trees);
   vocabularies with constants taken from the examples (real spreadsheet string tasks need them);
   longer strings and lists; a second round of scorer traces collected with the scorer on; choosing
   among fits (item 1a); wiring `xe.c` into `src/nnps/`. What study 25 said before:
   Study 25 leaves two ways to make learning pay on CPU time.
   (a) Put the state model into the bottom-up search, to rank which values to combine first (what
   BUSTLE and CrossBeam do with learned models); the plain search there tries 21 million lines a
   second, so a model has to be cheap or used rarely, for example once per value instead of once
   per line. (b) Write the learned top-down search in C: C8 says it would need to be more than 10
   times faster per candidate than now, and its state model now costs about 23 µs a candidate, so
   the trees would have to shrink too. (a) starts from the stronger search.
1. **Tasks that need five lines.** Study 25: the wall of study 24 (10% right) was mostly search speed.
   A plain enumerator in C gets 46% of fresh 5-line tasks and 45% of the benchmark's 5-line file
   right within one second, and finds a program that fits for about 90%. Before that, on
   development tasks (30 November, `explore25.py`), a second round of traces collected with the state
   model on added 4.3 points (11.3 → 15.7%), of which 2.2 also came from simply collecting more traces
   with the guide alone ([review check](review_check.md)). Not tried: training tasks whose reference
   program is a shortest one (the exact search of `oe.c` can now certify them).
1a. **Choosing among programs that fit.** The system returns the first program that fits. With 3
   short examples 16 to 23% of those are wrong on fresh inputs on five of the benchmark's files and
   57% on its 5-line tasks; programs longer than the reference are right 30% of the time. On the
   benchmark's 5-line tasks every fit already has five lines, so a rule for shorter programs cannot
   help there. Agreement among up to five fits on 20 made-up inputs was tried on development tasks
   and changed nothing (+0.4 points): the wrong fits agree among themselves. One of the five fits is
   right on 19% of the tasks that need five lines, against 12% for the first fit, so a better rule
   has room. Counted in study 25 (mode C of `oe.c`): on 5-line tasks three examples leave a median of
   4 different shortest programs, a uniform pick among them is right 41% of the time, and no arm,
   learned or not, does much better (42-51% of the programs returned are right). Not tried: a prior
   over programs learned from many tasks, used to rank the shortest fits; made-up inputs chosen to
   split the fits (the inputs on which they disagree most).
1b. **Another vocabulary: done (study 28).** In three vocabularies with no hand-written relations the
   generated ones are enough to beat the plain search on two (strings, integer lists).
1c. **This project's generator against the benchmark's.** A third of the benchmark's tasks have an
   input the program never uses, and nearly all return a list; the retrained condition of study 24
   matched only the format. The stored results show that unread inputs cost about 2 points against
   tasks with a single list input of the same length (6.9 for the guide alone), and outputs equal to
   an input about 5. Training on shortest programs was not tried.
1d. **Why generated relations stay 3 points behind (studies 21-24: −3.2, −3.0, −3.2, −3.0; inside the
   fast search 5.3, of which about half is speed, study 27).** The
   generated pool lacks some kinds the hand-written relations have (contiguous slice, element-wise
   shift and ratio) and reduces an empty list to 0; coverage kinds were tried in study 21's
   development and dropped. Adding the missing kinds is a cheap test.
2. **What is left of the two-variable weak spot.** Tasks that end in ZIPWITH with +, - or * are at
   66% against 77.5% for the rest. Untested: a partner look-up that also finds a longer list starting
   with the partner (the exact look-up of study 23 cost more than it found); pair relations on
   transformed targets; a second round of traces collected with the pair relations switched on;
   compiling the whole per-state step (the pair relations cost 11 µs per candidate, which halves
   their gain at equal CPU time).
2a. **Pair relations typed by the kind of each variable.** The system's 40 pair relations hold only
   24 to 25 different ones once relations that coincide for numbers are merged; the hand-chosen 40
   hold 40. Separate pools for (list, list), (list, number) and (number, number) would remove the
   duplicates. Also open: three small speed fixes in the pair code, worth about 1 µs per candidate.
2b. **The bundle of fixes taken apart.** Study 23 tested the five fixes together (+3.0 per candidate,
   +2.7 at equal CPU time). Which of them matter is only known from single runs on the development
   seed. The audit's tighter dead-end rule (unread lists and numbers counted separately) is untested.
3. **Generated relations of single variables are still about 3 points behind the hand-written ones**
   (studies 21 to 24: -3.2, -3.0, -3.2, -3.0), all of it on 5-line tasks in study 22. The other
   languages of this repository already show the guide the current state, so they cannot test
   this; item 1b's second vocabulary can.
4. **Ideas for item 1 that have not been tried:** a real distance (lines to go) in place of yes/no;
   idea 2 (transfer matrices over abstract states, with probabilities); a search over values that
   agree on the examples in place of program prefixes.
5. **Programs that fit the examples and nothing else:** now item 1a. On this project's own tasks with
   five examples it was 14-19% of the 5-line solutions in every arm.
6. **Longer programs.** 6 to 8 lines, on tasks whose reference program is a shortest one. Before
   study 24 this item already said that half of the solutions found are shorter than their
   reference; study 24 showed what that hides (item 1).
7. **A per-line network** as the matching control for the per-line trees of study 16, and the network
   with a numeric input for large values.
8. **Wire the state model into `nnps`** and add it to the regression run.
9. **Software debts named by the outside reviews**: paths that only exist on the development machine,
   settings nothing reads, unchecked allocations in the C code, no licence, no packaging, script
   numbers that drifted from study numbers, an architecture page that stops at study 8, no charts in
   the README.

**Ideas taken from patents (search of 26 November, see prior work)**

- **A separate guide for each search depth: done (study 16).** On the DeepCoder-style language a
  guide per program line passed (+2.2; 75.4% with the network, the best so far) and is now the
  default there; inside the loop, guides per depth band had no effect. Still open: per-line guides
  for longer programs, where the gain may grow.
- **Conditional programs.** Microsoft's programming-by-example patent on disjunctive programs (US
  10,671,353) covers programs with branches. Here: add if/else over a learned predicate to the
  languages, so a program can treat inputs differently; needed for fraud rules and data cleaning.
- **Compressing the tensor-train guide for deployment.** Tensor-network patents (GTN Ltd, EP 3 646
  250; Multiverse Computing applications; US 12,699,921) are mainly about compressing neural
  networks with tensor networks. Only useful here if a guide must run on small devices.
- **Tsetlin machine on hardware.** Literal Labs' patents are on circuits; relevant only if the
  Tsetlin guide is ever put on a chip.
- **Freedom to operate before any commercial use.** Have a patent attorney compare the full claims
  of Microsoft's program-synthesis patents (US 10,795,645; US 11,132,180; US 10,671,353) with this
  system. The quoted claims name neural networks and LSTMs and this system uses trees, but only the
  full claim wording decides coverage.

**Implementations worth building if those hold**

- **Data transformation by example:** spreadsheet columns, ETL and cleaning steps from before/after
  samples; needs strings, dates and nulls in the operation set.
- **Fraud-rule synthesis:** readable rules from filters and aggregations over transaction history,
  scored on labelled cases with strict hold-out data.
- **Equation discovery:** the guide learns which operators past discoveries used and the library
  keeps recurring sub-expressions; numeric constant fitting has to be added.
- **Hybrid with a neural proposer:** a language model or network proposes candidates; this system
  searches, verifies and explains in domains with checkers (code with tests, math with verifiers,
  data with schemas).

## 9. A limit that more experiments here cannot remove

Building features from the language works because the tasks are programs in a known language.
Images and audio come with no such vocabulary unless one is supplied (section 7), and nothing in
this project yet shows the approach works there.

## 10. Left open by the builds after study 30

- **Choosing among fits.** The lighter-fit search after the scorer's fit turned 2 of BUSTLE's wrong fits right,
  post hoc; it needs a registered test on fresh tasks. If built from partial fits produced only wrong fits (6 of 6):
  it needs held-out examples or a ranker before it is worth keeping.
- **Superoptimizer.** The engine allows 8 variables (7 lines for one input); parity, population count and rounding
  up need more. Partner lookup is faster but its first programs are longer, and the plain search can miss shorter
  programs (P13); a complete search by lines, or a solver-based step as in Brahma, would be needed for a guarantee.
  No comparison with Brahma, STOKE or Souper on equal terms was made.
- **cmx.** Bit-exact on x86-64 and WebAssembly; untested on ARM hardware. On payment tokens it is 0.015 bits per
  token behind the float mixer it replaces and 0.10 behind the GRU; side contexts (study 18) were not ported.
- **Proposer hooks.** Tested with hand-written seeds and weights only; no language model was reachable.

## 11. Left open by study 31

- **Choosing among fits on three examples.** The engine fits 81% of PROSE tasks and is right on 43.7%. Candidates:
  ranking fits by agreement among several fitting programs on the unlabeled inputs, priors learned from many tasks
  over which views and pieces generalise, or asking for one more example where the fits disagree (a question a
  spreadsheet tool can ask).
- **The language model is 32 points ahead** (76.1% against 43.7%). The engine adds 13 tasks the model misses. Two
  ways to use both, each needing a fresh test: the model proposes (operations, constants, pieces) through the
  engine's hooks and the engine verifies and generalises; or the model's answers on unlabeled inputs choose among the
  engine's fits. cvc5 still needs permission to install.
- PROSE is used now; a further test needs new tasks.

## 12. Left open by the check after study 31 (5 December)

- **Reach, not choice.** On PROSE a perfect choice among the 8 lightest fits is right on 51.7% of tasks; the engine
  is at 43.7% and the language model at 76.1%. Section 11's "choosing among fits" can gain 8 points at most. What
  is open is how the search comes to contain the right program: more views and operations, pieces proposed from
  outside (the hooks of the builds after study 30), or a longer or better-ordered search. The fits of every task
  are saved outside the repository (`validate_prose31.py --save-pools`) for experiments that need no new search.
- **What a click is worth.** With the clicked rows as extra examples study 31's engine does as well as the click
  arms (PROSE: 51.4% against 50.8% with one row). On the two synthetic sets the rows the method picks help more
  than random rows (+5 to +16 points, one of four comparisons settled). Open: whether picking the row helps on
  real tasks, measured with random-row controls on tasks not yet used.
- **No model was in the loop.** Multiple choice among fits is capped by the 51.7% above. Constants or pieces
  proposed by a model, and Python written by a model (the fair rival for "a program, run without a model"), were
  not run. Model-written code needs a throwaway container: the runner here is a filter and limits, not a boundary.
- **Rules with exceptions against trees.** The list reaches F1 0.816 with 29 conditions; a tree with 29 splits
  0.832. Open: whether a search over lists can match a tree of the same size, and whether any user needs a list
  where a tree will not do.
- **The superoptimizer against compilers.** Five hand-written arithmetic programs end shorter than clang -O2 leaves
  them. Open: programs nobody chose, GCC, and a superoptimizer such as Souper on equal terms.
- **Where the parts could be used: what the measurements say so far.**

  | use | what it leans on | measured | missing |
  |---|---|---|---|
  | extractors for dirty columns, synthesized once, run without a model | a program instead of answers; a language that can only do string operations | right on 43.7% of PROSE tasks from 3 examples (model 76.1%), 0.36 s a task; the three extractors of the tabular demo right on every row | a way to lift 43.7% (a person checking, a proposer); the comparison with code a model writes once |
  | asking the user about one row | exact fits to choose between | a click is worth an example; picked rows ahead of random rows on synthetic sets | real tasks; a model given the same row |
  | readable fraud rules | every candidate checked exactly | BankSim F1 0.816 with exceptions, 0.725 without; same-size tree 0.832; boosted trees 0.891 | a setting that needs a list and not a tree |
  | a per-customer sequence score | 1 KB of state a customer, integers only, the same bits on every machine | +0.010 F1 on boosted trees (BankSim) | data where order matters beyond counts: on the generated table three history counts did better |
  | anomaly triage on event streams | the same | generated streams only, where a set lookup is perfect | any real stream |
  | proved peephole rewrites | search plus Z3 | 8 of 8 chosen programs, 5 beyond clang -O2 | programs nobody chose; other compilers and superoptimizers |
  | a small model choosing among fits | - | ceiling 51.7% on PROSE | (not a route to the model's 76.1%) |

## 13. Left open by the check of the cross-science and QEC-X commits (7 December)

- **Is any of the three new areas worth a registered study?** None has one. Each would need a question fixed in
  advance, data that were not used to build the code, and an established tool on the same inputs: a circuit
  optimizer for QPhase, a symbolic-regression system for the equation adapter, a stabilizer simulator and a
  matching or BP+OSD decoder for QEC-X.
- **The repeated-round loop beyond one code.** After the repair the 3x3 Bacon-Shor code fails 1.25% of the time
  at a 0.1% fault rate, against 3.34% for a bare qubit, and breaks even at 0.35%. Open: a noisy final readout and
  a preparation circuit in place of the two idealisations; measuring the two-qubit gauge operators, which is how
  this code is normally run; a second distance, without which nothing can be said about scaling; agreement with
  an independent simulator. The exact table stops at about 20 detectors; beyond that only BP+OSD is left, and it
  was compared with the table on this one model.
- **Do the adapters survive noise and real data?** The equation adapter does on twelve synthetic relations with
  1% noise. The dynamics, reaction-network, population and materials adapters now do on one planted model each
  (second round of the check): with 1% noise the planted model is validated, alone for three of them, and
  nothing is validated on a target that depends on nothing or on data from outside the family. Open:
  - **Noise the tolerance does not know about.** The tolerance is a fixed share of the spread (3%, and 5% for
    materials). At that much noise the planted model is validated in 0, 1 and 2 of 5 runs, above it in none. A
    gate that estimates the noise from the data, for instance from replicate measurements, would not need the
    user to guess it.
  - **Noise that is not independent.** Every run used Gaussian noise drawn afresh for each sample. Measured
    data have drift, outliers and errors shared between the splits, and held-out splits that share an error
    are not independent tests of a term.
  - **Stand-ins.** In the materials runs a pair of other descriptors matches the planted relation within the
    tolerance and is validated beside it. Whether descriptors that are this close can be told apart with more
    data, or should be reported as one group, is not settled.
  - **Variables of very different size.** Errors are pooled over the observed variables, so one with a small
    spread hardly counts in the residual gate.
  - The molecular, spectral, mechanism and pathway adapters were not run on noisy or measured input. Each
    adapter's "independent referee" shares its tables with the proposer.
- **What the search adds over fitting.** The equation adapter is best-subset polynomial regression with held-out
  gates. It returns the true law for the six polynomial relations and nothing for the six others. Open: whether
  the engine of studies 28 to 31 can propose the non-polynomial forms that a fixed basis cannot.
- **Small items left as found.** The QPhase referee counts a global phase as a difference. For an adapter
  that cannot claim uniqueness, the runner reports one validated candidate under the same decision,
  `INSUFFICIENT_EVIDENCE`, as no validated candidate. (The runner's two NaN cases were closed in the second
  round.)


## 14. Left open by the replay repair (9 December)

The repair and its measurements are in [`check_242bc30.md`](check_242bc30.md).

- **The cost of recording states.** A state event now carries the numbers it computed: about 12 kB for an
  observation and 24 kB for a rejuvenation at 256 particles and two hypotheses, against about 1 kB for a
  fingerprint. Writing is no slower than before, because the ledger now checks its whole chain only when SQLite
  reports a change. Open: reopening a ledger reruns every rejuvenation, and a rejuvenation evaluates every
  particle against every measurement made so far, so reopening 747 events takes 34 s, nine tenths of it in the
  106 rejuvenations. Not tried: evaluating the exact measurements through their count, sum and sum of squares,
  which would make the cost of a move independent of how many of them there are (censored measurements would
  still need a term each), and whether that keeps enough digits when the values lie far from zero.
- **The ledger's narrower check.** A change made to the database file without going through SQLite, while a
  ledger object is open, is found at the next opening or `verify()` and no longer at the next read. This matches
  what the ledger promises, but nobody has reviewed it from outside. The three SQLite counters it relies on were
  checked on SQLite 3.45.1 in WAL mode only.
- **Other machines.** Replay across maths libraries was tried with glibc's two sets of routines on one x86-64
  processor. ARM hardware, another C library and another operating system have not been tried.
- **The tolerance is a rule.** Replay accepts a recorded state within 1e-12 of what it recomputes, scaled by the
  size of the log terms. Whether that is the right width for models with many more particles, or for
  likelihoods other than the scalar Gaussian, has not been examined.
- **A rejuvenation decided by round-off.** A move is accepted or refused by a comparison. Two machines could
  disagree about one, by estimate once in 1e12 rejuvenations, and replay would then refuse the event on the
  second. Not observed; no test produces it.

## 15. Left open by Phase 1 (9 December)

Phase 1's gate study passed ([results_study32.md](results_study32.md)). Left open:

- **The compiled engine could overrun its time limit (repaired).** In the run over the whole test directory on the Phase 1
  branch, `test_xe.py::test_time_limit_integer_lists` failed, and it failed again in 3 of 3 runs on its own. On
  study 28's integer-list test task 1, `xe.c` stopped at 0.500, 0.638 and 0.500 s with a limit of 0.5 s, at
  1.344, 1.000 and 1.371 s with a limit of 1.0 s, and at 2.000 s three times with a limit of 2.0 s. The engine
  reads the clock every 1,024 executions and every 4,096 rejections, so some other step runs for up to about
  0.37 s without a check. The same test passed in the Phase 0 runs earlier that day, so whether it fails depends
  on the machine's speed. It needs study 28's task files and skips on CI. **Repaired later that day:** the value
  store's table grew by hashing every stored value again, about 138 MB at a million integer-list values, with no
  look at the clock. `xe.c` now keeps each value's hash and grows the table from it; every value lands where it
  did, and `check_engine.py` found 360 of 360 searches identical to the earlier build. On the same tasks, searches
  now stop within 0.025 s of limits of 0.5, 1 and 2 s, and `test_xe.py` passes
  ([`results/phase1/xe_time_limit.txt`](../results/phase1/xe_time_limit.txt)). Searches also get further within
  a time limit, so timed results of studies 28 to 31, made with the earlier build, may differ if rerun.
- **The rest of Phase 1**: a feature contract with consumed values, remaining budget and pairwise relations; a
  scorer of remaining program cost; cheaper scoring of selected states; guide heads per depth; a bottom-up
  interface; meet in the middle; a curriculum of certified shortest programs; strategies A to D. Each needs its
  own registered comparison.
- **Whether the state model should be on by default.** Answered by study 33 ([results](results_study33.md)): no,
  not as it is. On another group's tasks it was right more often overall (+8.6 points) but 5.1 points less often on
  2-line tasks, past the registered margin, so the default stays off. Turning it on costs about 400 s of CPU per
  seed for training, beyond the guide's 300 s.
- **Programs that fit a few examples but are wrong.** With 3 examples per task the state model found a fitting
  program far more often than the default search (67.3% against 48.6%) but 22.9% of its programs were wrong on
  fresh inputs, against 10.9%; on 2-line tasks that cost it 5.1 points. Two ways to keep the gain without the loss,
  neither tried: search short programs without the state model first (the default search was right on 89.2% of
  the 2-line tasks within 0.1 s), or choose among the programs that fit instead of taking the first. Either is a
  new method and needs its own registered study on fresh tasks, since the benchmark's tasks have now been used
  twice.
- **Training cost for small workloads.** Spread over study 32's 450 tasks per seed, training is about 1.1 s per
  task, more than a search's budget. Whether it pays depends on how many tasks share one model.
- **Hand-written against generated relations.** No test compared them; the generated ones were 2.6 points behind
  overall in study 32.
- **Per CPU second against compiled search.** Study 32 compares searches inside the Python engine. A compiled
  engine for this language's value range (Phase 2) is needed before the state model can be compared with a C
  enumerator, which study 25 found far faster per CPU second.
- **Another task source.** Study 32 used the project's own generator. Study 33 ran the package on study 24's
  benchmark tasks (see above).
