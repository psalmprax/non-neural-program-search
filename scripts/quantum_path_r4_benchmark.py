"""Reproduce R4 vs pinned V1.1 source with exact raw coefficient comparison."""
import argparse,hashlib,importlib.util,json,random,statistics,subprocess,sys,tempfile,time
from pathlib import Path
from scientia_x import quantum_path_discovery as new

BASE_SHA='956c7098da62cdfd576444a3e7c1fe3e7476fecd7fb2613b017c59d7a55972e2'

def old_module(revision):
    source=subprocess.check_output(['git','show',revision+':src/scientia_x/quantum_path_discovery.py'])
    assert hashlib.sha256(source).hexdigest()==BASE_SHA
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'frozen.py';path.write_bytes(source)
        spec=importlib.util.spec_from_file_location('frozen',path)
        m=importlib.util.module_from_spec(spec);sys.modules['frozen']=m;spec.loader.exec_module(m)
        return m

def families(n):
    r=random.Random(8261+n);w=list(range(n));r.shuffle(w)
    return {
        'product_HTH':[g for i in range(n) for g in [('H',i),('T',i),('H',i)]],
        'connected_cluster':[('H',i) for i in range(n)]+[('CZ',i,i+1) for i in range(n-1)]+[('S',i) for i in range(0,n,3)]+[('H',i) for i in range(n)],
        'disjoint_CCZ_triads':[('H',i) for i in range(n)]+[('CCZ',i,i+1,i+2) for i in range(0,n-2,3)]+[('H',i) for i in range(n)],
        'longrange_permuted_cluster':[('H',i) for i in w]+[('CZ',i,j) for i,j in zip(w,w[1:])]+[('S',i) for i in w[::3]]+[('H',i) for i in w],
        'mixed_entangled_blocks':[g for k in range(0,n-2,3) for g in [('H',w[k]),('H',w[k+1]),('CX',w[k],w[k+2]),('CCZ',*w[k:k+3]),('T',w[k+2]),('H',w[k+2])]],
    }

def queries(c,n):
    a=c.amplitude(0);m=c.marginal(dict.fromkeys(range(min(8,n)),0))
    return [(a.numerator,a.hadamards),(m.numerator,m.hadamards)]

def run(rev):
    old=old_module(rev);rows=[];rng=random.Random(7624)
    for n in (12,64,128):
        for fam,gates in families(n).items():
            times={'old':[],'new':[]};results={}
            for rep in range(5):
                order=[('old',old),('new',new)]
                if rep%2:order.reverse()
                for name,mod in order:
                    t=time.perf_counter();c=mod.compile_circuit(n,gates)
                    a=queries(c,n);times[name].append(time.perf_counter()-t)
                    results[name]=a
                assert results['old']==results['new']
            c=new.compile_circuit(n,gates);b=old.compile_circuit(n,gates)
            # fresh selected marginal and Pauli query, raw exact equality
            assignment={j:rng.randrange(2) for j in rng.sample(range(n),min(n,7))}
            pauli=[(j,rng.choice('XYZ')) for j in rng.sample(range(n),min(n,9))]
            for meth,arg in [('marginal',assignment),('pauli',pauli)]:
                x=getattr(c,meth)(arg);y=getattr(b,meth)(arg)
                assert (x.numerator,x.hadamards)==(y.numerator,y.hadamards)
            med={k:statistics.median(v) for k,v in times.items()}
            rows.append({'n':n,'family':fam,'gates':len(gates),'gate_sha256':hashlib.sha256(json.dumps(gates).encode()).hexdigest(),
                         'compile_amplitude_marginal_samples_s':times,'median_s':med,'speedup':med['old']/med['new'],
                         'exact_raw_query_matches':4,'exact_two_primary_queries':results['new'],
                         'fresh_assignment':assignment,'fresh_pauli':pauli})
            print(n,fam,med['old']/med['new'],flush=True)
    # Seeded sampling on 64-disconnected HTH; exact output sequence preserved.
    g=families(64)['product_HTH'];sampling={};samples={}
    for name,mod in [('old',old),('new',new)]:
        c=mod.compile_circuit(64,g);t=time.perf_counter();samples[name]=c.sample(4,seed=42381)
        sampling[name]=time.perf_counter()-t
    assert samples['old']['labels']==samples['new']['labels']
    # Hard connected magic negative control still refuses bounded branching.
    n=24;g=[('H',j) for j in range(n)]+[('CCZ',j,(j+1)%n,(j+2)%n) for j in range(n)]+[('T',j) for j in range(n)]+[('H',j) for j in range(n)]
    rejects={}
    for name,mod in [('old',old),('new',new)]:
        try:mod.compile_circuit(n,g).amplitude(0,branch_budget=10)
        except mod.ResourceLimit as ex:rejects[name]=str(ex)
        else:raise AssertionError('missing hard control rejection')
    return {'baseline_revision':rev,'baseline_source_sha256':BASE_SHA,
            'new_source_sha256':hashlib.sha256(Path(new.__file__).read_bytes()).hexdigest(),
            'timing_scope':'in-process compile+amplitude0+first8-zero marginal; 5 alternated repetitions; no imports',
            'rows':rows,'sampling':{'seconds':sampling,'speedup':sampling['old']/sampling['new'],'labels':samples['new']['labels']},
            'negative_control':rejects}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('revision');p.add_argument('output',type=Path);a=p.parse_args()
    a.output.write_text(json.dumps(run(a.revision),indent=2)+'\n')
