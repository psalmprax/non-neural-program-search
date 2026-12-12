# AX-004 bounded representation search baseline

Deterministic breadth-first tree rewriting with structural deduplication, four fixed rules, contextual paths and replayable histories. Explicit node, state and attempted-rule limits. Node limit capped at 128 for recursive tree operations. Exhausted means a budget stopped exploration, not mathematical impossibility. Static bytecode length is a cost proxy only. Replay uses the same rewrite implementation, not an independent formal verifier. No automatic substitution into the bounded VM.

Development control: ab+ca requires commuting a product before factoring; compare 7 versus 5 instructions. Negative control: isolated variable. Tampered histories and cost rejected. No learned rules or held-out evidence.

Existing equality saturation and rule inference are strong baselines: egg (https://arxiv.org/abs/2004.03082), Ruler (https://arxiv.org/abs/2108.10436). This explicit-tree baseline is not an e-graph and makes no novelty claim. Future experiments must compare against those methods under matched budgets, including acquisition and verification costs.
