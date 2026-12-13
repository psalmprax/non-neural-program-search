from dataclasses import replace
from pathlib import Path
import runpy
import shutil

import pytest

from scientia_x import DiscoveryBudget
from scientia_x import inverse_evolution as inv

BENCH = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/bench_inverse_evolution.py"))
LEAN = pytest.mark.skipif(shutil.which("lean") is None, reason="requires Lean 4")


@LEAN
def test_recursive_proofs_and_frozen_audit(tmp_path):
    archive = tmp_path / "memory.json"
    result = BENCH["run"](731929, archive, tmp_path)
    assert result["budget"]["max_queries"] == 0
    assert [g["sources"] for g in result["history"]] == [1, 2, 3]
    assert [g["development"][0]["reused_steps"] for g in result["history"]] == [0, 2, 3]
    audit = result["audit"]
    assert audit["comparison"]["shared"] == 10
    assert audit["restricted"]["comparison"]["wins"] == 10
    assert audit["transfer_only"]["rows"][-2]["status"] == "NO_FIT"
    learned = audit["curve"][-1]["rows"]
    assert learned[-2]["reused_steps"] == 2
    assert learned[-1]["status"] == "VALIDATION_FAILED"

    with pytest.raises(ValueError, match="unpinned"):
        inv.load(archive, "0"*64)
    library = inv.load(archive, result["library_digest"])
    for i, source in enumerate(reversed(library.sources), 1):
        assert (tmp_path/f"inverse_{i}.lean").read_text() == source.proof_text()
    with pytest.raises(ValueError, match="reused"):
        inv.evolve(*BENCH["suite"](731929), prior=library)
    # Even with a new pin, a different reconstructed polynomial has no proof.
    broken = replace(library.sources[0], reference=("const", 1))
    forged = inv.Library((broken,))
    with pytest.raises(ValueError, match="unverified"):
        inv.load(archive, forged.save(archive))


def test_lean_unavailable_keeps_library_empty(monkeypatch):
    rounds, audit = BENCH["suite"](1707)
    monkeypatch.setattr(inv, "verify_identity", lambda *args: {"status": "UNAVAILABLE"})
    library, run = inv.evolve(rounds[:1], audit[:1], nodes=5)
    trial = run["history"][0]["development"][0]
    assert trial["status"] == "VALIDATED" and trial["lean"]["status"] == "UNAVAILABLE"
    assert not library.sources and not run["history"][0]["promoted"]


def test_false_development_reference_cannot_refine_or_promote():
    rounds, audit = BENCH["suite"](157)
    task = rounds[0].development[0]
    wrong = replace(task, evidence=replace(task.evidence, reference=("const", 0)))
    generation = replace(rounds[0], development=(wrong,))
    lib, report = inv.evolve([generation], audit[:1], nodes=5)
    assert report["history"][0]["development"][0]["status"] == "REFUTED"
    assert not lib.sources


def test_disjoint_exact_tasks_only():
    rounds, audit = BENCH["suite"](901)
    with pytest.raises(ValueError, match="development-only"):
        inv.evolve(rounds, rounds[0].development)
    with pytest.raises(ValueError, match="reused"):
        inv.evolve(rounds, rounds[0].promotion)
    with pytest.raises(ValueError, match="requires reference"):
        inv.evolve([replace(rounds[0], development=audit[:1])], audit[1:])
    with pytest.raises(ValueError, match="smaller positive"):
        inv.evolve(rounds, audit, budget=DiscoveryBudget(domain_work=10), audit_work=11)


def test_promotion_rejects_lost_solutions_and_false_savings():
    def arm(*values):
        rows = [dict(task=i, status="VALIDATED" if x > 0 else "NO_FIT", work=abs(x))
                for i, x in enumerate(values)]
        return dict(rows=rows, work=sum(abs(x) for x in values))

    before = arm(15, -20, -40)
    assert not inv._promote(before, arm(-1, 1, 1))
    assert not inv._promote(before, arm(15, -1, -1))
    assert not inv._promote(before, arm(1, -100, -100))
    assert inv._promote(before, arm(14, -20, -40))
