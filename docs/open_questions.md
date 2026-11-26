# Open questions

What has not been tested, in rough order of how much it could change the picture.

## 1. Scale beyond languages designed for this project

Every result is on two small languages written for the project, with programs of at most seven
steps. Proposed next step: rebuild the head-to-head comparison on the DeepCoder language, the
standard benchmark language for this kind of search, with longer programs.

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

**In progress (study 9 onward, development seed results so far)**

- **T1, close the neural gap at 200 operations.** Hybrid guide: tensor train trained with id dropout,
  multiplied by training-free matching (power 0.25). Development seed: 82.7% / 82.0% (all trained /
  unseen operations) against 80.3% / 81.3% for the neural net with descriptions; a neural net given
  the same hybrid treatment reaches 84.3% / 81.7%. Fresh-seed check running.
- **T2, nothing hand-written in the guide.** Matching on generated features (programs over the 24
  primitives plus a generic kit with an exact-difference template): 69.0% against 70.0% for matching
  on hand-written features (development seed, unseen operations). Fresh-seed check running.
- **T3, a better loop.** Built features + library as actions + library feature programs +
  generated-feature matching in round 0. Development pool: 905 at the end against 910 for the best
  earlier loop (study 5); the matching start lifts round 1 to 797 against 758, but the curves meet
  by round 3.

**Decisive tests**

1. **Scale.** A standard benchmark language (DeepCoder-style) with longer programs, where brute-force
   search stops being competitive. Pass mark to beat: the non-neural guide stays level with a neural
   guide at a fraction of the cost.
2. **One real dataset.** Rule synthesis on transaction data (fraud rules) or time-series
   classification with a signal-operation vocabulary (section 7), against a neural baseline and
   ROCKET.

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
