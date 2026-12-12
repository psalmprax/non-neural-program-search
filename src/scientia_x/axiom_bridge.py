"""AXIOM-X checked integer predictions -> SCIENTIA-X Bayesian experiment archive.

The trust boundary is explicit: native arithmetic is a predictor, user-supplied
measurements are evidence, and no posterior represents independent verification.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
import math
import os
import subprocess
from typing import Callable, Mapping, Protocol, Sequence

def _plain(value):
    if isinstance(value, Mapping):
        return {key: _plain(part) for key, part in value.items()}
    if isinstance(value, (tuple,list)):
        return [_plain(part) for part in value]
    return value

from .core import EvidenceLedger, Experiment, ExperimentScore, Hypothesis, HypothesisArchive, PosteriorSnapshot

_MAX_EXACT_FLOAT_INTEGER = 2 ** 52


def _integer(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not -(2 ** 63) <= value < 2 ** 63:
        raise ValueError("coefficients and inputs must be signed 64-bit integers")
    return value


def _positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a positive finite number")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a positive finite number")
    return number


@dataclass(frozen=True)
class PolynomialCandidate:
    hypothesis_id: str
    a: int
    b: int
    c: int
    prior: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.hypothesis_id, str) or not self.hypothesis_id.strip():
            raise ValueError("hypothesis_id must be nonempty")
        for value in (self.a, self.b, self.c):
            _integer(value)
        _positive(self.prior, "prior")


class Predictor(Protocol):
    def predict(self, candidate: PolynomialCandidate, x: int) -> int: ...


class NativePolynomialPredictor:
    """Invoke only the explicitly supplied native binary, without a shell."""

    def __init__(self, executable: str | os.PathLike[str], *, timeout: float = 3.0):
        self.executable = os.fspath(executable)
        if not self.executable:
            raise ValueError("executable is required")
        self.timeout = _positive(timeout, "timeout")

    def predict(self, candidate: PolynomialCandidate, x: int) -> int:
        _integer(x)
        try:
            completed = subprocess.run(
                [self.executable, str(candidate.a), str(candidate.b), str(candidate.c), str(x)],
                capture_output=True, text=True, timeout=self.timeout, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError("native predictor unavailable or timed out") from exc
        if completed.returncode != 0 or len(completed.stdout) > 40:
            raise RuntimeError("native predictor failed closed")
        value = completed.stdout.strip()
        if not value or value != str(int(value)):
            raise RuntimeError("invalid native predictor response")
        return _integer(int(value))


@dataclass(frozen=True)
class SelectedExperiment:
    x: int
    noise_sigma: float
    thresholds: tuple[float, ...]
    predictions: Mapping[str, int]
    experiment: Experiment
    score: ExperimentScore


@dataclass(frozen=True)
class PlanningResult:
    status: str
    selected: SelectedExperiment | None = None
    reason: str = ""


class AxiomScientiaSession:
    """No candidate generation, scientific promotion, or implicit external execution."""

    def __init__(self, candidates: Sequence[PolynomialCandidate], predictor: Predictor, *,
                 ledger: EvidenceLedger | None = None):
        if not 2 <= len(candidates) <= 256:
            raise ValueError("requires 2..256 competing candidates")
        if len({c.hypothesis_id for c in candidates}) != len(candidates):
            raise ValueError("duplicate hypothesis_id")
        self.candidates = tuple(sorted(candidates, key=lambda c: c.hypothesis_id))
        self.predictor = predictor
        self.archive = HypothesisArchive((
            Hypothesis(c.hypothesis_id, f"{c.a}*x^2+{c.b}*x+{c.c}", c.prior,
                       {"engine": "axiom_x.checked_i64", "coefficients": [c.a, c.b, c.c]})
            for c in self.candidates
        ), ledger=ledger)

    @property
    def posterior(self) -> Mapping[str, float]:
        return self.archive.posterior

    def _seen_inputs(self) -> set[int]:
        return {
            event.payload["details"]["x"]
            for event in self.archive.ledger.events
            if event.event_type == HypothesisArchive.OBSERVATION_EVENT
            and "x" in event.payload.get("details", {})
        }

    def _build(self, x: int, cost: float, sigma: float) -> tuple[Experiment, tuple[float, ...], dict[str, int]] | None:
        _integer(x)
        cost = _positive(cost, "experiment cost")
        sigma = _positive(sigma, "measurement sigma")
        predictions = {c.hypothesis_id: _integer(self.predictor.predict(c, x))
                       for c in self.candidates}
        # A floating noise model must not silently round distinct integer predictions together.
        if any(abs(y) > _MAX_EXACT_FLOAT_INTEGER for y in predictions.values()):
            raise ArithmeticError("prediction exceeds float-safe modelling range")
        outcomes = sorted(set(predictions.values()))
        if len(outcomes) < 2:
            return None
        thresholds = tuple((left + right) / 2 for left, right in zip(outcomes, outcomes[1:]))
        if len(set(thresholds)) != len(thresholds):
            raise ArithmeticError("non-distinct measurement thresholds")
        likelihoods: dict[str, dict[str, float]] = {}
        for hid, value in predictions.items():
            cdf = [0.5 * math.erfc((value - t) / (sigma * math.sqrt(2.0))) for t in thresholds]
            intervals = [cdf[0], *(b-a for a,b in zip(cdf,cdf[1:])), 1.0-cdf[-1]]
            # Explicit contamination floor: an outlying report never silently deletes a hypothesis.
            floored = [max(1e-12, probability) for probability in intervals]
            norm = math.fsum(floored)
            likelihoods[hid] = {f"bin:{j}": p/norm for j,p in enumerate(floored)}
        experiment = Experiment(
            experiment_id=f"axiom-x:x={x}:sigma={sigma:.17g}:cost={cost:.17g}",
            description=f"Observe output at x={x}; Gaussian sigma={sigma:g}",
            cost=cost, likelihoods=likelihoods,
            metadata={"engine": "axiom_x.checked_i64", "x": x,
                      "predictions": predictions, "thresholds": list(thresholds),
                      "noise_sigma": sigma, "contamination_floor": 1e-12},
        )
        return experiment, thresholds, predictions

    def plan(self, inputs: Sequence[tuple[int, float]], *, sigma: float,
             max_cost: float | None = None) -> PlanningResult:
        if len(inputs) > 256:
            return PlanningResult("BUDGET", reason="input limit")
        if max_cost is not None:
            _positive(max_cost, "max_cost")
        _positive(sigma, "sigma")
        seen = self._seen_inputs()
        options: dict[str, tuple[int, Experiment, tuple[float, ...], dict[str,int]]] = {}
        used: set[int] = set()
        for x,cost in inputs:
            _integer(x)
            if x in used:
                return PlanningResult("INVALID_INPUT", reason="duplicate input")
            used.add(x)
            if x in seen:
                continue
            try:
                built = self._build(x, cost, sigma)
            except (ArithmeticError, RuntimeError, OverflowError, ValueError) as exc:
                return PlanningResult("UNRESOLVED_PREDICTION", reason=str(exc))
            if built is not None:
                experiment, thresholds, predictions = built
                options[experiment.experiment_id] = (x,experiment,thresholds,predictions)
        if not options:
            return PlanningResult("NO_DISTINCTION")
        chosen = self.archive.select_next_experiment(
            [item[1] for item in options.values()], max_cost=max_cost)
        if chosen is None:
            return PlanningResult("NO_AFFORDABLE_INFORMATIVE_EXPERIMENT")
        x, experiment, thresholds, predictions = options[chosen.experiment_id]
        return PlanningResult("SELECTED",
            SelectedExperiment(x, sigma, thresholds, predictions, experiment, chosen))

    def plan_adaptive(self, inputs: Sequence[tuple[int,float]], *, sigma: float,
                      total_budget: float, max_search_nodes: int = 20000,
                      max_depth: int | None = None) -> dict:
        """Reuse SCIENTIA-X exact finite-budget policy search (no execution)."""
        if len(inputs)>20:
            return {"status":"UNRESOLVED_SEARCH_BUDGET","reason":"experiment bank cap"}
        if isinstance(total_budget,bool) or not isinstance(total_budget,(int,float)) or not math.isfinite(total_budget) or total_budget<0:
            raise ValueError("total_budget must be finite and nonnegative")
        seen=self._seen_inputs()
        used=set()
        bank=[]
        for x,cost in inputs:
            _integer(x)
            if x in used:
                return {"status":"INVALID_INPUT","reason":"duplicate input"}
            used.add(x)
            if x in seen:
                continue
            try:
                built=self._build(x,cost,sigma)
            except (ArithmeticError,RuntimeError,OverflowError,ValueError) as exc:
                return {"status":"UNRESOLVED_PREDICTION","reason":str(exc)}
            if built is not None:
                bank.append(built[0])
        return self.archive.plan_adaptive_experiments(bank,total_budget=total_budget,
                        max_search_nodes=max_search_nodes,max_depth=max_depth)

    def observe(self, selection: SelectedExperiment, measurement: float, *,
                observation_id: str, source: str) -> PosteriorSnapshot:
        if not isinstance(selection, SelectedExperiment):
            raise TypeError("selection must be a SelectedExperiment")
        if selection.x in self._seen_inputs():
            raise ValueError("input has already been observed")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source provenance is required")
        if isinstance(measurement, bool) or not isinstance(measurement,(int,float)):
            raise ValueError("measurement must be finite")
        value = float(measurement)
        if not math.isfinite(value):
            raise ValueError("measurement must be finite")
        # Bind the complete likelihood table and discretisation to the ledger.
        model = selection.experiment.metadata
        if (model.get("x") != selection.x
                or model.get("noise_sigma") != selection.noise_sigma
                or list(model.get("thresholds", ())) != list(selection.thresholds)
                or dict(model.get("predictions", {})) != dict(selection.predictions)):
            raise ValueError("selected experiment metadata was modified")
        if not any(
            event.event_type == HypothesisArchive.SELECTION_EVENT
            and _plain(event.payload["experiment"]) == selection.experiment.to_dict()
            for event in self.archive.ledger.events
        ):
            raise ValueError("selected likelihood model does not match the recorded plan")
        # A saturated extreme outlier is not informative about which supplied
        # model is true: record suspected misspecification without conditioning.
        if min(abs(value - predicted) for predicted in selection.predictions.values()) > 8 * selection.noise_sigma:
            self.archive.ledger.append("axiom_x.out_of_model_support",{
                "observation_id":observation_id,"experiment_id":selection.experiment.experiment_id,
                "x":selection.x,"measurement":value,"source":source,
                "noise_sigma":selection.noise_sigma,"status":"UNRESOLVED_MODEL_MISSPECIFICATION",
            })
            raise ValueError("measurement outside all model predictions; posterior not updated")
        outcome = f"bin:{bisect_right(selection.thresholds,value)}"
        return self.archive.observe(selection.experiment, outcome, observation_id=observation_id,
            details={"x":selection.x,"measurement":value,"source":source,
                     "model_sigma":selection.noise_sigma,"outcome_bin":outcome,
                     "status":"UNVERIFIED_EXTERNAL_EVIDENCE"})

    def execute(self, selection: SelectedExperiment, executor: Callable[[int], float], *,
                observation_id: str, source: str) -> PosteriorSnapshot:
        """Caller-injected trusted simulation/instrument adapter; no arbitrary shell."""
        if not callable(executor):
            raise TypeError("executor must be callable")
        if selection.x in self._seen_inputs():
            raise ValueError("input already observed")
        try:
            value = executor(selection.x)
        except Exception as exc:
            self.archive.ledger.append("axiom_x.experiment_execution_failed",{
                "observation_id":observation_id,"experiment_id":selection.experiment.experiment_id,
                "x":selection.x,"source":source,"error_type":type(exc).__name__,
                "status":"EXECUTION_FAILED_NO_MEASUREMENT",
            })
            raise
        return self.observe(selection, value, observation_id=observation_id, source=source)
