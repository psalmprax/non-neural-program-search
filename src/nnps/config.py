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
    # state-aware search (studies 20-22; Phase 1 of docs/implementation_and_validation_spec.md): a second model scores
    # the state a partial program has reached next to the target, trained on the search's own traces.
    #   "off"        the guide alone (studies 11-16): the package's search before Phase 1. The default: on another
    #                group's tasks the hand model lost 5.1 points on 2-line tasks (study 33, registered rule failed)
    #   "hand"       study 20's relations, written by hand for the DeepCoder-style language
    #   "generated"  relations the system selects itself from a generic pool (study 22: target side only, compiled)
    state_model: str = "off"
    state_weight: float = 4.0             # cost scale of the state model (study 20)
    state_trace_tasks: int = 750          # trace tasks per program length, 2 to 5 lines (study 20)
    state_trace_budget: int = 10000       # candidates per trace task (study 20)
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
    state_model: str = ""                 # "", "hand" or "generated": see Config.state_model
    engine: dict = field(default_factory=dict)   # LineSearchEngine settings; empty: the search of studies 11-16
    state_weight: float = 4.0
    state_trace_tasks: int = 0
    state_trace_budget: int = 0

    def explain(self):
        lines = [f"domain {self.domain}: guide {self.guide}" + (f", loop of {self.rounds} rounds" if self.loop else "")]
        lines += [f"  - {r}" for r in self.reasons]
        return "\n".join(lines)


STATE_MODELS = ("off", "hand", "generated")


def _state_search(cfg: Config, R: list, domain: str, has_training_data: bool) -> dict:
    """The state-aware part of a plan: the fields it sets on Plan, with the reasons appended to R."""
    if cfg.state_model == "off":
        return {}
    if domain != "deepcoder":
        R.append(f"state model '{cfg.state_model}' requested: it is built for the DeepCoder-style language only "
                 f"(studies 20-22) and is not used for {domain}")
        return {}
    if not has_training_data:
        R.append(f"state model '{cfg.state_model}' requested: it learns from solved training tasks, and there are none")
        return {}
    if not (isinstance(cfg.state_weight, (int, float)) and cfg.state_weight > 0):
        raise ValueError("state_weight must be a positive number")
    for name in ("state_trace_tasks", "state_trace_budget"):
        value = getattr(cfg, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive whole number")
    if cfg.state_model == "hand":
        R.append("state model on the relations written by hand for this language, trained on the search's own traces "
                 "(study 20: D1 passed, 37.6% -> 69.1% of 4- and 5-line tasks within 10,000 candidates; D2 passed at "
                 "equal CPU time, 37.9% -> 63.2%; the same system on the twelve test seeds of studies 20 to 23: 64.8% to 69.1%; study 32, through this package at 1 s of CPU per task: 77.0% right against 57.2%, Q1 passed; study 33, on "
                 "another group's tasks with 3 examples each: 51.9% against 43.4%, but 5.1 points behind on 2-line "
                 "tasks, Q1 failed)")
    else:
        R.append("state model on relations the system selects itself from a generic pool (graded, target side only, "
                 "compiled; study 22: F3 passed, 57.2% against 35.4% without a state model at equal CPU time; "
                 "4.4 points behind the hand-written relations, F1 inconclusive; study 32, through this package at 1 s "
                 "of CPU per task: 74.4% right against 57.2%, Q2 passed)")
    R.append("engine: a state is the set of its variables, and the last line may only produce the output's type (study 20)")
    return {"state_model": cfg.state_model, "engine": {"dedup": "set", "last_type": True},
            "state_weight": float(cfg.state_weight), "state_trace_tasks": cfg.state_trace_tasks,
            "state_trace_budget": cfg.state_trace_budget}


def plan(cfg: Config, sit: Situation) -> Plan:
    R = []
    if sit.domain not in ("chain", "deepcoder", "manyops"):
        raise ValueError(f"unknown domain {sit.domain}")
    if cfg.state_model not in STATE_MODELS:
        raise ValueError(f"state_model must be one of {STATE_MODELS}")

    # no training data at all: matching only (situational, study 8). The chain language's loop always starts
    # this way (round 0 by matching) and then learns from its own solutions, so it needs no switch.
    if not sit.has_training_data and sit.domain != "chain":
        R.append("no training data: training-free matching only (study 8, Z1 passed: 69-93% against 21-51% blind; "
                 "study 11: 45.3% against 38.1% blind on the DeepCoder-style language)")
        _state_search(cfg, R, sit.domain, False)
        return Plan(sit.domain, "match", False, "", False, False, 0, cfg.budget, 0, "", "", R)

    # many operations, some unseen: score operations by a description of what they do (situational, studies 6, 9)
    if sit.domain == "manyops":
        g = "nn_drop*match" if cfg.neural_allowed else "tt_drop*match"
        R.append(f"{sit.n_ops} operations, {sit.unseen_ops} without training data: description-based guide x matching "
                 f"({'neural net' if cfg.neural_allowed else 'tensor train'} with id dropout; study 9, T1 passed)")
        _state_search(cfg, R, sit.domain, True)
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
        state = _state_search(cfg, R, sit.domain, True)
        if state and g not in ("lines", "lines&nn"):
            R.append(f"the state model was studied with the per-line guide only; here it is used with the guide {g}")
        return Plan(sit.domain, g, False, "", False, False, 0, cfg.budget, 0, "", "", R, dg, **state)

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
    _state_search(cfg, R, sit.domain, True)
    return Plan(sit.domain, g, True, cfg.round0, cfg.library_actions, cfg.library_features, cfg.practice_tasks,
                cfg.budget, cfg.rounds, cfg.seq_dream, cfg.seq_prior, R, dg, cfg.seq_lambda)
