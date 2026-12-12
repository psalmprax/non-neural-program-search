"""Non-quantised Gaussian AXIOM-X predictions using SCIENTIA-X continuous inference.

This is a fixed-parameter likelihood *development* adapter, not an instrument
calibration system, claim verifier, or replacement for out-of-model checks.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Mapping, Sequence

from .axiom_bridge import PolynomialCandidate, Predictor, _integer, _positive
from .core import EvidenceLedger
from .axiom_calibration import Calibration
from .continuous import (
    ContinuousExperiment, ContinuousInferenceArchive,
    CorrelatedGaussianParameterBelief, score_continuous_experiments,
    ContinuousExperimentScore, ContinuousPosteriorSnapshot, IntervalCensoredMeasurement,
)


@dataclass(frozen=True)
class ContinuousSelection:
    experiment_id: str
    x: int
    score: ContinuousExperimentScore


class ContinuousAxiomSession:
    """Fixed Gaussian noise, exact continuous observations and persistent replay."""
    def __init__(self, candidates: Sequence[PolynomialCandidate], predictor: Predictor,
                 inputs: Sequence[tuple[int,float]], *, sigma: float,
                 ledger: EvidenceLedger | None = None, calibration: Calibration | None = None):
        if not 2 <= len(candidates) <= 256:
            raise ValueError("requires 2..256 competing candidates")
        if not 1 <= len(inputs) <= 64:
            raise ValueError("requires 1..64 experiment inputs")
        self.candidates=tuple(sorted(candidates,key=lambda c:c.hypothesis_id))
        if len({c.hypothesis_id for c in self.candidates})!=len(self.candidates):
            raise ValueError("duplicate hypothesis_id")
        self.sigma=_positive(sigma,"sigma")
        self.calibration=calibration
        prior={c.hypothesis_id:c.prior for c in self.candidates}
        self.inputs:dict[str,int]={}
        bank=[]
        for x,cost in inputs:
            _integer(x)
            _positive(cost,"cost")
            key=f"axiom-x-continuous:x={x}"
            if key in self.inputs:
                raise ValueError("duplicate input")
            self.inputs[key]=x
            beliefs={}
            for c in self.candidates:
                prediction=_integer(predictor.predict(c,x))
                if abs(prediction)>2**52:
                    raise ArithmeticError("prediction exceeds float-safe modelling range")
                point=(float(prediction),math.log(self.sigma))
                # Two identical support particles represent a deterministic
                # parameter belief. This intentionally omits parameter uncertainty.
                beliefs[c.hypothesis_id]=CorrelatedGaussianParameterBelief(
                    particles=(point,point) if calibration is None else tuple((float(prediction),math.log(v)) for v in calibration.sigmas),
                    weights=(0.5,0.5) if calibration is None else calibration.weights)
            bank.append(ContinuousExperiment(
                experiment_id=key,description=f"Checked AXIOM-X prediction x={x}",
                cost=cost,likelihood_beliefs=beliefs))
        self.archive=ContinuousInferenceArchive(prior,bank,ledger=ledger)

    @property
    def posterior(self)->Mapping[str,float]:
        return self.archive.posterior

    def _seen(self)->set[str]:
        return {event.payload["experiment_id"] for event in self.archive.ledger.events
                if event.event_type==ContinuousInferenceArchive.OBSERVATION_EVENT}

    def plan(self, *, draws:int=200,seed:int=20261212,
             max_cost:float|None=None)->ContinuousSelection|None:
        if max_cost is not None:
            _positive(max_cost,"max_cost")
        available=[e for key,e in self.archive.experiments.items()
                   if key not in self._seen() and (max_cost is None or e.cost<=max_cost)]
        if not available:
            return None
        scores=score_continuous_experiments(self.posterior,available,draws=draws,seed=seed)
        if not scores or scores[0].mc_lower_90_eig_bits<=1e-12:
            return None
        score=scores[0]
        return ContinuousSelection(score.experiment_id,self.inputs[score.experiment_id],score)

    def observe(self,choice:ContinuousSelection,measurement:float,*,
                observation_id:str,source:str)->ContinuousPosteriorSnapshot:
        if not isinstance(choice,ContinuousSelection) or choice.experiment_id not in self.inputs:
            raise ValueError("invalid experiment")
        if self.inputs[choice.experiment_id]!=choice.x or choice.experiment_id in self._seen():
            raise ValueError("unrecognised or repeated experiment")
        if not isinstance(source,str) or not source.strip() or "|" in source:
            raise ValueError("source identifier must be nonempty and contain no |")
        if not isinstance(observation_id,str) or not observation_id.strip() or "|" in observation_id:
            raise ValueError("observation identifier must be nonempty and contain no |")
        if not isinstance(measurement,IntervalCensoredMeasurement) and (isinstance(measurement,bool) or not isinstance(measurement,(int,float)) or not math.isfinite(measurement)):
            raise ValueError("measurement must be finite")
        # The source label is embedded in the observation ID so it participates
        # in the continuous archive's canonical hash-chained observation record.
        return self.archive.observe(choice.experiment_id,measurement,
            observation_id=f"{source}|{observation_id}")
