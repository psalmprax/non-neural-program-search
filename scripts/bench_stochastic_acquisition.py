"""Synthetic model-conformance experiment, not physical runtime calibration."""
from fractions import Fraction
from functools import lru_cache
import json
import random
from scientia_x.stochastic_acquisition import Model, plan, PROXY, ARMS

SEED=153204
EPISODES=4000
JOBS=3
PENALTY=15
ROWS=((1,((2,True,7),(4,True,2),(3,False,1)),((12,True,8),(4,True,1),(3,False,1)),((1,'a',9),(1,'b',1))),
      (1,((12,True,8),(4,True,1),(3,False,1)),((2,True,7),(4,True,2),(3,False,1)),((1,'a',1),(1,'b',9))))


def benchmark():
    model=Model(ROWS,failure_penalty=PENALTY)
    @lru_cache(None)
    def policy(b,n,k):
        r=plan(model,jobs=n,proxies=k,belief=b)
        assert r['status']=='OPTIMAL_DECLARED_STOCHASTIC_MODEL'
        return r['action']
    arms={}
    for k in (0,1):
        # Same independently drawn scenario sequence across policies; each arm
        # uses its own outcome RNG stream, not results from the planner.
        scenario_rng=random.Random(SEED)
        outcome_rng=random.Random(SEED+k+1)
        costs=failures=probes=0
        for _ in range(EPISODES):
            i=scenario_rng.choices(range(len(ROWS)),weights=[r[0] for r in ROWS])[0]
            b=model.prior; n=JOBS; left=k
            while n:
                a=policy(b,n,left); j=(*ARMS,PROXY).index(a)
                raw=ROWS[i][j+1]
                cost,label,_=outcome_rng.choices(raw,weights=[v[2] for v in raw])[0]
                costs+=cost
                if a==PROXY:
                    left-=1; probes+=1
                else:
                    n-=1; failures+=not label; costs+=PENALTY*(not label)
                c=model.condition(b,a,(cost,label))
                assert c['status']=='CONDITIONED'; b=c['belief']
        expected=plan(model,jobs=JOBS,proxies=k)
        arms[str(k)]=dict(total_loss=costs,total_failures=failures,proxy_calls=probes,
                          mean_loss=costs/EPISODES,expected_loss=expected['expected_loss'],
                          expected_failures=expected['expected_failures'],first_action=expected['action'])
    return dict(protocol='015C3B-synthetic-model-conformance',seed=SEED,episodes=EPISODES,jobs=JOBS,
                penalty=PENALTY,arms=arms)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
