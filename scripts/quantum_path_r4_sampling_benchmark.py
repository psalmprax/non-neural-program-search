"""Matched seeded sample replay; all revisions compared with equal wire order."""
import argparse,hashlib,importlib.util,json,random,subprocess,sys,tempfile,time
from pathlib import Path
from scientia_x import quantum_path_discovery as new
from scripts.quantum_path_r4_benchmark import families,old_module
R4_SHA='c67fa97f9b796ca066b4d7bd144f784556b95029d4ae9b93fa82ddc374397efc'

def previous(rev):
    source=subprocess.check_output(['git','show',rev+':src/scientia_x/quantum_path_discovery.py'])
    assert hashlib.sha256(source).hexdigest()==R4_SHA
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'r4.py';path.write_bytes(source)
        spec=importlib.util.spec_from_file_location('r4',path);m=importlib.util.module_from_spec(spec);sys.modules['r4']=m;spec.loader.exec_module(m);return m
def run(base,r4):
    versions={'v1.1':old_module(base),'r4':previous(r4),'r4.1':new}
    rows=[]
    for n,name,shots in [(64,'product_HTH',4),(128,'product_HTH',4),(64,'mixed_entangled_blocks',8)]:
        g=families(n)[name];wire_order=list(range(n));random.Random(4215+n).shuffle(wire_order)
        timings={};res={};init=(1<<(n-1))|(1<<2)
        for tag,mod in versions.items():
            t=time.perf_counter();c=mod.compile_circuit(n,g,initial_basis=init)
            res[tag]=c.sample(shots,wire_order,seed=42381)
            timings[tag]=time.perf_counter()-t
        assert res['v1.1']['labels']==res['r4']['labels']==res['r4.1']['labels']
        assert len({x['stats']['random_bits'] for x in res.values()})==1
        row={'name':name,'n':n,'shots':shots,'wire_order':wire_order,'initial_basis':init,'labels':res['r4.1']['labels'],
             'times_s':timings,'speedup_v1.1':timings['v1.1']/timings['r4.1'],'speedup_r4':timings['r4']/timings['r4.1'],
             'stats':{k:v['stats'] for k,v in res.items()}}
        rows.append(row);print(name,n,row['speedup_v1.1'],row['speedup_r4'],flush=True)
    return {'revisions':{'v1.1':base,'r4':r4},'source_sha256':hashlib.sha256(Path(new.__file__).read_bytes()).hexdigest(),
            'timing_scope':'single in-process compile+full selected wire sample batch, no import; exact seeded labels and random bit counts equal','rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('r4');p.add_argument('output',type=Path);a=p.parse_args()
    a.output.write_text(json.dumps(run(a.base,a.r4),indent=2)+'\n')
