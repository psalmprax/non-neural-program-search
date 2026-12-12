"""Public development benchmark; not a blind or resource-isolated evaluation."""
from dataclasses import dataclass
import hashlib
import json
import math
import time
from .axiom_baselines import interpolate,evaluate
from .axiom_regression import fit

@dataclass(frozen=True)
class Task:
    name: str
    degree: int
    training: tuple
    evaluation: tuple

def run(task, method):
    if not 0<=task.degree<=8 or not 1<=len(task.training)<=4096 or not 1<=len(task.evaluation)<=4096:
        raise ValueError("invalid task bounds")
    if {x for x,y in task.training}&{x for x,y in task.evaluation}:
        raise ValueError("training/evaluation overlap")
    if any(not math.isfinite(x) or not math.isfinite(y) or max(abs(x),abs(y))>1e12 for x,y in task.training+task.evaluation):
        raise ValueError("invalid data")
    start=time.perf_counter_ns()
    cpu=time.process_time_ns()
    predictor=None
    status="ABSTAIN"
    try:
        if method=="exact":
            if all(type(x) is int and type(y) is int for x,y in task.training):
                result=interpolate(task.training,degree=task.degree)
                status=result.status
                if result.coefficients is not None:
                    predictor=lambda x:evaluate(result.coefficients,x)
        elif method=="qr":
            model=fit(task.training,task.degree)
            predictor=model.predict
            status="FITTED"
        else:
            raise ValueError("unknown method")
    except (ArithmeticError,ValueError) as exc:
        status="ERROR:"+type(exc).__name__
    fit_wall=time.perf_counter_ns()-start
    fit_cpu=time.process_time_ns()-cpu
    start=time.perf_counter_ns()
    cpu=time.process_time_ns()
    errors=[]
    if predictor is not None:
        try:
            errors=[float(predictor(x))-y for x,y in task.evaluation]
            if not all(math.isfinite(e) and abs(e)<1e150 for e in errors):
                raise ArithmeticError("invalid prediction")
        except (ArithmeticError,ValueError):
            errors=[]
            status="PREDICTION_ERROR"
    return {"task":task.name,"method":method,"status":status,
            "task_sha256":hashlib.sha256(json.dumps([task.name,task.degree,task.training,task.evaluation],allow_nan=False).encode()).hexdigest(),
            "training_count":len(task.training),"evaluation_count":len(task.evaluation),
            "fit_wall_ns":fit_wall,"fit_cpu_ns":fit_cpu,
            "evaluation_wall_ns":time.perf_counter_ns()-start,"evaluation_cpu_ns":time.process_time_ns()-cpu,
            "rmse":math.sqrt(math.fsum(e*e for e in errors)/len(errors)) if errors else None,
            "mae":math.fsum(abs(e) for e in errors)/len(errors) if errors else None,
            "peak_rss":None,"acquisition_cost":None,"blind":False}

def fixtures():
    for name,degree,f in (("affine",1,lambda x:2*x+1),("quadratic",2,lambda x:x*x+x),("nested",4,lambda x:x**4+2*x**3+2*x*x+x)):
        yield Task(name,degree,tuple((x,f(x)) for x in range(-4,5)),tuple((x,f(x)) for x in (5,6,7)))
        yield Task(name+"-noisy",degree,tuple((x,f(x)+.1*(-1)**x) for x in range(-4,5)),tuple((x,f(x)) for x in (5,6,7)))
    yield Task("insufficient",2,((0,0),(1,2)),((2,6),))
    yield Task("contradictory",2,((0,0),(0,1),(1,2),(2,6)),((3,12),))

if __name__=="__main__":
    print(json.dumps([run(t,m) for t in fixtures() for m in ("exact","qr")],allow_nan=False,indent=2))
