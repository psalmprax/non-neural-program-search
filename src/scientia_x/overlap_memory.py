"""Partial-panel memory. Reuse verified row evaluations across changing inputs."""
from collections import OrderedDict
import numpy as np
from .row_memory import RowMemory
from .witness_search import _inputs, Receipt, verify, search
from .witness_kernel import first_failure
from .proposers import evaluate_expression


class OverlapMemory:
    def __init__(self, limit=2**20, history=512, threshold=3):
        if type(history) is not int or not 1<=history<=8192 or type(threshold) is not int or not 2<=threshold<=1000:
            raise ValueError('invalid history parameters')
        self.rows=RowMemory(limit)
        self.history=history
        self.threshold=threshold
        self.seen=OrderedDict()

    def solve(self, problem, *, plan='numpy'):
        space,x,y,digest=_inputs(problem)
        keys=self.rows._keys(problem)
        live=self.rows._data
        # The current row's recurrence counts depend only on inputs, never the label.
        for key,row in dict(zip(keys,problem.train_x)).items():
            if key in live:
                live.move_to_end(key)
                continue
            count=self.seen.pop(key,0)+1
            if count>=self.threshold and len(space.trees)*8<=self.rows.limit:
                value=np.fromiter((evaluate_expression(t,row) for t in space.trees),
                                  dtype=np.int64,count=len(space.trees)).tobytes()
                while self.rows.bytes+len(value)>self.rows.limit:
                    self.rows.bytes-=len(live.popitem(last=False)[1])
                live[key]=value
                self.rows.bytes+=len(value)
            else:
                self.seen[key]=min(count,self.threshold)
            while len(self.seen)>self.history:
                self.seen.popitem(last=False)
        cached={i:np.frombuffer(live[key],dtype=np.int64)==y[i]
                for i,key in enumerate(keys) if key in live}
        if not cached:
            r=search(problem,plan=plan,fuse=True).receipt
            return r,verify(problem,r),dict(cached=0,rows=len(keys),scalar_checks=r.checks)
        order=sorted(cached,key=lambda i:(int(cached[i].sum()),i))
        order.extend(i for i in range(len(keys)) if i not in cached)
        actual=first_failure(space.words,x[order],y[order],plan)
        # Compare packed first-failure against an independent scalar walk.
        ids=np.arange(len(space.trees))
        expected=np.zeros(len(ids),dtype=np.uint16)
        checks=scalar=0
        used=[]
        for step,i in enumerate(order,1):
            if not len(ids):
                break
            used.append(i)
            checks+=len(ids)
            if i in cached:
                mask=cached[i][ids]
            else:
                scalar+=len(ids)
                mask=np.array([evaluate_expression(space.trees[j],problem.train_x[i])==problem.train_y[i]
                               for j in ids],dtype=bool)
            expected[ids[~mask]]=step
            ids=ids[mask]
        if not np.array_equal(actual,expected):
            raise ArithmeticError('partial row replay disagrees')
        claims=np.array([-1]+order,dtype=np.int64)[actual]
        r=Receipt(digest,tuple(used),tuple(claims.tolist()),checks,True)
        return r,tuple(space.trees[i] for i in ids),dict(cached=len(cached),rows=len(keys),scalar_checks=scalar)
