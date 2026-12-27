"""Independent strict replay of compact R11 proof evidence; no learned model dependency."""
import gzip, json, hashlib
from pathlib import Path
from proof_core import tuple_tree, atoms, F, I, infer
import stem_independent_panel as ind
P=Path(__file__).parent
ledger=json.loads(gzip.decompress((P/'proof-ledger.json.gz').read_bytes()))
ref=json.loads((P/'second-verifier-results.json').read_text())
assert hashlib.sha256((P/'stem_independent_panel.py').read_bytes()).hexdigest()==ref['second_checker_source_sha256']
seen=set(); refs=proofs=0
for row in ledger['proofs']:
 g,t=tuple_tree(row['formula']),tuple_tree(row['term'])
 assert (g,t) not in seen;seen.add((g,t))
 ind.ATOMS=tuple(sorted(atoms(g)-{F}))
 assert infer(t)==g and ind.check_proof(g,t)
 refs+=row['reference_occurrences'];proofs+=row['search_occurrences']
for row in ledger['negative_countermodels']:
 g=tuple_tree(row['formula']);ind.ATOMS=tuple(sorted(atoms(g)-{F}));assert ind.verify_model(g,row['countermodel'])
g=I('V0','V0');ind.ATOMS=('V0',)
assert not ind.check_proof(g,('lam','V0',('h',1)))
assert not ind.check_proof(g,('lam','V0',('pair',('h',0),('h',0))))
assert len(seen)==ref['unique_formula_term_pairs'] and refs==ref['reference_certificates_checked'] and proofs==ref['search_and_compiler_proof_terms_checked']
assert len(ledger['negative_countermodels'])==ref['negative_countermodels_checked'] and ledger['by_arm']==ref['by_arm']
print(json.dumps({'unique_formula_term_pairs':len(seen),'reference_occurrences':refs,'search_occurrences':proofs,'invalid_countermodels':len(ledger['negative_countermodels']),'mutated_controls_rejected':2,'lean_kernel_executed':False},indent=2))
