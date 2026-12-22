"""Transfer of definitions to corpora they were not built from (docs/umsd_definition_discovery_v0.1.md, sections 5
and 9).

A provisionally admitted definition must also lower ΔDL (its own declaration cost included) on two corpora disjoint
from the one it came from. Passing admits it; failing retires it and records the failure against the generation
strategy that produced it, in an append-only hash-chained ledger (src/skeleton_store.py's chain). Transfer below 20%
over three cycles kills the loop: the vocabulary is not generalizing, it is renaming.
"""
from __future__ import annotations

from collections import Counter

import definition_mdl as D
from skeleton_store import SkeletonStore, read


class TransferError(ValueError):
    pass


def check_disjoint(source: list[tuple], targets: list[list[tuple]]) -> None:
    """The target corpora share no statement (up to alpha-equivalence) with the source or with each other."""
    seen = {D.alpha_key(f) for f in source}
    for i, corpus in enumerate(targets):
        keys = {D.alpha_key(f) for f in corpus}
        if keys & seen:
            raise TransferError(f"target corpus {i} shares {len(keys & seen)} statement(s) with an earlier corpus")
        seen |= keys


def transfer(defn: D.Definition, source: list[tuple], targets: list[list[tuple]], m: D.CostModel) -> dict:
    if len(targets) != 2:
        raise TransferError("transfer needs exactly two target corpora")
    check_disjoint(source, targets)
    cand = D.Candidate(defn.body, strategy=defn.strategy)
    per = []
    for corpus in targets:
        ddl, rewritten, _ = D.delta_dl(cand, defn.name, corpus, m)
        per.append({"delta_dl": ddl, "users": sum(1 for f, g in zip(corpus, rewritten) if f != g)})
    passed = all(p["delta_dl"] < 0 for p in per)
    return {"definition": defn.name, "strategy": defn.strategy, "targets": per, "transferred": passed}


class StrategyLedger:
    """Append-only, hash-chained record of transfer outcomes per generation strategy."""

    def __init__(self, path: str):
        self.path = path
        self.store = SkeletonStore(path)

    def record(self, cycle: int, outcome: dict) -> None:
        self.store.append({"event": "transfer", "cycle": cycle, **outcome})

    def failures_by_strategy(self) -> Counter:
        return Counter(e["strategy"] for e in read(self.path) if e.get("event") == "transfer"
                       and not e["transferred"])

    def rates(self) -> list[float]:
        by_cycle: dict[int, list[bool]] = {}
        for e in read(self.path):
            if e.get("event") == "transfer":
                by_cycle.setdefault(e["cycle"], []).append(bool(e["transferred"]))
        return [sum(v) / len(v) for _, v in sorted(by_cycle.items())]


def apply_transfer(live: list[D.Definition], source: list[tuple], targets: list[list[tuple]], m: D.CostModel,
                   ledger: StrategyLedger, cycle: int) -> dict:
    """Run transfer for every provisional definition: pass admits, failure retires; returns the cycle's rate and
    whether the kill criterion now holds."""
    results = []
    for d in live:
        if d.status != "PROVISIONAL":
            continue
        r = transfer(d, source, targets, m)
        d.status = "ADMITTED" if r["transferred"] else "RETIRED"
        ledger.record(cycle, r)
        results.append(r)
    rate = sum(r["transferred"] for r in results) / len(results) if results else None
    return {"results": results, "rate": rate, "kill": D.kill(ledger.rates())}
