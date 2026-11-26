# Prior work

Has anyone built this already? In full, nobody that a literature search on 25 November 2026 found.
In parts, yes: every piece that worked here was published before. The search was not exhaustive.

## The whole design: search for programs, a learned guide, a library that grows, repeat

- [DreamCoder](https://arxiv.org/abs/2006.08381) (Ellis et al., PLDI 2021) is the closest. It learns
  a library of reusable program parts and a search guide, and the two improve each other in a loop.
  Its guide is a neural network.
- The [Exploration-Compression algorithm](https://ijcai.org/proceedings/2013/196) (Dechter, Malmaud,
  Adams and Tenenbaum, IJCAI 2013) runs the same loop with a stochastic grammar as the guide and no
  neural network. The non-neural version of the loop is therefore from 2013.
- Older: Schmidhuber's [Optimal Ordered Problem Solver](https://arxiv.org/abs/cs/0207097) (2002), a
  program searcher that reuses its earlier solutions to speed up later searches, and Lenat's
  [EURISKO](https://en.wikipedia.org/wiki/Eurisko) (1983), built from heuristics that rewrite its
  own heuristics.
- Today most self-improvement research runs on language models, for example the
  [Darwin Gödel Machine](https://arxiv.org/abs/2505.22954) (ICLR 2026). Groups working on other
  routes include [OpenCog Hyperon](https://arxiv.org/abs/2310.18318), a symbolic-plus-neural
  framework with self-modifying code, and VERSES with [AXIOM](https://arxiv.org/abs/2505.24784),
  which learns games without gradient-based training. None has shown anything near
  superintelligence.

## The parts

| Part of this project | Earlier work |
|---|---|
| A non-neural guide fed by features of the examples | [Menon et al., ICML 2013](https://proceedings.mlr.press/v28/menon13.html): a library of about 100 "clues" and a log-linear grammar. [Euphony, PLDI 2018](https://www.cis.upenn.edu/~alur/PLDI18.pdf): a learned probabilistic higher-order grammar. |
| Showing the guide the interpreter's intermediate results (studies 2 to 5) | [Execution-guided synthesis](https://iclr.cc/virtual/2019/poster/760) (Chen, Liu and Song, ICLR 2019) |
| Letting the system generate its own features as small programs in its own language (study 4) | [Property signatures](https://arxiv.org/abs/2002.09030) (Odena and Sutton, ICLR 2020): random properties are generated, pruned and fed to a neural net. [BUSTLE](https://arxiv.org/abs/2007.14381) (ICLR 2021) applies them to intermediate values during search. |
| Building features from a domain's own vocabulary, then selecting a few | [Deep Feature Synthesis](https://people.csail.mit.edu/kalyan/dsm/index.html) (Kanter and Veeramachaneni, 2015) for relational data. [Bonet, Francès and Geffner, AAAI 2019](https://ojs.aaai.org/index.php/AAAI/article/view/4120) for planning. |
| A tensor train as a learner over feature interactions (study 2) | [Exponential Machines](https://arxiv.org/abs/1605.03795) (Novikov, Trofimov and Oseledets, 2016). The alternating convex training used here differs from their Riemannian optimisation. |
| Averaged one-dependence estimators (study 2) | Webb, Boughton and Wang (2005) |
| Scoring operations from a description of their behaviour, including operations never seen in training (studies 6 and 8) | Attribute-based zero-shot classification: classes described by attributes, so unseen classes can be recognised (Lampert, Nickisch and Harmeling, CVPR 2009). In synthesis, Atlas samples operators' input-output behaviour to learn abstract transformers ([Wang, Dillig and Singh, CAV 2018](https://www.cs.utexas.edu/~isil/cav18-atlas.pdf)). The training-free matching of study 8 was not found in program synthesis; the search was not exhaustive. |
| The learned library as actions in a self-improvement loop (study 7) | DreamCoder and the Exploration-Compression algorithm, above |
| "Quantum-inspired" tensor networks in machine learning | A [2026 review](https://arxiv.org/abs/2604.14287) covers the field. As stand-alone learners they have mostly not beaten neural nets ([2022 assessment](https://arxiv.org/abs/2209.09098)). The commercial use is compressing language models ([CompactifAI](https://arxiv.org/abs/2401.14109)), not replacing them. |

## What the search did not find

- A tensor network used as the guide for program search. Only the reverse turned up:
  [program synthesis used to design tensor networks](https://arxiv.org/abs/2502.02711).
- A like-for-like test of non-neural against neural guides under one search procedure, with paired
  tests and criteria fixed in advance. Papers usually compare whole systems.

## How study 4 differs from property signatures

Study 4 is closest to property signatures. What differs here:

- features compare the current state with the target at every step of a forward search;
- selection is by mutual information and tree gain;
- the consumer is boosted trees, not a neural network;
- the result is tested task by task against hand-written features and against a raw-number network.

## What this means for the project

Its value is the controlled measurements and the negative results, not a new principle.
