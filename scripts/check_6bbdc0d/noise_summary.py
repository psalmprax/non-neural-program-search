"""One line per scenario from the outputs of noise_adapters.py.

Usage: noise_summary.py RESULT_DIR [OUT.json]

Reads RESULT_DIR/<state>[_<N>_seeds]_<adapter>.json, where the state is as_found (commit 6bbdc0d),
before (commit e994cf5), after, or after_rule_on_adjudication_only (the ablation of noise_adapters.py),
and prints for each scenario: runs, runs with anything validated,
runs in which the planted support is validated, runs in which it is the only one validated, validated
supports that add terms to the planted one, other validated supports, and how many candidates the
term rule turned away at adjudication and at the stability splits.
"""
import sys, os, json, collections
directory = sys.argv[1]
ADAPTERS = ("dynamics", "reaction_network", "population", "materials")
table = []
for name in sorted(os.listdir(directory)):
    adapter = next((a for a in ADAPTERS if name.endswith(f"_{a}.json")), None)
    if adapter is None:
        continue
    label = name[: -len(f"_{adapter}.json")]
    for row in json.load(open(os.path.join(directory, name)))[adapter]:
        planted = "runs_with_planted_validated" in row
        entry = {"state": label, "adapter": adapter, "scenario": row["scenario"], "runs": row["runs"],
                 "runs_ending_in_an_error": row["runs_ending_in_an_error"],
                 "candidates_ending_in_an_adapter_error": row["candidates_ending_in_an_adapter_error"],
                 "runs_with_nothing_proposed": sum(n == 0 for n in row["proposed_per_run"]),
                 "runs_with_anything_validated": row["runs_with_anything_validated"],
                 "runs_with_planted_validated": row["runs_with_planted_validated"] if planted else None,
                 "runs_with_only_planted_validated": row["runs_with_only_planted_validated"] if planted else None,
                 "validated_planted_plus_extra_terms": row["validated_planted_plus_extra_terms"] if planted else None,
                 "validated_other": row["validated_other"] if planted else sum(row["validated_per_run"]),
                 "validated_per_run_min_max": [min(row["validated_per_run"]), max(row["validated_per_run"])],
                 "turned_away_by_the_term_rule_at_adjudication": row["turned_away_by_the_term_rule_at_adjudication"],
                 "turned_away_by_the_term_rule_at_stability": row["turned_away_by_the_term_rule_at_stability"]}
        others = collections.Counter(s for r in row["per_seed"] for s in r["validated_supports"])
        entry["validated_supports"] = dict(others)
        table.append(entry)
order = {"as_found": 0, "before": 1, "after": 2}
table.sort(key=lambda e: (ADAPTERS.index(e["adapter"]), e["scenario"], e["runs"], order[e["state"].split("_")[0] if not e["state"].startswith("as_found") else "as_found"]))
print(f"{'adapter':17s}{'scenario':80s}{'state':22s}{'runs':>5s}{'any':>5s}{'planted':>8s}{'alone':>6s}{'+terms':>7s}{'other':>6s}{'adj':>5s}{'stab':>5s}")
for e in table:
    show = lambda v: "-" if v is None else str(v)
    print(f"{e['adapter']:17s}{e['scenario'][:79]:80s}{e['state']:22s}{e['runs']:5d}{e['runs_with_anything_validated']:5d}"
          f"{show(e['runs_with_planted_validated']):>8s}{show(e['runs_with_only_planted_validated']):>6s}"
          f"{show(e['validated_planted_plus_extra_terms']):>7s}{show(e['validated_other']):>6s}"
          f"{e['turned_away_by_the_term_rule_at_adjudication']:5d}{e['turned_away_by_the_term_rule_at_stability']:5d}")
if len(sys.argv) > 2:
    json.dump(table, open(sys.argv[2], "w"), indent=1)
