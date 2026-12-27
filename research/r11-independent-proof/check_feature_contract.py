"""Cross-check standalone 59 features against exact pure source functions.
AST extracts only pure definitions, no Torch imports or model code execution.
"""
from pathlib import Path
import ast,types,itertools,json,random,hashlib
from proof_core import *
P=Path(__file__).parent;src=P.parent/'axiom-ir-gtc/benchmarks/stem_cost_ranker.py'
tree=ast.parse(src.read_text());names={'size','depth','atoms','closure','children','shape','facts','features','tier'}
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
ns={'TYPES':TYPES,'t':types.SimpleNamespace(ctor=ctor,FALSE=F)}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(src),'exec'),ns)
rows=json.loads((P/'holdout-proofs.json').read_text())['rows'];rng=random.Random(1172999);count=0
for r in rows:
 g=tuple_tree(r['formula']);ctx=()
 while ctor(g,'I') and len(ctx)<10:
  ctx+= (g[1],);g=g[2]
  for a in actions(ctx,g):
   z=tuple(ns['features'](ctx,g,a));assert z==features(ctx,g,a),(r['id'],a,z,features(ctx,g,a));assert ns['tier'](a)==tier(a);count+=1
out={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256((P/'holdout-proofs.json').read_bytes()).hexdigest(),'feature_vectors_exactly_equal':count,'features_per_vector':59,'scope':'pure source definition extraction for exact feature contract; no Torch dependency or model execution'}
(P/'feature-contract-results.json').write_text(json.dumps(out,indent=2));print(out)
