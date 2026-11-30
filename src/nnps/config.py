"""Configuration of the integrated system and the rules that switch situational parts on.

`Config` holds what the user chooses (budgets, whether a neural part is allowed, optional parts).
`Situation` describes the problem (which language, whether there is training data, whether some
operations have none). `plan(config, situation)` turns the two into the concrete choice of every
module, each with the reason and the study that supports it, so a run can always explain itself.
The defaults are exactly the core of docs/final_system.md.
"""
from dataclasses import dataclass, field, asdict


@dataclass
class Config:
    # core (docs/final_system.md, category A)
    neural_allowed: bool = False          # trees alone; True: trees & small neural net (geometric mean)
    library_actions: bool = True          # mined library pieces used as actions (study 7)
    library_features: bool = True         # up to 40 features that use a library piece (studies 5, 10)
    round0: str = "match"                 # first round by training-free matching (study 8); "blind" also possible
    practice_tasks: int = 3000            # practice tasks per round from the action distribution (study 12); 0 = off
    budget: int = 600                     # candidates per unsolved task per round (study 13)
    rounds: int = 5
    # situational (category B)
    non_neural_ensemble: bool = False     # with neural_allowed False: trees & tensor train instead of trees alone
    # a separate guide per search depth (Microsoft patent US 11,132,180; study 16): "auto" uses it where it passed
    # (per-line guide on the DeepCoder-style language, D2) and not in the loop (D1: no effect); or "off", "split",
    # "split&shared" (geometric mean with the shared guide)
    depth_guides: str = "auto"
    # optional (category C), off by default
    seq_dream: str = ""                   # practice tasks from a sequence model, e.g. "kraus8c" (study 14)
    seq_prior: str = ""                   # sequence prior multiplied into the guide, e.g. "kn4" (study 14)
    seq_lambda: float = 0.25
    # search details shared by every language
    eps: float = 0.02                     # smoothing of the guide (studies 1-3)

    def to_dict(self):
        return asdict(self)


@dataclass
class Situation:
    domain: str = "chain"                 # "chain" (list -> list language with a loop), "deepcoder", "manyops"
    has_training_data: bool = True        # False: nothing solved yet, no training tasks
    unseen_ops: int = 0                   # operations with no training data (many-operations language)
    n_ops: int = 24


@dataclass
class Plan:
    domain: str
    guide: str                            # e.g. "trees", "trees&nn", "trees&tt", "tt_drop*match", "nn_drop*match", "match"
    loop: bool                            # self-improvement loop (chain language)
    round0: str
    library_actions: bool
    library_features: bool
    practice_tasks: int
    budget: int
    rounds: int
    seq_dream: str
    seq_prior: str
    reasons: list = field(default_factory=list)
    depth_guides: str = ""
    seq_lambda: float = 0.25              # weight of the sequence prior in the guide (study 14)

    def explain(self):
        lines = [f"domain {self.domain}: guide {self.guide}" + (f", loop of {self.rounds} rounds" if self.loop else "")]
        lines += [f"  - {r}" for r in self.reasons]
        return "\n".join(lines)


def plan(cfg: Config, sit: Situation) -> Plan:
    R = []
    if sit.domain not in ("chain", "deepcoder", "manyops"):
        raise ValueError(f"unknown domain {sit.domain}")

    # no training data at all: matching only (situational, study 8). The chain language's loop always starts
    # this way (round 0 by matching) and then learns from its own solutions, so it needs no switch.
    if not sit.has_training_data and sit.domain != "chain":
        R.append("no training data: training-free matching only (study 8, Z1 passed: 69-93% against 21-51% blind; "
                 "study 11: 45.3% against 38.1% blind on the DeepCoder-style language)")
        return Plan(sit.domain, "match", False, "", False, False, 0, cfg.budget, 0, "", "", R)

    # many operations, some unseen: score operations by a description of what they do (situational, studies 6, 9)
    if sit.domain == "manyops":
        g = "nn_drop*match" if cfg.neural_allowed else "tt_drop*match"
        R.append(f"{sit.n_ops} operations, {sit.unseen_ops} without training data: description-based guide x matching "
                 f"({'neural net' if cfg.neural_allowed else 'tensor train'} with id dropout; study 9, T1 passed)")
        return Plan(sit.domain, g, False, "", False, False, 0, cfg.budget, 0, "", "", R)

    # the guide (core / situational); depth-specific guides first, since on the DeepCoder-style language they replace it
    dg = cfg.depth_guides
    if sit.domain == "deepcoder":
        dg = "split" if dg == "auto" else dg
        if dg not in ("split", "off"):
            R.append(f"depth guides '{dg}' are not built for the DeepCoder-style language: the per-line guide is used")
            dg = "split"
    else:
        dg = "" if dg in ("auto", "off") else dg
    if sit.domain == "deepcoder" and dg == "split":
        g = "lines&nn" if cfg.neural_allowed else "lines"
        R.append("per-line guide: P(function at line k) from trees on (features, k) (study 16, D2 passed: 73.0% against "
                 "70.8%)" + ("; with the network, geometric mean (75.4% against 74.4% for trees & network, level)" if cfg.neural_allowed else ""))
        if cfg.non_neural_ensemble and not cfg.neural_allowed:
            R.append("the trees & tensor-train ensemble is not built for this language; the per-line guide takes its place")
    elif cfg.neural_allowed:
        g = "trees&nn"
        R.append("neural part allowed: trees & small neural net, geometric mean (study 13 H1a passed on the scale test; "
                 "study 15 H5 +3.6 in the loop, inconclusive)")
    elif cfg.non_neural_ensemble and sit.domain != "deepcoder":
        g = "trees&tt"
        R.append("no neural part, ensemble requested: trees & tensor train (study 15 H5 +1.6, inconclusive)")
    else:
        g = "trees"
        R.append("no neural part: boosted trees on generated features (studies 4, 11; S11 passed)")
        if cfg.non_neural_ensemble:
            R.append("the trees & tensor-train ensemble is not built for the DeepCoder-style language: boosted trees alone")
    if sit.domain != "deepcoder" and dg:
        if g != "trees":
            R.append(f"depth-specific guides ({dg}) are built from trees alone and are not used with the guide {g}")
            dg = ""
        else:
            R.append(f"depth-specific guides in the loop ({dg}; study 16, D1 inconclusive: no effect)")
    if dg == "off":
        dg = ""
    if sit.domain == "deepcoder":
        R.append("DeepCoder-style language: the guide predicts which functions the program uses; best-first search over "
                 "straight-line programs (study 11)")
        return Plan(sit.domain, g, False, "", False, False, 0, cfg.budget, 0, "", "", R, dg)

    # chain language: the self-improvement loop with every core part (study 13 H2, H2c passed)
    R.append(f"the loop starts with no training data: round 0 by {cfg.round0} (study 8), then it learns from its own solutions")
    if cfg.library_actions:
        R.append("library pieces as actions (study 7, H7a passed)")
    if cfg.library_features:
        R.append("library pieces as feature transforms (studies 5, 10)")
    if cfg.practice_tasks:
        R.append(f"{cfg.practice_tasks} practice tasks per round, {cfg.budget} candidates per task (study 13, H2 and H2c passed)")
    if cfg.seq_dream:
        R.append(f"optional: practice tasks from sequence model {cfg.seq_dream} (study 14; no gain shown)")
    if cfg.seq_prior:
        R.append(f"optional: sequence prior {cfg.seq_prior} in the guide (study 14; no gain shown)")
    return Plan(sit.domain, g, True, cfg.round0, cfg.library_actions, cfg.library_features, cfg.practice_tasks,
                cfg.budget, cfg.rounds, cfg.seq_dream, cfg.seq_prior, R, dg, cfg.seq_lambda)
