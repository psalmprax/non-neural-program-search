"""Frozen generated families, independent R4 exact checks and matched resources."""
import argparse,hashlib,json,random,statistics,time
from pathlib import Path
from scientia_x import quantum_phase_synthesis as synth
from scientia_x.quantum_path_discovery import compile_circuit,rmul,zeta

def panel():
    r=random.Random(384927)
    for n in range(3,8):
        for rep in range(3):
            off=r.randrange(8)
            # Hidden reusable parities, independent generating masks never
            # supplied to synthesis.
            masks=r.sample(range(1,1<<n),min(n+3,(1<<n)-1));coeff=[r.randrange(1,8) for _ in masks]
            yield n,'hidden-parities',[(off+sum(c*((x&m).bit_count()%2) for m,c in zip(masks,coeff)))%8 for x in range(1<<n)]
            # Generate nonlinearity in a random invertible coordinate chart.
            steps=[tuple(r.sample(range(n),2)) for _ in range(n)]
            terms=[(sum(1<<i for i in r.sample(range(n),d)),r.randrange(1,8//(1<<(d-1)))*(1<<(d-1))) for d in (1,2,3) for _ in range(3)]
            table=[]
            for x in range(1<<n):
                y=x
                for a,b in steps:y^=((y>>a)&1)<<b
                table.append((off+sum(c for m,c in terms if y&m==m))%8)
            yield n,'nonlinear-hidden-chart',table
            # Native direct controls: low-monomial count in original basis.
            m=sum(1<<i for i in r.sample(range(n),3));i=r.randrange(n)
            yield n,'direct-native-control',[(off+4*int(x&m==m)+2*((x>>i)&1))%8 for x in range(1<<n)]

def run():
    rows=[];assertions=0
    for n,fam,phases in panel():
        t=time.perf_counter();q=synth.synthesize_phase_table(n,phases,beam_width=12,max_depth=4,candidate_budget=700)
        elapsed=time.perf_counter()-t
        for gates,off in [(q['gates'],q['global_phase']),(q['baseline_gates'],q['baseline_global_phase'])]:
            circuit=compile_circuit(n,[('H',j) for j in range(n)]+list(gates))
            for x,phase in enumerate(phases):
                a=circuit.amplitude(x)
                assert a.hadamards==n and rmul(a.numerator,zeta(off))==zeta(phase)
                assertions+=1
        rows.append({'n':n,'family':fam,'source_phase_table':phases,'elapsed_s':elapsed,
                     'method':q['method'],'cost':q['cost'],'baseline_cost':q['baseline_cost'],
                     'independent_parity_cost':q['independent_parity_cost'],'candidate_costs':q['candidate_costs'],
                     'explored':q['candidates_explored'],'certificate':q['certificate'],
                     'candidate_gates':q['gates'],'global_phase':q['global_phase'],
                     'baseline_gates':q['baseline_gates'],'baseline_global_phase':q['baseline_global_phase']})
    rejected=[]
    for n,m,c in [(4,3,1),(4,7,2),(4,15,4),(5,31,4),(6,3,3)]:
        try:synth.synthesize_phase_table(n,[c if x&m==m else 0 for x in range(1<<n)])
        except synth.SynthesisLimit as e:rejected.append(str(e))
        else:raise AssertionError('unsupported table admitted')
    summary={}
    for fam in sorted({x['family'] for x in rows}):
        rr=[v for v in rows if v['family']==fam]
        summary[fam]={'cases':len(rr),'strict_gate_improvements':sum(v['cost']['gates']<v['baseline_cost']['gates'] for v in rr),
                      'baseline_gates':sum(v['baseline_cost']['gates'] for v in rr),'chosen_gates':sum(v['cost']['gates'] for v in rr),
                      'baseline_depth':sum(v['baseline_cost']['depth'] for v in rr),'chosen_depth':sum(v['cost']['depth'] for v in rr),
                      'baseline_t_proxy':sum(v['baseline_cost']['t_proxy'] for v in rr),'chosen_t_proxy':sum(v['cost']['t_proxy'] for v in rr),
                      'baseline_entangler_proxy':sum(v['baseline_cost']['entangler_proxy'] for v in rr),'chosen_entangler_proxy':sum(v['cost']['entangler_proxy'] for v in rr),
                      'independent_parity_gates':sum(v['independent_parity_cost']['gates'] for v in rr),
                      'individual_depth_regressions':sum(v['cost']['depth']>v['baseline_cost']['depth'] for v in rr),
                      'individual_entangler_proxy_regressions':sum(v['cost']['entangler_proxy']>v['baseline_cost']['entangler_proxy'] for v in rr),
                      'median_search_s':statistics.median(v['elapsed_s'] for v in rr)}
    return {'source_sha256':hashlib.sha256(Path(synth.__file__).read_bytes()).hexdigest(),
            'panel_seed':384927,'exact_r4_raw_ring_checks':assertions,'unsupported_tables_rejected':rejected,
            'summary':summary,'rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args()
    r=run();a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r['summary'],indent=2))
