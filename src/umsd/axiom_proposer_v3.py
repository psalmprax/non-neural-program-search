"""Axiom proposer version 0.3: version 0.2's term-pair enumerator with the standing adversary in the loop.

Version 0.2 (umsd.axiom_proposers.propose_pairwise) proposes every law of its grammar that holds in the training
tables. Version 0.3 is also given the axioms the tables were drawn from, asks the adversary (holdout_tiers.search) to
refute each proposal under those axioms, drops what is refuted, adds the countermodels to the training tables and
proposes again, for at most ROUNDS rounds. Whatever is refuted in the last round is dropped too, so no admitted law
has a countermodel that the adversary found. An admission is a survival at the stated budget, never a proof.
"""
from __future__ import annotations

from typing import Any, Callable

import holdout_tiers as H
from umsd import axiom_proposers as P

ROUNDS = 5
MAX_CARRIER = 12                                     # the proposer's own limit on training tables


def corpus_of(tables: list[tuple[int, tuple]], operation: str = "mul") -> dict[str, Any]:
    """Training tables as a validated observation corpus (the format needs one held-out table; the one-element
    algebra, which satisfies every law, is a placeholder and is never used)."""
    if len(tables) < 2:
        raise P.AxiomProposerError("at least two training tables are required")
    ex = [{"id": f"TR-{i:03d}", "partition": "train", "carrier_size": n, "operation_table": list(t)}
          for i, (n, t) in enumerate(tables)]
    ex.append({"id": "HO-PLACEHOLDER", "partition": "heldout", "carrier_size": 1, "operation_table": [0]})
    return P.validate_observation_corpus({
        "schema_id": P.OBSERVATION_SCHEMA_ID, "schema_version": P.OBSERVATION_SCHEMA_VERSION, "corpus_id": "V3",
        "operation": {"symbol_id": operation, "arity": 2}, "examples": ex})


def propose_v2(tables: list[tuple[int, tuple]]) -> dict[str, Any]:
    out = P.propose_pairwise(corpus_of(tables))
    if not out["complete"]:
        raise P.AxiomProposerError(f"the proposer stopped early: {out['stop_reason']}")
    return {"admitted": [p["formula"] for p in out["proposals"]], "pair_checks": out["pair_checks"]}


def propose_v3(axioms: list[tuple[str, tuple]], tables: list[tuple[int, tuple]], l3_seeds, *,
               binary: str = H.DEFAULT_ADVGEN, budgets: dict = H.BUDGETS, rounds: int = ROUNDS,
               search: Callable = H.search) -> dict[str, Any]:
    """axioms: (id, parsed formula) pairs over one binary operation "mul"; tables: (size, table) models of them."""
    sig = H.Signature((("mul", 2),))
    for n, t in tables:
        if not all(H.holds(f, {"mul": tuple(t)}, n) for _, f in axioms):
            raise P.AxiomProposerError("a training table is not a model of the axioms")
    tables = [(n, tuple(t)) for n, t in tables]
    survived: dict[str, str] = {}                    # formula digest -> search status; searched once, not again
    refuted: dict[str, dict] = {}
    log = []
    for r in range(1, rounds + 1):
        proposals = propose_v2(tables)["admitted"]
        fresh: list[tuple[int, tuple]] = []
        searches = dropped = 0
        for f in proposals:
            k = P._formula_digest(f)
            if k in survived:
                continue
            parsed = H.parse_formula(f)
            if any(not H.holds(parsed, {"mul": t}, n) for n, t in fresh):
                dropped += 1                         # refuted by a countermodel found earlier in this round
                refuted[k] = {"level": "earlier countermodel", "round": r}
                continue
            res = search(H.Conjecture("V3", k, sig, tuple(axioms), parsed), l3_seeds, binary, budgets)
            searches += 1
            if res["refuted"]:
                w = res["witness"]
                refuted[k] = {"level": w["level"], "n": w["n"], "round": r}
                if w["n"] <= MAX_CARRIER:
                    fresh.append((w["n"], tuple(w["structure"]["mul"])))
            else:
                survived[k] = res["status"]
        log.append({"round": r, "proposals": len(proposals), "searches": searches,
                    "refuted_by_earlier": dropped, "countermodels": len(fresh)})
        if not fresh and not any(P._formula_digest(f) in refuted for f in proposals):
            break
        tables += fresh
    admitted = [f for f in proposals if P._formula_digest(f) not in refuted]
    return {"admitted": admitted, "rounds": log, "tables": tables, "refuted": refuted,
            "statuses": {k: survived[k] for k in (P._formula_digest(f) for f in admitted)}}
