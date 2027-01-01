"""Reproducible bounded admission benchmark on source-pinned operator matrices."""
from argparse import ArgumentParser
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from scientia_x.integral_joint_action import (
    build_joint_action_evidence, verify_joint_action_evidence,
    admit_joint_operator_candidate,
)

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"tests/fixtures/integral_joint_action_level_one.json"


def benchmark():
    reference=json.loads(FIXTURE.read_text())
    gen_times=[]; replay_times=[]; oracle_times=[]; payload_sizes=[]
    total=0; naive=0; admitted=0; primitive_vectors=0
    panel=[]
    for weight,ops in sorted(reference["operators"].items()):
        n=len(ops[0])
        for p,k in ((2,1),(2,2),(3,1),(3,2),(5,1)):
            q=p**k
            start=perf_counter(); oracle=Counter();primitive=Counter()
            for v in product(range(q),repeat=n):
                eig=[]
                for A in ops:
                    y=tuple(sum(row[j]*v[j] for j in range(n))%q for row in A)
                    eig.append([a for a in range(q) if all((y[i]-a*v[i])%q==0 for i in range(n))])
                for labels in product(*eig):
                    oracle[labels]+=1
                    primitive[labels]+=any(x%p for x in v)
            oracle_times.append(perf_counter()-start)
            a0=b0=0
            for labels in product(range(q),repeat=len(ops)):
                start=perf_counter()
                evidence=build_joint_action_evidence(ops,labels,p,k)
                gen_times.append(perf_counter()-start)
                start=perf_counter()
                if not verify_joint_action_evidence(ops,labels,p,k,evidence):
                    raise AssertionError("certificate rejected")
                replay_times.append(perf_counter()-start)
                c=evidence["certificate"]
                if c["count"]!=oracle[labels] or c["primitive_count"]!=primitive[labels]:
                    raise AssertionError("independent oracle mismatch")
                verdict=admit_joint_operator_candidate(ops,labels,p,k,evidence)
                if verdict != bool(primitive[labels]):
                    raise AssertionError("candidate admission mismatch")
                naive+=c["count"]>1; admitted+=verdict
                a0+=c["count"]>1;b0+=verdict
                primitive_vectors+=c["primitive_count"];total+=1
                payload_sizes.append(len(json.dumps(evidence,separators=(",",":"),sort_keys=True)))
            panel.append(dict(weight=weight,p=p,k=k,dimension=n,tuples=q**len(ops),naive_nonzero=a0,primitive_admitted=b0))
    return dict(schema="scientia-x.integral-joint-action-benchmark.v1",
        fixture_sha256=hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        source_commit=reference["source_commit"],source_sha256=reference["source_sha256"],
        queries=total,matched=total,naive_nonzero=naive,primitive_admitted=admitted,
        torsion_only_excluded=naive-admitted,primitive_vectors_across_queries=primitive_vectors,
        generate_seconds=sum(gen_times),verify_seconds=sum(replay_times),
        median_generate_ms=median(gen_times)*1000,median_verify_ms=median(replay_times)*1000,
        independent_oracle_seconds=sum(oracle_times),median_receipt_bytes=median(payload_sizes),
        maximum_receipt_bytes=max(payload_sizes),panels=panel,
        scope="finite corpus software timing; no asymptotic, hardware, or global Langlands claim")


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path)
    args=parser.parse_args();output=json.dumps(benchmark(),indent=2,sort_keys=True)+"\n"
    if args.output:args.output.write_text(output)
    print(output,end="")
