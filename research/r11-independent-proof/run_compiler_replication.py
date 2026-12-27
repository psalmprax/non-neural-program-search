import os,sys,time,json,hashlib,resource
from pathlib import Path
from proof_core import *
from geometric_rank import ranker,clear_geometry
from forward_compiler import compile_forward
from ranker import Ranker,sha
from freeze_proofs import forces
P=Path(__file__).parent
def load(name):
 r=json.loads((P/f'{name}-proofs.json').read_text())['rows']
 for x in r:
  x['formula']=tuple_tree(x['formula'])
  if x['expected']:x['certificate']=tuple_tree(x['certificate']);assert infer(x['certificate'])==x['formula']
  else:
   m=x['countermodel'];assert not forces(x['formula'],m['root'],m['successors'],m['valuation'])
 return r
def evaluate(rows,model,policy,w,cap,share=0,compiler_only=False,terms=False):
 clear_caches();clear_geometry();start=time.perf_counter();out=[]
 for r in rows:
  p=None;used=derived=0;t=time.perf_counter();stats={'model_rows':0,'model_calls':0,'geometry_rows':0}
  if share:p,used,derived=compile_forward(r['formula'],max(1,int(cap*share)))
  compiled=p is not None
  if p is None and not compiler_only and used<cap:
   rank,stats=ranker(model,policy,w);p,n=search(r['formula'],rank,cap-used);used+=n
  if p is not None:assert infer(p)==r['formula'] and r['expected']
  assert used<=cap
  out.append({'id':r['id'],'family':r['family'],'expected':r['expected'],'proved':p is not None,'compiled':compiled,'nodes':used,'derived':derived,'proof':p if terms else None,'seconds':time.perf_counter()-t,**stats})
 return {'proved':sum(x['proved'] for x in out),'compiled_proofs':sum(x['compiled'] for x in out),'positive_nodes':sum(x['nodes'] for x in out if x['expected']),'total_nodes':sum(x['nodes'] for x in out),'model_rows':sum(x['model_rows'] for x in out),'geometry_rows':sum(x['geometry_rows'] for x in out),'seconds':time.perf_counter()-start,'negative_proofs':sum(x['proved'] for x in out if not x['expected']),'rows':out}
def run():
 os.sched_setaffinity(0,{sorted(os.sched_getaffinity(0))[1]});resource.setrlimit(resource.RLIMIT_AS,(int(3*2**30),int(3*2**30)))
 dev=load('replication-development');hold=load('replication-holdout');diagnose=load('holdout')
 old=json.loads((P/'proof-benchmark-results.json').read_text())['selections'];models={(m,s):Ranker(m,s) for m in ('hybrid','classical') for s in (261264,261265)}
 results=[];selection={};dr=[]
 def save():
  (P/'compiler-replication-results.json').write_text(json.dumps({'scope':'post-diagnosis independently fresh alpha-distinct replication; proof-producing forward compiler as explicit budgeted front end; unchanged learned checkpoint; selection on separate fresh development only','development_sha256':sha(P/'replication-development-proofs.json'),'holdout_sha256':sha(P/'replication-holdout-proofs.json'),'compiler_sha256':sha(P/'forward_compiler.py'),'selection':selection,'development':dr,'diagnostic_first_panel':diag,'holdout':results,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2))
 # First panel exposed contradiction grammar miss; this is post-hoc diagnostic only.
 diag=evaluate(diagnose,None,'structural',0,128,1,True,True)
 print('diagnostic compiler-only',diag['proved'],sum(x['proved'] for x in diag['rows'] if x['family']=='contradiction'),flush=True)
 for cap in (32,128):
  for m in ('structural','hybrid','classical'):
   p,w=('structural',0) if m=='structural' else (old[f'{cap}_{m}']['policy'],old[f'{cap}_{m}']['weight']);model=None if m=='structural' else models[m,261264]
   candidates=[]
   for share in (0,.25,.5,.75,1.):
    r=evaluate(dev,model,p,w,cap,share);a={'mode':m,'cap':cap,'share':share,**{k:v for k,v in r.items() if k!='rows'}};dr.append(a);candidates.append(a);print('dev',cap,m,share,r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True)
   q=min(candidates,key=lambda x:(-x['proved'],x['positive_nodes'],x['total_nodes'],x['model_rows']));selection[f'{cap}_{m}']=q['share'];save()
 for cap in (32,128):
  for m in ('structural','hybrid','classical'):
   p,w=('structural',0) if m=='structural' else (old[f'{cap}_{m}']['policy'],old[f'{cap}_{m}']['weight'])
   for seed in ((None,) if m=='structural' else (261264,261265)):
    model=None if m=='structural' else models[m,seed]
    for arm,share,only in [('frozen_route',0,False),('selected_compiler',selection[f'{cap}_{m}'],False)]:
     r=evaluate(hold,model,p,w,cap,share,only,True);results.append({'mode':m,'seed':seed,'cap':cap,'policy':p,'weight':w,'arm':arm,'share':share,**r});print('holdout',cap,m,seed,arm,share,r['proved'],r['compiled_proofs'],r['positive_nodes'],r['model_rows'],round(r['seconds'],3),flush=True);save()
  r=evaluate(hold,None,'structural',0,cap,1,True,True);results.append({'mode':'structural','seed':None,'cap':cap,'arm':'compiler_only','share':1,**r});print('holdout',cap,'compiler_only',r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True);save()
 r=evaluate(hold,None,'structural',0,2048,.25,False,True);results.append({'mode':'structural','seed':None,'cap':2048,'arm':'compiler_high_budget','share':.25,**r});print('high',r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True);save()
if __name__=='__main__':run()
