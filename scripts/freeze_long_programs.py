"""Frozen synthetic 6/7/8-line b64 references. All source lines live.
No search call is made during task generation. Length is *reference* length,
not proof of globally minimal length in unrestricted b64 grammar.
"""
from pathlib import Path
import random,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import voc_b64 as V
from superopt import run_prog
N={n:i for i,n in enumerate(V.NAMES)}
SH=['SHR2','SHR4','SHR8','SHR16','SHR32','SAR1','SHL1']
MASK=['AND55','AND33','AND0F','AND1','MUL01']
COMB=['AND','OR','XOR','ANDN','ADD','SUB']
TAIL=['ADD','SUB','XOR','NOT','NEG','INC','DEC']
def make(seed,L,family):
    r=random.Random(seed);p=[];nin=2
    def add(name,*args):
        p.append((N[name],args));return nin+len(p)-1
    # Distinct structural families; generate all lines live, never prune by outcome.
    if family=='branch_mix':
        a=add(r.choice(SH),0);b=add(r.choice(MASK),1)
        for k in range(L-6):a=add(r.choice(SH+MASK),a)
        a=add(r.choice(COMB),a,b)
    elif family=='nested_mix':
        a=add(r.choice(COMB),0,1);a=add(r.choice(SH),a);a=add(r.choice(MASK),a)
        for k in range(L-6):a=add(r.choice(COMB),a,r.randrange(nin))
    else:
        a=add(r.choice(SH),0);b=add(r.choice(COMB),a,1);a=add(r.choice(MASK),b)
        for k in range(L-6):a=add(r.choice(SH+MASK),a)
    # 3 reversible tail ops; choose nonidentical neighboring op names so not
    # a deliberate inverse cancellation. Some global simplifications can still exist.
    prev=None
    for k in range(3):
        name=r.choice([v for v in TAIL if v!=prev]);prev=name
        if name in ('NOT','NEG','INC','DEC'):a=add(name,a)
        else:
            j=r.randrange(nin);a=add(name,j,a) if name=='SUB' and r.randrange(2) else add(name,a,j)
    assert len(p)==L
    live={nin+L-1}
    for i in range(L-1,-1,-1):
        if nin+i in live:live.update(p[i][1])
    assert all(nin+i in live for i in range(L))
    return {'id':f'{family}-{L}-{seed}','family':family,'reference_length':L,'nin':nin,'reference':p,'seed':seed}
def main():
    # fixed family/length cells and seeds; test all tasks, no filtering.
    cases=[make(162010+31*i+L*100+1000*j,L,f) for j,f in enumerate(('branch_mix','nested_mix','join_mask')) for L in (6,7,8) for i in range(4)]
    path=ROOT/'results'/'long_programs_frozen_v1.json'
    path.write_text(json.dumps({'scope':'36 fixed 64-bit references, 12 each length6/7/8, all lines live, no global shortestness assumption; reference expression used only to make examples and prove candidates. No search-based task filtering.','cases':cases},indent=2)+'\n')
    print(hashlib.sha256(path.read_bytes()).hexdigest(),len(cases),path.name)
if __name__=='__main__':main()
