import os,sys,time,json,hashlib,statistics,resource,subprocess
from pathlib import Path
from proof_core import *
from geometric_rank import ranker,clear_geometry
from ranker import Ranker,dense_readout,sha
import numpy as np
P=Path(__file__).parent
POLICIES=[('learned',0),('mixed',.25),('mixed',.5),('mixed',1.),('mixed',2.),('margin',.25),('margin',1.)]
def load(name):
 d=json.loads((P/f'{name}-proofs.json').read_text())['rows']
 for x in d:
  x['formula']=tuple_tree(x['formula'])
  if x['expected']:
   x['certificate']=tuple_tree(x['certificate']);assert infer(x['certificate'])==x['formula']
 return d
def evaluate(rows,model,policy,weight,cap,terms=False):
 clear_caches();clear_geometry();initial=time.perf_counter();out=[];counts={'model_rows':0,'model_calls':0,'geometry_rows':0}
 for r in rows:
  rank,stats=ranker(model,policy,weight);t=time.perf_counter();p,n=search(r['formula'],rank,cap)
  if p is not None:assert infer(p)==r['formula'] and r['expected'],'false proof'
  for k in counts:counts[k]+=stats[k]
  out.append({'id':r['id'],'family':r['family'],'expected':r['expected'],'proved':p is not None,'nodes':n,'seconds':time.perf_counter()-t,'proof':p if terms else None,**stats})
 return {'proved':sum(x['proved'] for x in out),'positive_nodes':sum(x['nodes'] for x in out if x['expected']),'total_nodes':sum(x['nodes'] for x in out),'seconds':time.perf_counter()-initial,'negative_proofs':sum(x['proved'] for x in out if not x['expected']),**counts,'rows':out}
def run():
 os.sched_setaffinity(0,{sorted(os.sched_getaffinity(0))[1]});resource.setrlimit(resource.RLIMIT_AS,(int(3*2**30),int(3*2**30)))
 # Fixture validation includes independently verified negative Kripke witness.
 from freeze_proofs import forces
 dev=load('development');hold=load('holdout')
 for x in dev+hold:
  if not x['expected']:
   w=x['countermodel'];assert not forces(x['formula'],w['root'],w['successors'],w['valuation'])
 models={(m,s):Ranker(m,s) for m in ('hybrid','classical') for s in (261264,261265)}
 rng=np.random.default_rng(1171199);checks=[]
 for (m,s),q in models.items():
  x=rng.uniform(-1,1,(1024,59)).astype(np.float32);err=float(np.max(abs(q(x)-q.dense(x))));assert err<1e-4;row={'mode':m,'seed':s,'checkpoint_sha256':sha(q.path),'native_terms':q.terms,'random_rows':len(x),'max_score_abs_error':err}
  if m=='hybrid':
   u=rng.uniform(-1,1,(256,8));er=float(np.max(abs(q.readout(u)-dense_readout(u,q.theta))));assert er<1e-12;row.update(readout_rows=len(u),max_readout_abs_error=er)
  checks.append(row)
 selections={};dev_results=[];results=[]
 def save(): 
  out={'scope':'independent frozen constructive certificates+negative countermodels beyond training atom grammar; actual pretrained checkpoints and native compiled ideal quantum readout, same proof calculus and node cap; geometry add-on selected only development seed1, no retraining; no general LLM or quantum advantage claim','development_sha256':sha(P/'development-proofs.json'),'holdout_sha256':sha(P/'holdout-proofs.json'),'compiled_readout_sha256':sha(P/'compiled_readout.py'),'native_library_sha256':sha(P.parent/'axiom-ir-gtc/native/proof_rank/bin/linux-x86_64/libproof_rank.so'),'checkpoint_checks':checks,'development':dev_results,'selections':selections,'holdout':results,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
  (P/'proof-benchmark-results.json').write_text(json.dumps(out,indent=2))
 for cap in (32,128):
  for m in ('hybrid','classical'):
   arms=[]
   for p,w in POLICIES:
    r=evaluate(dev,models[m,261264],p,w,cap);a={'mode':m,'seed':261264,'policy':p,'weight':w,'cap':cap,**{k:v for k,v in r.items() if k!='rows'}};arms.append(a);dev_results.append(a);print('dev',cap,m,p,w,r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True)
   best=min(arms,key=lambda x:(-x['proved'],x['positive_nodes'],x['total_nodes'],x['model_rows']))
   selections[f'{cap}_{m}']={'policy':best['policy'],'weight':best['weight']};save()
 for cap in (32,128):
  for p in ('structural','geometry'):
   r=evaluate(hold,None,p,0,cap,terms=True);results.append({'mode':p,'seed':None,'policy':p,'weight':0,'cap':cap,**r});print('holdout',cap,p,r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True);save()
  for m in ('hybrid','classical'):
   k=selections[f'{cap}_{m}']
   for s in (261264,261265):
    for name,p,w in [('frozen','learned',0),('geometry_selected',k['policy'],k['weight'])]:
     r=evaluate(hold,models[m,s],p,w,cap,terms=True);results.append({'mode':m,'seed':s,'arm':name,'policy':p,'weight':w,'cap':cap,**r});print('holdout',cap,m,s,name,p,w,r['proved'],r['positive_nodes'],r['model_rows'],round(r['seconds'],3),flush=True);save()
 # High-budget structural controls, preserve stronger ordinary solver.
 for p in ('structural','geometry'):
  r=evaluate(hold,None,p,0,2048,terms=True);results.append({'mode':p,'seed':None,'policy':p,'weight':0,'cap':2048,**r});print('high',p,r['proved'],r['positive_nodes'],round(r['seconds'],3),flush=True);save()
if __name__=='__main__':run()
