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
| Generated relations between a state's variables and the target as the input of a state model (study 21) | [BUSTLE](https://arxiv.org/abs/2007.14381) is the close relative: generated properties of an intermediate value and the output, fed to a network that ranks values in a bottom-up search. Study 21 uses the project's own generator, boosted trees, and the top-down search of study 20 |
| Relations between two variables and the target, so that the state model sees which two results can be combined (study 23) | [CrossBeam](https://arxiv.org/abs/2203.10452) (Shi, Dai, Ellis and Sutton, ICLR 2022) is the neural relative: a network chooses which already computed values to combine next in a bottom-up search, and it is trained on its own searches. Study 23 keeps the top-down search and gives boosted trees 40 fixed-size relations of a pair of variables and the target instead |
| A plain bottom-up enumerator that keeps each value once, as the baseline of study 25, and an exhaustive search that certifies the length a task needs | The standard enumerative search for programming by example. [BUSTLE](https://arxiv.org/abs/2007.14381) and [CrossBeam](https://arxiv.org/abs/2203.10452) (rows above) add learning to bottom-up search. What study 25 adds is only the measurement for this project: per CPU second the plain search in C beats the learned search in Python by far, per executed line it loses by far. Study 26 then puts a value scorer inside that search, as BUSTLE does with a neural model; here it is 64 boosted trees, and it pays on tasks the plain search has not finished. Study 27 makes the scorer's relations from the language (the target passed through each one-argument function and compared with the value), close to BUSTLE's property signatures. Study 28 tries the same in three vocabularies, strings among them (BUSTLE's own domain), and finds it pays per CPU second on strings and integer lists, not on bit-vectors |
| Looking up the partner a new list would need, with functions that undo each other (study 23) | Inverse semantics. [FlashMeta](https://www.microsoft.com/en-us/research/publication/flashmeta-framework-inductive-program-synthesis/) (Polozov and Gulwani, OOPSLA 2015) propagates the examples of an expression to its parts through witness functions the language designer writes. [Duet](https://doi.org/10.1145/3434335) (Lee, POPL 2021) enumerates small expressions bottom-up and joins them by top-down propagation. Study 23's version finds its three inverse rules by trying pairs of functions on random lists and uses them for one step only |
| A public test set for the DeepCoder-style language (study 24) | [ExeDec](https://arxiv.org/abs/2307.13883) (Shi, Hong, Deng, Yin, Zaheer and Sutton, ICLR 2024) trains Transformers on a DeepCoder language with the same 38 functions and publishes six test sets of 1,000 tasks, five of which hold out part of its training distribution. Study 24 uses those tasks as written by another group's generator; its numbers there are not comparable with the paper's (other measure, other budget, trained elsewhere) |
| Building features from a domain's own vocabulary, then selecting a few | [Deep Feature Synthesis](https://people.csail.mit.edu/kalyan/dsm/index.html) (Kanter and Veeramachaneni, 2015) for relational data. [Bonet, Francès and Geffner, AAAI 2019](https://ojs.aaai.org/index.php/AAAI/article/view/4120) for planning. |
| A tensor train as a learner over feature interactions (study 2) | [Exponential Machines](https://arxiv.org/abs/1605.03795) (Novikov, Trofimov and Oseledets, 2016). The alternating convex training used here differs from their Riemannian optimisation. |
| Averaged one-dependence estimators (study 2) | Webb, Boughton and Wang (2005) |
| Scoring operations from a description of their behaviour, including operations never seen in training (studies 6 and 8) | Attribute-based zero-shot classification: classes described by attributes, so unseen classes can be recognised (Lampert, Nickisch and Harmeling, CVPR 2009). In synthesis, Atlas samples operators' input-output behaviour to learn abstract transformers ([Wang, Dillig and Singh, CAV 2018](https://www.cs.utexas.edu/~isil/cav18-atlas.pdf)). The training-free matching of study 8 was not found in program synthesis; the search was not exhaustive. |
| The learned library as actions in a self-improvement loop (study 7) | DreamCoder and the Exploration-Compression algorithm, above |
| "Quantum-inspired" tensor networks in machine learning | A [2026 review](https://arxiv.org/abs/2604.14287) covers the field. As stand-alone learners they have mostly not beaten neural nets ([2022 assessment](https://arxiv.org/abs/2209.09098)). The commercial use is compressing language models ([CompactifAI](https://arxiv.org/abs/2401.14109)), not replacing them. |

## Second search, 26 November: OpenAI, IEEE and unconventional approaches

| Work | What it does | Use here |
|---|---|---|
| OpenAI's 719 mathematics manuscripts (October 2026, repository openai/math) | Claimed solutions to open problems, many formalised in Lean; three were withdrawn the day after release | Not a method for this system. Lean proof search is program search with an exact checker, so it is a possible large-scale domain. The withdrawals support re-executing every solution. |
| [Formal mathematics statement curriculum learning](https://arxiv.org/abs/2202.01344) (Polu et al., OpenAI, 2022) | Expert iteration: proof search interleaved with learning beats search alone at the same compute; varied-difficulty statements give a curriculum | The same loop as studies 5, 7 and 10. Lesson for T3: practice material should span difficulty up to the target. |
| [Asymmetric self-play](https://arxiv.org/abs/2101.04882) (OpenAI, 2021) | One agent proposes goals the other cannot yet reach; a curriculum emerges | Tried in study 12 on the development pool (arm ALLf): practice tasks the current guide cannot solve kept first. Same end as random practice tasks (941) at 2.8 times the executions; not run on test pools. |
| [Evolution strategies](https://arxiv.org/abs/1703.03864) (Salimans et al., OpenAI, 2017) | Derivative-free hill-climbing on parameters, competitive with reinforcement learning | Could train the tensor train without gradients. Not yet tried. |
| Tsetlin machine (Granmo, 2018; IEEE Access 2021) | Rules in propositional logic learned by finite-state automata, no floating point | Written for this project in C (`src/tsetlin.c`, `src/tsetlin.py`) and tested in study 11: 55.7% of test tasks against 70.8% for boosted trees and 38.1% blind. |
| [Lexicase selection](https://web.cs.umass.edu/publication/docs/2015/UM-CS-PhD-2015-005.pdf) (Helmuth and Spector, IEEE Trans. Evol. Comp. 2015) | Genetic-programming parent selection on test cases one at a time, in random order | An evolutionary search to compare with best-first search. Not yet tried. |
| [Learning from failures / Popper](https://arxiv.org/abs/2005.02259) (Cropper and Morel, 2021) | Each failed hypothesis becomes a constraint that prunes its generalisations or specialisations | Constraints from the system's own failed candidates, for T2 and T3. Not yet tried. |

## Patent search, 26 November (US and European records)

A keyword search of public patent records (Google Patents, Justia, USPTO, EPO), not a full
professional search; applications are usually unpublished for about 18 months after filing. Not
legal advice.

| Patent or application | Holder | What it covers | Use here |
|---|---|---|---|
| [US 10,795,645 B2](https://patents.google.com/patent/US10795645) (granted October 2020) | Microsoft | A neural network conditioned on encoded input-output examples generates a program tree by expanding a partial tree | None new; this system's guides are not neural |
| [US 11,132,180](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11132180) / [US 2019/0212989](https://patents.justia.com/patent/20190212989) | Microsoft | Neural-guided deductive search: a score model chosen by the level of each branching decision in the search tree | Depth-specific guides (open questions, section 8) |
| [US 10,671,353 B2](https://patents.google.com/patent/US10671353) | Microsoft | Programming by example with disjunctive programs | Conditional programs (section 8) |
| [EP 3 646 250 A1](https://data.epo.org/publication-server/rest/v1.2/patents/EP3646250NWA1/document.html) | GTN Ltd, London | Tensor network machine learning system (claims not seen) | Little |
| [US 12,699,921](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12699921) | not checked | Matrix product states and operators in place of neural-network weights | Compression only |
| [Multiverse Computing applications](https://patents.justia.com/assignee/multiverse-computing-sl) | Multiverse Computing | Tensor-network factorisation of network weights, MPS training, MPO hidden layers | Compression only |
| Literal Labs (3 filings, per CB Insights) | Literal Labs | Circuits | Only for Tsetlin hardware |

No patents turned up for FunSearch/AlphaEvolve, BUSTLE or DreamCoder-style library learning; they
appear as papers. That does not show none exist.

## Quantum-inspired sequence models (study 14)

| Work | What it does | Use here |
|---|---|---|
| [Expressiveness and learning of hidden quantum Markov models](https://proceedings.mlr.press/v108/adhikary20a.html) (Adhikary et al., AISTATS 2020) | HQMMs are a subclass of observable operator models without negative probabilities; learning by constrained gradient descent on the Stiefel manifold | The Kraus models of study 14 (QR parametrisation; Cayley retraction tried) |
| [Expressive power of tensor-network factorizations](https://arxiv.org/abs/1907.03741) (Glasser et al., NeurIPS 2019) | Complex tensors can give arbitrarily large parameter reductions for some distributions | Q1, complex against real |
| [Unsupervised generative modeling using MPS](https://link.aps.org/doi/10.1103/PhysRevX.8.031012) (Han et al., PRX 2018) | MPS Born machine trained with DMRG-like two-site sweeps and adaptive bond dimensions | The MPS of study 14 (Q5) |
| [Language modeling using tensor trains](https://arxiv.org/abs/2405.04590) (Su et al., 2024); [entanglement-enhanced tensor trains](https://aclanthology.org/2025.rocling-main.27/) (Reyes and Chen, 2025) | Tensor-train language models; second-order and multiplicative RNNs are special cases | Context for the proposal's language-modelling claims |

## Long-context prediction without hidden layers (study 18)

| Work | What it does | Use here |
|---|---|---|
| [PAQ and the Large Text Compression Benchmark](https://mattmahoney.net/dc/text.html) (Mahoney, since 2006) | Context mixing: many count-based models predict the next bit, a logistic mixer combines them. On the benchmark page (read 27 November 2026) the eight best entries on 1 GB of Wikipedia text are all marked as Transformer-based; cmix v21 (context mixing) needs 14.62 MB for the first 100 MB, nncp v3.2 (Transformer) 14.92 MB, paq8px 15.85 MB, lpaq9m 17.96 MB, ppmd 21.39 MB, xz 24.70 MB, gzip 36.45 MB | The design of `ctxmix.c` (closest to lpaq: orders, word model, match model, one mixer, a final correction table). New here only in how it is used: trained once, frozen, with local tables that restart per document, and training that predicts each document before adding it |
| [Gated Linear Networks](https://arxiv.org/abs/1910.01526) (Veness et al., AAAI 2021); [Online learning with gated linear networks](https://arxiv.org/abs/1712.01897) (2017) | Describe PAQ-style mixing as backpropagation-free neural networks trained by online convex optimisation, with weights selected by side information | Why the mixer is labelled honestly: one logistic regression with selected weights, called a single-layer network in that literature |
| [Infini-gram](https://arxiv.org/abs/2401.17377) (Liu et al., 2024) | n-grams of unbounded length through suffix arrays over trillions of tokens; 47% next-token accuracy, and it lowers the perplexity of neural language models when combined with them | Evidence that looking up long contexts complements neural models and does not replace them; the match models are the small version |
| [PCCoder](https://arxiv.org/abs/1809.04682) (Zohar and Wolf, NeurIPS 2018) | A network that predicts the next statement from the current program state; at length 8 it solves 90.0% where a reimplemented DeepCoder solves 11.2% | The fix proposed for the drop from 86% (three lines) to 41% (five lines) measured in study 18. Study 20 built a non-neural relative: not a next-statement policy but a model of the state a line produced, as a cost on that state's children. On 4- and 5-line tasks 69.1% solved against 37.6%. Lengths 6-8, where PCCoder reports its gains, are untested here |
| [Write, Execute, Assess: Program Synthesis with a REPL](https://arxiv.org/abs/1906.04604) (Ellis, Nye, Pu, Sosa, Tenenbaum and Solar-Lezama, NeurIPS 2019) | Partial programs are executed during the search; one network proposes the next piece of code and a second, a value function, judges the prospects of what has been written so far. Domains: text editing and graphics programs | The neural form of study 20's state model. Study 20 uses boosted trees on hand-written relations between state and target, trains them on the search's own traces instead of by reinforcement learning, and has no learned policy over states |
| [Dynamic evaluation of neural sequence models](https://proceedings.mlr.press/v80/krause18a.html) (Krause, Kahembwe, Murray and Renals, ICML 2018); the neural cache (Grave, Joulin and Usunier, ICLR 2017) | A neural model that keeps adapting to the text it is reading, by gradient steps or by a cache of recent outputs | The neural counterpart of the local tables and match models; the recurrent net of study 18 did not have it |

## Published numbers on enwik8 (for study 19)

| Work | Number used |
|---|---|
| [Large Text Compression Benchmark](https://mattmahoney.net/dc/text.html) (Mahoney; page read 27 November 2026) | Compressed size of enwik8: gzip 36,445,248 bytes, xz 24,703,772, ppmd J1 21,388,296, lpaq9m 17,964,751, paq8px_v206fix1 15,849,084, nncp v3.2 14,915,298, cmix v21 14,623,723. The data page gives the size and checksums of the file |
| [An analysis of neural language modeling at multiple scales](https://arxiv.org/abs/1803.08240) (Merity, Keskar and Socher, 2018) | The standard split: first 90M, 5M and 5M bytes for training, validation and test |
| [Dynamic evaluation of Transformer language models](https://arxiv.org/abs/1904.08378) (Krause et al., 2019), table 1 | Test bits per character: multiplicative LSTM 1.24 (1.08 with dynamic evaluation), AWD-LSTM 1.23, Transformer-XL with 277M weights 0.993 (0.940 with dynamic evaluation) |
| [Mogrifier LSTM](https://arxiv.org/abs/1909.01792) (Melis, Kočiský and Blunsom, ICLR 2020), table 2 | A 4-layer LSTM with 96M weights: 1.155, and 1.020 with dynamic evaluation; Transformer-XL with 12 layers 1.06 |
| [Compressive Transformers](https://arxiv.org/abs/1911.05507) (Rae et al., ICLR 2020) | 0.97 |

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
