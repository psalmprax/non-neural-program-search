"""Second independent strict source kernel and Kripke checks; Lean export
(optional actual Lean executable not assumed). No model imports.
"""
from pathlib import Path
import json,sys,ast,hashlib
from proof_core import *
P=Path(__file__).parent;R=P.parent/'axiom-ir-gtc/benchmarks';sys.path.insert(0,str(R))
import stem_independent_panel as ind
src=R/'stem_theorem_search.py';tree=ast.parse(src.read_text());nodes=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ('lean_formula','lean_term')]
ns={'FALSE':F,'infer':infer};exec(compile(ast.Module(body=nodes,type_ignores=[]),str(src),'exec'),ns)
sets={};cert=negative=proof_count=0;unique={};summ={}
for k in ('development','holdout','replication-development','replication-holdout'):
 rows=json.loads((P/f'{k}-proofs.json').read_text())['rows'];sets[k]={x['id']:x for x in rows}
 for x in rows:
  g=tuple_tree(x['formula']);ind.ATOMS=tuple(sorted(atoms(g)-{F}))
  if x['expected']:
   p=tuple_tree(x['certificate']);assert ind.check_proof(g,p);cert+=1;unique[(g,p)]=('reference',g,p)
  else:assert ind.verify_model(g,x['countermodel']);negative+=1
def check_arm(name,rows,fixture):
 global proof_count
 total=0
 for r in rows:
  x=sets[fixture][r['id']];g=tuple_tree(x['formula']);ind.ATOMS=tuple(sorted(atoms(g)-{F}))
  if r['proved']:
   assert x['expected'] and r['proof'] is not None
   p=tuple_tree(r['proof']);assert ind.check_proof(g,p);proof_count+=1;total+=1;unique[(g,p)]=(name,g,p)
  else:assert r['proof'] is None
 summ[name]=total
a=json.loads((P/'proof-benchmark-results.json').read_text())
for i,r in enumerate(a['holdout']):check_arm('first_'+str(i),r['rows'],'holdout')
a=json.loads((P/'compiler-replication-results.json').read_text());check_arm('diagnostic',a['diagnostic_first_panel']['rows'],'holdout')
for i,r in enumerate(a['holdout']):check_arm('replication_'+str(i),r['rows'],'replication-holdout')
# Adversarial proof term mutations must fail strict second kernel.
g=I('V0','V0');ind.ATOMS=('V0',);assert not ind.check_proof(g,('lam','V0',('h',1)))
assert not ind.check_proof(g,('lam','V0',('pair',('h',0),('h',0))))
lines=['set_option autoImplicit false','set_option linter.unusedVariables false','set_option warningAsError true']
for i,(_,g,p) in enumerate(unique.values()):
 aa=' '.join(sorted(atoms(g)-{F}));lines.append(f'theorem R11_proof_{i} ({aa} : Prop) : {ns["lean_formula"](g)} := {ns["lean_term"](p,())}')
(P/'R11-verified-terms.lean').write_text('\n'.join(lines)+'\n')
out={'second_checker_source_sha256':hashlib.sha256((R/'stem_independent_panel.py').read_bytes()).hexdigest(),'reference_certificates_checked':cert,'negative_countermodels_checked':negative,'search_and_compiler_proof_terms_checked':proof_count,'unique_formula_term_pairs':len(unique),'mutated_controls_rejected':2,'lean_export_theorems':len(unique),'lean_kernel_executed':False,'lean_limitation':'No Lean executable found in current environment; export is not a Lean kernel verification claim. All terms independently checked by strict source type kernel with explicit atom vocabulary extension.','by_arm':summ}
(P/'second-verifier-results.json').write_text(json.dumps(out,indent=2));print({k:v for k,v in out.items() if k!='by_arm'})
