"""Run frozen length6/7/8 b64 tasks on actual xe engine variants."""
from pathlib import Path
import sys,json,time,hashlib,random,statistics,collections
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from long_superopt import search_task
from superopt import run_prog
import voc_b64 as V
def main():
    fixture=ROOT/'results'/'long_programs_frozen_v1.json'
    cases=json.loads(fixture.read_text())['cases'];results=[]
    for i,c in enumerate(cases):
        ref=[(f,tuple(a)) for f,a in c['reference']]
        row={'id':c['id'],'family':c['family'],'reference_length':c['reference_length'],'arms':{}}
        modes=('stage','long_direct','inverse_suffix')
        # rotate arm order to mitigate shared host timing
        for mode in modes[i%3:]+modes[:i%3]:
            r=search_task(ref,c['nin'],mode,seed=c['seed']+50000,total_max=8,wall=1.5,max_exec=300000,max_values=160000,suffix_depth=3)
            if r['program'] is not None:
                rng=random.Random(c['seed']+60000);fresh=[V.sample_inputs(rng,['I']*c['nin']) for _ in range(256)]
                assert all(run_prog(ref,x)==run_prog(r['program'],x) for x in fresh)
                r['independent_fresh_matches']=len(fresh)
            row['arms'][mode]=r
        results.append(row)
        print(i,c['id'],[(m,r['status'],r['lines'],r['total_vector_work']) for m,r in row['arms'].items()],flush=True)
        (ROOT/'results'/'long_programs_partial_v1.json').write_text(json.dumps(results,indent=2)+'\n')
    def aggregate(rs,mode):
        a=[r['arms'][mode] for r in rs];ok=[x for x in a if x['status']=='proved']
        return {'cases':len(a),'proved':len(ok),'proved_6_8_lines':sum(x['lines']>=6 for x in ok),'proved_line_counts':dict(collections.Counter(x['lines'] for x in ok)),'status_counts':dict(collections.Counter(x['status'] for x in a)),'total_vector_work':sum(x['total_vector_work'] for x in a),'wall_s':sum(x['spent_wall'] for x in a),'cpu_s':sum(x['spent_cpu'] for x in a),'fresh_matches':sum(x.get('independent_fresh_matches',0) for x in ok)}
    summary={m:aggregate(results,m) for m in modes}
    report={'fixture_sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),'scope':'matched maximum1.5s wall,300k vector ops and160k stored native values per task, actual xe native search + all-input Z3 CEGIS, original stage cap6 vs opt-in direct cap8 vs inverse suffix prefixcap5,total8. Reference lengths not globally shortest. 256 independent evaluations per proved answer.','summary':summary,'by_reference_length':{str(L):{m:aggregate([r for r in results if r['reference_length']==L],m) for m in modes} for L in (6,7,8)},'rows':results}
    out=ROOT/'results'/'long_programs_receipt_v1.json';out.write_text(json.dumps(report,indent=2)+'\n');print(summary,flush=True)
if __name__=='__main__':main()
