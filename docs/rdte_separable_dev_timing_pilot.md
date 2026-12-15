# Development-only separable DAG timing pilot

This is **one constructed public development fixture**, not held-out or production evidence. The example receipt below was measured at `2ef27c523d91d61f0c713190d28d40e759eb0f0b`; reruns need not reproduce timings. Five paired observations are too few to establish a general break-even estimate. No holdout data were opened.

Run in an isolated checkout of that revision from the repository root, using the project's supported Python version. Copy the following runner to a temporary file and invoke `PYTHONPATH="$PWD/src:$PWD/scripts" python /path/to/runner.py` without `-O`. Both timing metrics use nanoseconds and remain separate. The same rational interpreter evaluates both programs, with the same 81 points and 648 evaluations per batch. A warm-up is excluded; acquisition and measurement order alternate across pairs. Acquisition includes independent proof replay and interpreter preparation. Verification or missing/nonpositive telemetry aborts instead of yielding a crossover estimate. Receipt digests are checked for consistency within a run. Timer values reflect the host and interpreter; arithmetic cost is recorded separately, never used as time.

```python
from fractions import Fraction as F
from itertools import product
from time import process_time_ns as cpu,perf_counter_ns as wall
import json
import bench_rdte_acquisition as b
from rdte_amortization_dev import report
if not __debug__:
 raise RuntimeError('Exact checks require running without -O')
def prepare(dag):
 ops=[]
 for op,*v in dag['instructions']:
  if op=='const': v=[F(v[0])]
  ops.append((op,v))
 end=dag['output']
 def evaluate(xs):
  out=[]
  for op,v in ops:
   if op=='const': z=v[0]
   elif op=='var': z=xs[v[0]]
   elif op=='add': z=out[v[0]]+out[v[1]]
   elif op=='mul': z=out[v[0]]*out[v[1]]
   elif op=='neg': z=-out[v[0]]
   else: raise ValueError(op)
   out.append(z)
  return out[end]
 return evaluate
name,d,terms=next(row for row in b.cases() if row[0]=='separable')
claim=b.node('claim',dict(dimension=d,left=terms,right=[]))
grid=tuple(product(tuple(F(v,3) for v in range(-4,5)),repeat=d))
batch=grid*8
def oracle(xs):
 return sum((F(c)*xs[0]**e[0]*xs[1]**e[1] for e,c in terms),F(0))
truth=tuple(map(oracle,grid))
def measure(fn):
 w,c=wall(),cpu()
 ret=fn()
 return ret,cpu()-c,wall()-w
run={'portfolio':lambda:b.acquire(b.current,claim,b.MAX_OPS),'expanded_cse':lambda:b.expanded_cse(claim,b.MAX_OPS)}
samples={a:[] for a in run}
receipts={}
for i in range(-1,5):
 for a in (list(run) if i%2==0 else list(reversed(run))):
  def acquire_prepare():
   ans=run[a]()
   b.validate(ans,b.MAX_OPS)
   assert ans['status'] in b.SOLVED
   slot=ans['programs'][1]
   assert b.current.verify(slot['program'],ans['original']['residual'],dimension=d,expected_pin=slot['pin'])['status']=='EXACT_PROOF'
   return ans,prepare(slot['program'])
  (ans,eval_),ac,aw=measure(acquire_prepare)
  if min(ac,aw)<=0: raise RuntimeError('Missing acquisition timing')
  pin=b.receipt_digest(ans)
  if a in receipts: assert receipts[a]==pin
  receipts[a]=pin
  assert tuple(map(eval_,grid))==truth
  result,ec,ew=measure(lambda:tuple(map(eval_,batch)))
  assert result==truth*8
  if min(ec,ew)<=0: raise RuntimeError('Missing evaluation timing')
  if i>=0: samples[a].append(dict(acquisition_cpu_ns=ac,acquisition_wall_ns=aw,batch_cpu_ns=ec,batch_wall_ns=ew,batch_size=len(batch),program_pin=ans['programs'][1]['pin'],exact_status=ans['status'],arithmetic_cost=ans['costs'][1]))
print(json.dumps(dict(case=name,receipts=receipts,samples=samples,result=report('verified','verified',samples['portfolio'],samples['expanded_cse'])),default=str))

```

## Example receipt

The two exact programs had 11 and 22 arithmetic operations respectively. In this one run only, the measured crossover was 446 evaluations for each clock. This verifies the reporting pipeline can accept actual two-arm timing; it does not validate any held-out protocol or performance threshold.

```json
{
  "case": "separable",
  "receipts": {
    "expanded_cse": "19b18c4c7622aee56829602dfad013c783b66d6d6f87c980f7c3d83651d70332",
    "portfolio": "cfdbf303a0c585ad66b7d024d72e0a2f8185e118b8072a1d778f487966c782b9"
  },
  "samples": {
    "portfolio": [
      {
        "acquisition_cpu_ns": 17736715,
        "acquisition_wall_ns": 17740774,
        "batch_cpu_ns": 8554036,
        "batch_wall_ns": 8558070,
        "batch_size": 648,
        "program_pin": "1c7759f237419a64a133f19752931db4f13e4a5643b74e2e6015a94d1e78d8cd",
        "exact_status": "EXACT_COMPRESSED_REPAIR",
        "arithmetic_cost": 11
      },
      {
        "acquisition_cpu_ns": 13024396,
        "acquisition_wall_ns": 13027120,
        "batch_cpu_ns": 10209311,
        "batch_wall_ns": 10217493,
        "batch_size": 648,
        "program_pin": "1c7759f237419a64a133f19752931db4f13e4a5643b74e2e6015a94d1e78d8cd",
        "exact_status": "EXACT_COMPRESSED_REPAIR",
        "arithmetic_cost": 11
      },
      {
        "acquisition_cpu_ns": 13195469,
        "acquisition_wall_ns": 13203450,
        "batch_cpu_ns": 7106579,
        "batch_wall_ns": 7111112,
        "batch_size": 648,
        "program_pin": "1c7759f237419a64a133f19752931db4f13e4a5643b74e2e6015a94d1e78d8cd",
        "exact_status": "EXACT_COMPRESSED_REPAIR",
        "arithmetic_cost": 11
      },
      {
        "acquisition_cpu_ns": 13499801,
        "acquisition_wall_ns": 13506973,
        "batch_cpu_ns": 4297975,
        "batch_wall_ns": 4303818,
        "batch_size": 648,
        "program_pin": "1c7759f237419a64a133f19752931db4f13e4a5643b74e2e6015a94d1e78d8cd",
        "exact_status": "EXACT_COMPRESSED_REPAIR",
        "arithmetic_cost": 11
      },
      {
        "acquisition_cpu_ns": 15790037,
        "acquisition_wall_ns": 15796838,
        "batch_cpu_ns": 6232473,
        "batch_wall_ns": 6242547,
        "batch_size": 648,
        "program_pin": "1c7759f237419a64a133f19752931db4f13e4a5643b74e2e6015a94d1e78d8cd",
        "exact_status": "EXACT_COMPRESSED_REPAIR",
        "arithmetic_cost": 11
      }
    ],
    "expanded_cse": [
      {
        "acquisition_cpu_ns": 8715175,
        "acquisition_wall_ns": 8722121,
        "batch_cpu_ns": 19255457,
        "batch_wall_ns": 19269978,
        "batch_size": 648,
        "program_pin": "5a01d7f2a705982142d6848b52f009399636f79e72b48efb928b14365a4d7075",
        "exact_status": "EXACT_NO_COST_GAIN",
        "arithmetic_cost": 22
      },
      {
        "acquisition_cpu_ns": 7214510,
        "acquisition_wall_ns": 7221501,
        "batch_cpu_ns": 14063137,
        "batch_wall_ns": 14071925,
        "batch_size": 648,
        "program_pin": "5a01d7f2a705982142d6848b52f009399636f79e72b48efb928b14365a4d7075",
        "exact_status": "EXACT_NO_COST_GAIN",
        "arithmetic_cost": 22
      },
      {
        "acquisition_cpu_ns": 15090781,
        "acquisition_wall_ns": 15094666,
        "batch_cpu_ns": 11116927,
        "batch_wall_ns": 11128593,
        "batch_size": 648,
        "program_pin": "5a01d7f2a705982142d6848b52f009399636f79e72b48efb928b14365a4d7075",
        "exact_status": "EXACT_NO_COST_GAIN",
        "arithmetic_cost": 22
      },
      {
        "acquisition_cpu_ns": 6332712,
        "acquisition_wall_ns": 6339325,
        "batch_cpu_ns": 11472445,
        "batch_wall_ns": 11481702,
        "batch_size": 648,
        "program_pin": "5a01d7f2a705982142d6848b52f009399636f79e72b48efb928b14365a4d7075",
        "exact_status": "EXACT_NO_COST_GAIN",
        "arithmetic_cost": 22
      },
      {
        "acquisition_cpu_ns": 8712381,
        "acquisition_wall_ns": 8718045,
        "batch_cpu_ns": 20071297,
        "batch_wall_ns": 20079213,
        "batch_size": 648,
        "program_pin": "5a01d7f2a705982142d6848b52f009399636f79e72b48efb928b14365a4d7075",
        "exact_status": "EXACT_NO_COST_GAIN",
        "arithmetic_cost": 22
      }
    ]
  },
  "result": {
    "portfolio_status": "verified",
    "baseline_status": "verified",
    "metrics": {
      "cpu_ns": {
        "acquisition_delta": 4787420,
        "per_evaluation_delta": "-3478279/324",
        "total_delta_at_reuse": {
          "1": "1547645801/324",
          "10": "758170645/162",
          "100": "300824045/81",
          "1000": "-481788730/81",
          "10000": "-8307916480/81"
        },
        "strictly_cheaper_reuse_window": [
          446,
          null
        ]
      },
      "wall_ns": {
        "acquisition_delta": 4788928,
        "per_evaluation_delta": "-2320271/216",
        "total_delta_at_reuse": {
          "1": "1032088177/216",
          "10": "505602869/108",
          "100": "200595337/54",
          "1000": "-160732819/27",
          "10000": "-2771037694/27"
        },
        "strictly_cheaper_reuse_window": [
          446,
          null
        ]
      }
    },
    "comparison": "measured"
  }
}
```
