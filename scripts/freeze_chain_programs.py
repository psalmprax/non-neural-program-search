"""Freeze reversible-chain stress cohort before search, no task filtering."""
from pathlib import Path
import random,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from long_superopt import append_suffix
def main():
    cases=[]
    # Distinct alternating operation skeletons encourage genuinely long
    # paths, but no guarantee; minimal length determined after complete BFS.
    shapes=[('ADD','XOR','SUB','XOR','ADD','XOR','SUB','XOR'),('XOR','ADD','XOR','SUB','XOR','ADD','XOR','SUB'),('SUB','XOR','ADD','XOR','SUB','XOR','ADD','XOR')]
    for j,L in enumerate((6,7,8)):
        for i in range(12):
            seed=163300+j*100+i;r=random.Random(seed);path=[]
            for k,name in enumerate(shapes[i%3][:L]):
                # alternate known input role without revealing choices to search.
                inp=r.randrange(2)
                if name=='SUB':role=r.randrange(2)
                else:role=0
                path.append((name,inp,role))
            start=r.randrange(2);p=append_suffix([],path,2,start)
            cases.append({'id':f'chain-{L}-{i}','reference_length':L,'seed':seed,'nin':2,'reference':p})
    f=ROOT/'results'/'long_chain_frozen_v1.json';f.write_text(json.dumps({'scope':'36 fixed known-input reversible-chain references; 12 per reference length6/7/8. No search-based filtering. Minimal chain length independently checked after complete BFS; not unrestricted DAG minimality.','cases':cases},indent=2)+'\n');print(hashlib.sha256(f.read_bytes()).hexdigest())
if __name__=='__main__':main()
