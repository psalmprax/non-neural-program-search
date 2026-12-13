"""Matched decoder comparisons and retrospective blocked prediction checks."""
from pathlib import Path
import json
from time import monotonic_ns
from tempfile import TemporaryDirectory

from operator_challenges import suite
from operator_baselines import compile_tables, lookup_dense
from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x.blocked_prediction import evaluate, replay as replay_blocked
from scientia_x.operator_learning import OperatorLibrary, load
from scientia_x.self_improvement import _cpu
from scientia_x.witness_data import load as measurements


def _elapsed(start):
    return dict(cpu_us=_cpu()-start[0],wall_us=(monotonic_ns()-start[1])//1000)


def _clock():
    return _cpu(),monotonic_ns()


def operator_trial():
    demos,audit=suite(42137)
    budget=DiscoveryBudget(max_queries=0,cpu_seconds=5,memory_bytes=4*1024**3,max_seconds=10)
    with TemporaryDirectory() as tmp:
        start=_clock()
        library=OperatorLibrary()
        for demo in demos:
            library=library.learn(demo,budget=budget)
        path=Path(tmp)/"library.json"
        library=load(path,library.save(path))
        setup=_elapsed(start)
        # One matched out-of-table task for the lowest-degree learned map.
        coeff=min(library.coefficients,key=len)
        def table(name,points,shift=0):
            return DiscoveryProblem(name,("x","z"),
                tuple(dict(x=x,z=z) for x,z in points),
                tuple(sum(c*(1200+3*x+5*z)**i for i,c in enumerate(coeff))+shift for x,z in points))
        points=[(x,z) for x in range(1,7) for z in range(1,6)]
        train=table("outside-prefix",points[:18])
        test=Evidence(table("outside-prefix-test",points[18:]))
        from scientia_x.self_improvement import Task
        audit=tuple(audit)+(("beyond",Task(train,test)),)
        arms={}
        for mode in ("legacy","bracket"):
            start=_clock()
            outcomes=[]
            for kind,task in audit:
                result=discover(task.training,budget,task.evidence,strategy="operator",
                                options={**library.options(),"decoder":mode})
                if result.certificate and not replay(task.training,task.evidence,result.certificate,result.digest):
                    raise RuntimeError("decoder replay failed")
                outcomes.append(dict(kind=kind,status=result.status,work=dict(result.trace)["operator_work"]))
            arms[mode]=dict(rows=outcomes,work=sum(r["work"] for r in outcomes),**_elapsed(start))
        # Prefix lookup is intentionally limited, and the original challenge
        # has already established its matched in-range advantage.
        tables=compile_tables(demos)
        prefix=lookup_dense(train,test.holdout.train_x,tables)
        assert prefix is None
        assert [r["status"] for r in arms["legacy"]["rows"]]==[r["status"] for r in arms["bracket"]["rows"]]
        assert arms["bracket"]["rows"][-1]["status"]=="VALIDATED"
        return dict(setup=setup,arms=arms,prefix_beyond="NO_FIT",
                    amortization="shared verified setup; no claim of net savings against lookup")


def blocked_trial(directory):
    data=measurements(directory)
    report={}
    for key in ("sample1","sample3_scaled"):
        rows=data[key]
        n=len(rows)
        ix=set(range(n//6,n//3))|set(range(2*n//3,5*n//6))
        train=tuple(r for i,r in enumerate(rows) if i not in ix)
        test=tuple(r for i,r in enumerate(rows) if i in ix)
        result=evaluate(train,test)
        assert replay_blocked(train,test,result,result["digest"])
        report[key]=dict(selected=result["frozen"]["selected"],scored=result["scored"],
                         selected_mae=result["selected_mae"],mae=result["prediction_mae"],
                         structure=result["structure"]["status"],cost=result["cost"])
    return report


if __name__=="__main__":
    print(json.dumps(dict(operator=operator_trial(),blocked=blocked_trial(
        Path(__file__).resolve().parents[1]/"data"/"rdte_iv")),sort_keys=True,allow_nan=False))
