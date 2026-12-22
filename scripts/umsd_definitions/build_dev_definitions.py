"""Run one definition-discovery cycle on the development corpus and emit the Lean definition path for CI.

Writes, into --output-dir (formal/umsd-lean/UmsdLean in CI):
  GeneratedDevDefinitionsCandidate.lean   the corpus's signature and axioms as a candidate structure (lean_import)
  GeneratedDevDefinitions.lean            the cycle's admitted definitions as defs, each with its rfl equation
  DevDefinitionsAudit.lean                one #print axioms line per declaration (not imported by the library)
and prints the admitted definitions. The development corpus is written for tests; this is not a study.

    PYTHONPATH=src python3 scripts/umsd_definitions/build_dev_definitions.py --output-dir formal/umsd-lean/UmsdLean
"""
import argparse
import copy
import hashlib
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import definition_mdl as D  # noqa: E402
from holdout_tiers import parse_formula  # noqa: E402
from umsd.lean_import import render_definitions_module, render_lean_module  # noqa: E402

CORPUS = os.path.join(ROOT, "src", "fixtures", "umsd_definition_dev_corpus_v0.json")
TEMPLATE = os.path.join(ROOT, "src", "fixtures", "umsd_gen_posthoc_square_commutation_v1.json")


def body_term(p, params):
    if p[0] == "hole":
        return {"variable": params[p[1]]}
    if p[0] == "const":
        return {"constant": p[1]}
    return {"apply": {"symbol": p[1], "arguments": [body_term(a, params) for a in p[2]]}}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    corpus_bytes = open(CORPUS, "rb").read()
    corpus = json.loads(corpus_bytes)
    candidate = copy.deepcopy(json.load(open(TEMPLATE))["candidates"][0])
    candidate["candidate_id"] = "GEN-DEFINITION-DEV-CORPUS-000"
    candidate["candidate_status"] = "KNOWN_REFERENCE_CONTROL"
    candidate["definition"]["name"] = "Definition-discovery development corpus (semigroup signature)"
    candidate["axioms"][0]["formula"] = corpus["axioms"][0]
    sha = hashlib.sha256(corpus_bytes).hexdigest()
    statements = [parse_formula(f) for f in corpus["corpora"]["source"]]
    cycle = D.run_cycle(statements, [], D.MODEL_A, 1)
    defs = []
    for d in cycle["live"]:
        params = [f"x{i + 1}" for i in range(len(D.holes(d.body)))]
        defs.append({"id": d.name, "parameters": params, "body": body_term(d.body, params)})
    if not defs:
        raise SystemExit("the development cycle admitted no definition: nothing to emit")
    os.makedirs(args.output_dir, exist_ok=True)
    with open(os.path.join(args.output_dir, "GeneratedDevDefinitionsCandidate.lean"), "w") as f:
        f.write(render_lean_module([candidate], sha))
    module, audit = render_definitions_module(candidate, defs, "UmsdLean.GeneratedDevDefinitionsCandidate",
                                              "UmsdLean.GeneratedDevDefinitions", sha)
    with open(os.path.join(args.output_dir, "GeneratedDevDefinitions.lean"), "w") as f:
        f.write(module)
    with open(os.path.join(args.output_dir, "DevDefinitionsAudit.lean"), "w") as f:
        f.write(audit)
    print(json.dumps([{"id": d["id"], "parameters": d["parameters"]} for d in defs]))


if __name__ == "__main__":
    main()
