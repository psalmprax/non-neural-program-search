"""Transfer of definitions to corpora they were not built from (docs/umsd_definition_discovery_v0.1.md, sections 5
and 9).

A provisionally admitted definition must also lower ΔDL (its own declaration cost included) on two corpora disjoint
from the one it came from. Passing admits it; failing retires it and records the failure against the generation
strategy that produced it, in an append-only hash-chained ledger (src/skeleton_store.py's chain). Transfer below 20%
over three cycles kills the loop: the vocabulary is not generalizing, it is renaming.
"""
from __future__ import annotations

import ast
from collections import Counter

import os

import definition_mdl as D

from skeleton_store import SkeletonStore, read as read_store


def read(path: str) -> list:
    return read_store(path) if os.path.exists(path) else []


class TransferError(ValueError):
    pass


def check_disjoint(source: list[tuple], targets: list[list[tuple]], defs: dict[str, tuple] | None = None) -> None:
    """The target corpora share no statement with the source or with each other: compared with every definition
    expanded, up to variable names, quantifier order and the order of an equation's sides."""
    key = lambda f: D.statement_key(D.expand(f, defs or {}))
    seen = {key(f) for f in source}
    for i, corpus in enumerate(targets):
        keys = {key(f) for f in corpus}
        if keys & seen:
            raise TransferError(f"target corpus {i} shares {len(keys & seen)} statement(s) with an earlier corpus")
        seen |= keys


def transfer(defn: D.Definition, source: list[tuple], targets: list[list[tuple]], m: D.CostModel,
             defs: dict[str, tuple] | None = None) -> dict:
    if len(targets) != 2:
        raise TransferError("transfer needs exactly two target corpora")
    defs = {defn.name: defn.body, **(defs or {})}
    check_disjoint(source, targets, defs)
    cand = D.Candidate(defn.body, strategy=defn.strategy)
    per = []
    for corpus in targets:
        corpus = list({D.statement_key(g): g for g in (D.expand(f, defs) for f in corpus)}.values())   # each once
        ddl, rewritten, _ = D.delta_dl(cand, defn.name, corpus, m)
        per.append({"delta_dl": ddl, "users": sum(1 for f, g in zip(corpus, rewritten) if f != g)})
    passed = all(p["delta_dl"] < 0 for p in per)
    return {"definition": defn.name, "body": repr(defn.body), "strategy": defn.strategy, "targets": per,
            "transferred": passed}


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

    def rejected(self) -> set:
        """Bodies that failed transfer: run_cycle does not propose them again."""
        return {ast.literal_eval(e["body"]) for e in read(self.path) if e.get("event") == "transfer"
                and not e["transferred"]}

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
    defs = {d.name: d.body for d in live}
    for d in live:
        if d.status != "PROVISIONAL":
            continue
        r = transfer(d, source, targets, m, defs)
        d.status = "ADMITTED" if r["transferred"] else "RETIRED"
        ledger.record(cycle, r)
        results.append(r)
    rate = sum(r["transferred"] for r in results) / len(results) if results else None
    return {"results": results, "rate": rate, "kill": D.kill(ledger.rates())}
