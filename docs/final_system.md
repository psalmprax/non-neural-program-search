# What goes into the final system

Every component tested in studies 1-20, in one of five categories (as of 28 November 2026). A component counts as tested
only through a pre-registered comparison on fresh seeds or pools; "hybrid" says whether it was also
tested combined with the best other component, and with what result.

- **A. Core**: always on in the final system.
- **B. Situational**: on when its situation applies (many or new operations, no training data).
- **C. Optional**: worked in part, but showed no gain for the system as a whole; kept as an option.
- **D. Rejected**: failed its test, or lost to a simpler alternative.
- **E. Not tested**: ideas from the reviews, papers and patents that remain open.

## The final system in one paragraph

Best-first program search with the interpreter carrying each candidate's state, duplicate states
pruned and every solution re-executed. Guide: boosted trees on features the system generates from
its own language, combined with a small neural net where one is allowed (geometric mean of their
predictions). Self-improvement loop: matching (no training) for the first round, then mined library
pieces used as actions, practice tasks sampled from the system's own action distribution, and 600
candidates per unsolved task per round. For languages with many or unseen operations, operations are
scored by a description of what they do (tensor train with id dropout x matching). For predicting
On the
DeepCoder-style language a second model reads the state each executed line produced next to the
target and makes the children of unpromising states more expensive (study 20; its relations are
hand-written for that language). For predicting
long symbol streams that repeat themselves inside a document (program text, logs), a context mixer:
count tables, counts kept inside the current document, match models and one logistic regression.

## Where each part lives

The core and situational parts are integrated in `src/nnps/` (one `Config`, and `plan()` choosing
every module for the situation with its reason). Defaults are the core below; the optional parts are
off unless switched on (`seq_dream`, `seq_prior`). `python3 -m nnps.regress` checks that the package
reproduces the studies' stored results exactly.
One core part is not in the package yet: the state model of study 20 (`distsearch.py`).

| Part | In the package |
|---|---|
| Search, interpreter state, re-execution, generated features, library as actions and features, matching round 0, practice tasks, 600 candidates | `nnps/chain.py`, on by default |
| Trees; trees & neural net; trees & tensor train; per-line guide (DeepCoder-style language) | `nnps/chain.py` and `nnps/domains.py`, chosen by `neural_allowed` / `non_neural_ensemble` / `depth_guides` |
| Description-based guide x matching for unseen operations; matching alone without data | `nnps/domains.py`, chosen by the situation |
| Optional sequence models (Kraus, 4-gram, ensembles) | `seqmodels.py`, reached through `Config.seq_dream` / `seq_prior` |
| Long-context predictor for symbol streams (context mixer; side contexts for composite tokens; recurrent net if a neural part is allowed) | `nnps/sequence.py` (`System.sequence_model`, `python3 -m nnps seq`), on top of `ctxmix.c`, `tokctx.py`, `gru_char.py` |
| State model for the DeepCoder-style language (study 20) | `distsearch.py`, `treeval.c`, `run20.py`; not yet in `nnps` |
| Rejected parts | only in the study scripts |

## A. Core

| Component | Study | Evidence | Hybrid tested |
|---|---|---|---|
| Best-first search with the interpreter carrying the state; duplicate-state pruning; every solution re-executed | 1-3 | Lifts every learner (study 2); look-ahead through the interpreter is the largest single gain per candidate checked (study 3) | n/a |
| Features generated as small programs in the system's own language, selected by mutual information | 4, 5 | Level with hand-written features (study 4, nothing failed); the loop on its own features beats hand-written ones, +18 to +38 of 1,000, all 15 pools (study 5, passed) | n/a |
| Boosted trees as the guide | 2, 4, 11 | Level with the neural net (studies 2, 4); on the DeepCoder-style language +2.2 points against DeepCoder's network (S11 passed) | Yes: with the neural net (below) |
| Trees & neural net ensemble guide | 13, 15 | Scale test: 74.4% against 70.8% for trees alone (+3.7, +2.0 to +5.3; H1a passed). Inside the loop: 965.4 against 961.8, +8, 0, -2, +13, -1 (H5 inconclusive), so it is the default guide where a neural part is allowed, with trees alone as the fallback | This is the hybrid |
| The library as feature programs (up to 40 features that use a library piece) | 5, 10 | Faster compounding early (study 5, passed), but random 2-3 step compositions give most of it and end level. It is part of the winning loop (studies 10-15) and was never removed from it, so its own share there is unmeasured | Yes: in the combined loop (studies 10, 13) |
| Per-line guide on the DeepCoder-style language (function at line k) | 16 | 73.0% against 70.8% for presence trees (+2.2, +0.9 to +3.7; D2 passed); with the network 75.4%, level with trees & network (+1.0). Default there in `nnps` | Yes: with presence trees (worse) and with the network (best) |
| State model in the search of the DeepCoder-style language: boosted trees on relations between the state a line produced and the target, trained on the search's own traces; its cost is added to a state's children only | 20 | 900 fresh tasks of 4 and 5 lines: 69.1% solved within 10,000 candidates against 37.6% for the best guide alone (+31.6, +28.4 to +34.8; D1 passed); at equal CPU time 63.2% against 37.9% (D2 passed); trained on programs of at most 3 lines 65.2% (D3 passed); right on 20 fresh inputs 60.4% against 33.2% (D5 passed). **The relations are hand-written for this language**, and the model is not yet wired into `nnps` | Yes: with per-line trees and with per-line trees & network, no difference (69.1% both; D4 passed) |
| Search engine fixes: a state is the set of its variables (the same lines in another order count once); only functions of the output's type on the last line | 20 | +1.9 points over 1,350 tasks (+1.2 to +2.6). Pointed out by an outside review ([check](review_check.md)) | n/a |
| Mined library pieces used as actions | 7 | +32 (tensor train) and +23 (trees) at the end of the loop on tasks with recurring structure, all five pools (H7a passed); slightly harmful without recurring structure | Yes: in the all-parts loop (study 13, passed) |
| Matching (no training) for round 0 | 8 | 2.7 times as many tasks solved in round 0; head start +32 averaged over rounds (Z2 inconclusive) | Yes: in the all-parts loop (study 13, passed) |
| Practice tasks from the system's own action distribution, with 600 candidates per task per round | 12, 13 | All parts together end at 961.8 of 1,000, above every other loop in all five pools (H2 passed) and +19.0 above the same compute spent on search alone (H2c passed) | This is the hybrid |

## B. Situational

| Component | When | Evidence | Hybrid tested |
|---|---|---|---|
| Description-based guide: tensor train with id dropout x matching | Many operations, some unseen in training | 82.9% trained / 79.3% unseen at 200 operations, level with the neural net with descriptions (T1 passed) | This is the hybrid (study 9) |
| Neural net with descriptions | Same, when a neural part is allowed | 78.3% on unseen operations, best single guide there (study 6) | Yes (study 9): level with the hybrid |
| Matching with no training at all | No training data yet | 69-93% against 21-51% blind at 24-200 operations (Z1 passed) | Yes: as round 0 of the loop (core) |
| Non-neural guide only (trees, or trees & tensor train) | When no neural net may be used | Trees alone are level with the network (S11); trees & tensor train inside the loop 963.4 against 961.8, +3, +2, 0, +5, -2 (H5 inconclusive) | Yes: H5 |

| Context mixer for streams of text that repeat themselves inside a document (count tables for the last 0-10 symbols, words and lines; local tables; match models; one logistic regression) | Predicting program text, logs and similar streams | Unseen program text: 1.083 bits per character against 1.625 for the best Kneser-Ney n-gram and 1.605 for a small recurrent net; 80.0% of next characters right against 69.4% (study 18, L1-L3 passed). On prose (enwik8, study 19) it is a sound classical compressor and no more: 18.71 MB, 12.5% smaller than ppmd (C1 passed), 4.1% larger than lpaq9m (C2 failed); 1.444 bits per character frozen against 1.24 for a 46M-weight recurrent net (L1, L2 failed) | Yes: its parts were removed one at a time (the local tables and match models carry it); as a fraud feature with boosted trees (C) |
| Training the mixer on each document before adding it to the tables; Adagrad step | Whenever the mixer is frozen for use on new documents | 0.08 bits on validation for the first; the step size matters about as much (1.226 at the first setting, 1.158 with Adagrad) (study 18) | Part of the mixer |
| Small recurrent net for token streams | Streams of composite tokens, when a neural part is allowed | Payment tokens: 2.780 bits against 2.864 for the mixer and 2.823 with side contexts (study 18, L2 and L4a failed for the mixer) | Yes: against the mixer with side contexts |

## C. Optional

| Component | Study | Evidence | Hybrid tested |
|---|---|---|---|
| Tensor train guide | 2, 6, 7, 9 | Ties the neural net when trained (study 2, study 6); trees beat it inside the loop (study 7, failed) | Yes: with matching (B), with trees (H5) |
| Complex numbers in quantum-inspired models | 14 | Help only at the smallest state size (+0.075 bits at D=4); no difference at D=8 (Q1 failed) | n/a |
| Mixed states (two or four operators per symbol) | 14, 15 | Better than pure states (+0.063 bits) | Yes: with the 4-gram (below) |
| 4-gram & Kraus (4 operators, D=12) sequence model | 15 | Predicts held-out programs better than the 4-gram alone (+0.054 bits, +0.039 to +0.069; H6a passed): the one quantum-inspired result that beats its classical baseline. As a practice-task sampler it does not help the loop (H6c failed, below) | This is the hybrid |
| Readable rules from the system's search on real payment data | 17 | Three rules, F1 0.725 against 0.891 for boosted trees (R1 failed) and 0.736 for a depth-3 tree (R1b failed); use when every decision must be readable | n/a |
| Purified-state surprise score of a customer's payment history | 17 | Beats the 4-gram and HMM without labels (S1, S2 passed); as a feature for boosted trees +0.016 F1, exploratory | Yes: with boosted trees (exploratory gain), with rules (no change) |
| Side contexts for composite tokens (which categories recently in any order, last minority category and how long ago, position in the stream) | 18 | +0.041 bits for the mixer on payment tokens (L4b passed), half of its gap to the recurrent net | Yes: this is a hybrid of hand-made views and the mixer |
| The mixer's surprise as a feature for boosted trees | 18 | F1 0.904 (plain mixer, +0.013, passed) or 0.895 (with side contexts, +0.004, inconclusive) against 0.891; the purified state gave 0.907 (exploratory). As a fraud score alone it does not beat the purified state (F1 not confirmed) | Yes: with boosted trees |
| The mixer as a real compressor (arithmetic coder; decoded output identical) | 19 | 100 MB of Wikipedia text in 18.71 MB, 721 s, 4.4 GB; between ppmd and lpaq9m on the public list | n/a |
| Weights per tree node in the mixer; numeric inputs to the mixer | 18 | Program text 1.083 to 1.061 bits (exploratory, after the test); payment tokens 0.005 bits | Part of the mixer |
| Practice tasks sampled from the complex Kraus model | 14 | +1.0 against study 13's loop (Q3 inconclusive, ahead in 3 of 5) | Yes: with the 4-gram, -2.0 (H6c failed) |

## D. Rejected

| Component | Study | Why |
|---|---|---|
| Born-machine tensor network in chain form as the guide | 1 | Captured 86% / 45% of the neural gain; pass mark 90% |
| Backward search (one design: a single policy for forward and backward moves); SMT solver | 3 | Did not help. The backward result holds for that design only ([review check](review_check.md)) |
| Passing a state's cost on to all its descendants | 2, 20 | Loses the state model's gain: 36.3% against 63.7% of 4-5-line tasks on the development seed (no model: 34.7%). The steps-to-go heuristic of study 2 was built this way |
| A second round of traces collected under the state model | 20 | 62.7% against 65.3% on the development seed |
| Library as actions with blind search | 7 | -77 tasks of 1,000 |
| Per-operation trees for unseen operations | 6, 8 | 52.9% against 75.4% for description-based scoring |
| Matching on generated features instead of hand-written ones | 9 | 2.8 points short (T2 failed); best variant 2.2 short on development |
| Trees x matching inside the loop | 10 | 893 against 905 on development |
| Practice tasks chosen at the frontier (asymmetric self-play style) | 12 | Same end (941) at 2.8 times the executions |
| Tsetlin machine | 11, 13 | 15 points behind trees; adds nothing to trees in an ensemble (H1b passed only through the trees) |
| Standalone quantum-inspired sequence models (Kraus, purified states, spectral automaton) | 14, 15 | All behind the Kneser-Ney 4-gram (Q2, H6b failed); the stop rule fires |
| MPS trained by DMRG sweeps | 14 | 0.213 bits worse than Kraus at ten times the parameters (Q5 failed) |
| Bigram warm start for Kraus models | 15 | No gain on development (3.42 / 3.34 against 3.32 bits) |
| Separate guides per depth band inside the loop | 16 | No effect: 961.8 against 961.8 (D1 inconclusive); the guide already sees the depth |
| Context mixer on payment tokens in place of a recurrent net | 18 | 0.084 bits behind a 64-unit recurrent net (L2 failed); long context adds 0.010 bits there (two thirds of the bits are amounts nothing predicts) |
| Habit contexts per category, joint side contexts, a binary code that decides the main category first, position as a context | 18 | Each under 0.005 bits on validation |
| 4-gram sampler for practice tasks; 4-gram prior in the guide | 14 | -3.4 and -0.2 against study 13 (Q3, Q4 failed) |
| Practice tasks sampled from the 4-gram & Kraus ensemble | 15 | -2.0 against study 13 (0, -9, -4, +6, -3; H6c failed) |

## E. Not tested

| Idea | Source | Note |
|---|---|---|
| A guide that sees the intermediate results at every step, for longer programs (PCCoder-style) | Study 18 diagnosis | 86% solved at three lines, 41% at five: the largest gap in the core system |
| Side contexts found by the system's own search instead of by hand | Study 18 | The feature search of study 4 applied to contexts, scored by validation bits |
| Closing the 4% to lpaq9m on enwik8 (bit-history states, two correction stages, tuning on the file) | Study 19 | Engineering; changes no conclusion |
| The mixer as a sequence prior over longer programs | Study 18 | Programs here are at most seven tokens; nothing to gain yet |
| Conditional programs (if/else over a learned predicate) | Microsoft patent US 10,671,353 | Needed for fraud rules and data cleaning |
| Longer programs and published-scale baselines on the DeepCoder-style language | Study 11 | Scale beyond 5 lines |
| Rules with exceptions (decision lists: IF ... AND NOT ...) | Study 17 | Rules can only add cases; exceptions are what the trees use |
| Confirm the purified-state surprise feature on fresh data | Study 17 | Exploratory +0.016 F1 for boosted trees on BankSim |
| A second real dataset (sensor time series, or intrusion logs) | Study 17 | BankSim is simulated from real data, not raw bank data |
| Bottom-up search (BUSTLE-style); constraints from failed candidates (Popper-style) | Prior work | Routes for T2 |
| Evolution strategies; lexicase-selection genetic programming | OpenAI, IEEE | Alternatives to gradient training and best-first search |
| Compression-based library learning (DreamCoder/Stitch); self-tuning loop | Prior work | Alternatives for the library and the loop |
| Rust port of the hot path | Open questions section 1 | Engineering |
| Neural or language-model proposer with this system as searcher and verifier | Open questions section 8 | Hybrid with a neural proposer |
| Equation and text corpora for the quantum-inspired models; MERA, tree networks, DisCoCat | Study 14 | Belong to MMLM (APEDP-X), not this repository |
| Conditioning on any position | Third tensor-network design | Only useful with search from both ends |
