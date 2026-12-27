"""CLI: exact diagonal Z8 synthesis from a source phase table."""
import argparse,json
from pathlib import Path
from scientia_x.quantum_phase_synthesis import synthesize_phase_table

def run(spec):
    if not isinstance(spec,dict) or set(spec)-{'n','phases','limits'}:raise ValueError('input fields')
    limits=dict(spec.get('limits',{}))
    if set(limits)-{'beam_width','max_depth','candidate_budget'}:raise ValueError('limits fields')
    return {'schema':'scientia.vqc.phase-synthesis/v1',**synthesize_phase_table(spec['n'],spec['phases'],**limits)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    result=json.dumps(run(json.loads(a.input.read_text())),indent=2)+'\n'
    if a.output:a.output.write_text(result)
    else:print(result,end='')
