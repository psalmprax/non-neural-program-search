# Project log

How the project got from its opening question to five studies, and what each step settled.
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
| Tensor network as the intuition that proposes the next step | Study 1: the first design (a Born-machine chain) failed. Study 2: a redesigned tensor train tied the neural net. It was not carried into studies 3 to 5, where boosted trees did the same job more cheaply. |
| Hypervector memory | Tested in study 2 as a hypervector classifier and as an associative memory: 90.9% / 82.3% and 98.0% / 89.0% solved, against 98.4% / 92.2% for boosted trees. It works and was not the best. |
| A program library that grows | Study 2: mined sequences used as extra actions, without a learned guide, hurt (414 against 527 solved). Study 5: the same library used as feature programs gives the loop a head start. As actions with a learned guide: not tested. |
| Gated self-rewriting | Not built. What exists is narrower: each round the loop rebuilds its own features, trees and library from its own solutions. It does not rewrite its own code. |

## The five studies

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

## What the project supports, and what it does not

- **Supported at toy scale:** a search-based learner with no neural network can match a neural one
  on these tasks, can build its own features, and can improve itself in a loop from its own
  solutions.
- **Not supported:** anything about superintelligence, about quantum-like speed, or about scale. All
  languages here were designed for the project, programs are at most seven steps, and at this scale
  blind search run to completion is itself only about 10 to 20 times slower than the learned search.
- **Not new:** each component that worked was published before. See [prior work](prior_work.md).

## Where to go next

See [open questions](open_questions.md).
