"""Small bounded JSON interface for exact SCI-X quantum simulation queries."""
import argparse,json
from pathlib import Path
from scientia_x.quantum_path_discovery import compile_circuit

def simulate(spec):
    if not isinstance(spec,dict) or set(spec)-{'n','gates','initial_basis','limits','queries'}:raise ValueError('circuit document fields')
    gates=spec['gates']
    if not isinstance(gates,list) or len(gates)>100_000:raise ValueError('gate list bound')
    limits=dict(spec.get('limits',{}))
    if set(limits)-{'max_paths','term_budget','branch_budget','recursion_limit','query_limit','random_bit_cap'}:raise ValueError('resource fields')
    solver={k:limits[k] for k in ('branch_budget','recursion_limit') if k in limits}
    sampler={k:limits[k] for k in ('query_limit','random_bit_cap') if k in limits}
    q=compile_circuit(spec['n'],gates,initial_basis=spec.get('initial_basis',0),
                      **{k:limits[k] for k in ('max_paths','term_budget') if k in limits})
    queries=spec.get('queries',[])
    if not isinstance(queries,list) or len(queries)>4096:raise ValueError('query list bound')
    rows=[]
    for req in queries:
        if not isinstance(req,dict):raise ValueError('query record')
        mode=req.get('mode')
        if mode=='amplitude' and set(req)=={'mode','index'}:a=q.amplitude(req['index'],**solver)
        elif mode=='marginal' and set(req)=={'mode','assignments'}:
            if len({x[0] for x in req['assignments']})!=len(req['assignments']):raise ValueError('duplicate marginal wire')
            a=q.marginal(dict(req['assignments']),**solver)
        elif mode=='pauli' and set(req)=={'mode','paulis'}:a=q.pauli(req['paulis'],**solver)
        elif mode=='samples' and not set(req)-{'mode','shots','wires','seed'}:
            a=q.sample(req.get('shots',1),req.get('wires'),seed=req.get('seed',0),**solver,**sampler)
            rows.append({'mode':mode,'result':a});continue
        else:raise ValueError('unsupported or malformed query')
        rows.append({'mode':mode,'numerator':a.numerator,'sqrt2_denominator_power':a.hadamards,'stats':a.stats})
    return {'schema':'scientia.vqc.path-discovery/v1','qubits':q.n,'path_variables':q.hadamards,'phase_term_count':len(q.phase),
            'packed_payload_estimate_bytes':q.packed_payload_bytes(),'results':rows,'exact_ring':'Z[zeta8] / sqrt(2)^h; zeta8^4=-1'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    # Entire response is constructed before writing, so budget failure does
    # not emit an approximate or partial query document.
    data=json.dumps(simulate(json.loads(a.input.read_text())),separators=(',',':'))+'\n'
    if a.output:a.output.write_text(data)
    else:print(data,end='')
