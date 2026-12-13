"""Learn bounded inverse procedures, with independent Lean and promotion gates.

Only development sees reference polynomials. Promotion compares both policies on
fresh tasks. The final audit is read-only. Only instruction sequences enter
search, while the development proof material remains available for inspection.
"""

from dataclasses import asdict, dataclass, replace
from itertools import islice
import json
from pathlib import Path
from time import monotonic_ns

from ._inverse import assemble
from .api import discover, replay
from .lean_identity import render_identity, verify_identity
from .operation_memory import _bounded
from .portfolio import DiscoveryBudget
from .proposers import _canonical_json, _problem_checkpoint_digest, _tuple_tree
from .representation_evolution import _digest, _preflight
from .self_improvement import Generation, _cpu


@dataclass(frozen=True)
class Source:
    variables: tuple
    procedure: tuple
    coefficients: tuple
    reference: tuple
    source_sha256: str

    @property
    def program(self):
        return assemble(self.procedure, self.coefficients, self.variables)

    def proof_text(self):
        return render_identity(self.program, self.reference, self.variables)


@dataclass(frozen=True)
class Library:
    sources: tuple[Source, ...] = ()
    seen: tuple = ()

    def options(self, problem, *, expand=True, nodes=3):
        recipes = [s.procedure for s in self.sources if len(s.variables) == len(problem.variable_names)]
        return dict(procedures=recipes, expand=expand, nodes=nodes)

    def _record(self):
        return dict(schema=1, **asdict(self))

    @property
    def digest(self):
        return _digest(self._record())

    def save(self, path):
        Path(path).write_text(_canonical_json(self._record()), encoding="utf-8")
        return self.digest


def load(path, expected_digest):
    """Check a separately pinned archive and reprove every instantiated identity."""
    with Path(path).open("rb") as stream:
        raw = stream.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("library too large")
    obj = json.loads(raw)
    if (_digest(obj) != expected_digest or obj["schema"] != 1
            or len(obj["sources"]) > 16 or len(obj["seen"]) > 32768):
        raise ValueError("invalid or unpinned library")
    library = Library(tuple(Source(**{k: _tuple_tree(v) for k, v in row.items()})
                            for row in obj["sources"]), tuple(obj["seen"]))
    if library.digest != expected_digest:
        raise ValueError("noncanonical library")
    for src in library.sources:
        _bounded(src.reference, src.variables)
        check = verify_identity(src.program, src.reference, src.variables)
        if check["status"] != "VERIFIED" or check["source_sha256"] != src.source_sha256:
            raise ValueError("unverified library source")
    return library


def _trial(task, library, budget, nodes, expand=True):
    train, evidence = task.training, task.evidence
    result = discover(train, budget, evidence, strategy="inverse",
                      options=library.options(train, expand=expand, nodes=nodes))
    if result.queries or result.status not in {
            "VALIDATED", "VALIDATION_FAILED", "NO_FIT", "UNRESOLVED_BUDGET", "REFUTED"}:
        raise RuntimeError(f"incomplete inverse trial {train.problem_id} ({result.status})")
    if result.status == "VALIDATED" and not replay(train, evidence, result.certificate, result.digest):
        raise RuntimeError("inverse replay failed")
    params = result.candidate["parameters"] if result.candidate else {}
    row = dict(task=train.problem_id, status=result.status,
               work=dict(result.trace)["inverse_work"], reused_steps=params.get("reused_steps", 0),
               receipt=_digest([_problem_checkpoint_digest(train), _problem_checkpoint_digest(evidence.holdout),
                                evidence.reference, result.status, result.candidate, result.validation]))
    return row, result


def _develop(tasks, parent, budget, nodes):
    sources = []
    rows = []
    for task in tasks:
        row, result = _trial(task, parent, budget, nodes)
        rows.append(row)
        if result.status != "VALIDATED" or not result.validation["proof"]:
            continue
        variables = task.training.variable_names
        params = result.candidate["parameters"]
        recipe = _tuple_tree(params["procedure"])
        if (len(sources) + len(parent.sources) >= 16
                or any(s.procedure == recipe and len(s.variables) == len(variables)
                       for s in (*sources, *parent.sources))):
            continue
        reference = _tuple_tree(task.evidence.reference)
        proof = verify_identity(result.candidate["program"], reference, variables)
        row["lean"] = proof
        if proof["status"] == "VERIFIED":
            sources.append(Source(variables, recipe, tuple(params["coefficients"]),
                                  reference, proof["source_sha256"]))
    return replace(parent, sources=tuple(sources) + parent.sources), rows


def _evaluate(tasks, library, budget, nodes, expand=True):
    start = _cpu()
    rows = [_trial(t, library, budget, nodes, expand)[0] for t in tasks]
    return dict(rows=rows, solved=sum(r["status"] == "VALIDATED" for r in rows),
                work=sum(r["work"] for r in rows), cpu_us=_cpu()-start)


def _compare(before, after):
    shared = wins = losses = initial_work = final_work = 0
    for a, b in zip(before["rows"], after["rows"], strict=True):
        if a["task"] != b["task"]:
            raise ValueError("unpaired comparison")
        x, y = a["status"] == "VALIDATED", b["status"] == "VALIDATED"
        wins += y and not x
        losses += x and not y
        if x and y:
            shared += 1
            initial_work += a["work"]
            final_work += b["work"]
    return dict(shared=shared, wins=wins, losses=losses,
                initial_shared_work=initial_work, final_shared_work=final_work)


def _promote(before, after):
    pair = _compare(before, after)
    return (not pair["losses"] and (pair["wins"] > 0 or
            (pair["shared"] > 0 and after["work"] < before["work"]
             and pair["final_shared_work"] < pair["initial_shared_work"])))


def evolve(generations, audit, *, budget=DiscoveryBudget(), nodes=3, prior=Library(), audit_work=None):
    """Return a frozen library and measurements. Resume only from a trusted library."""
    wall, cpu = monotonic_ns(), _cpu()
    rounds = tuple(Generation(tuple(islice(g.development, 513)), tuple(islice(g.promotion, 513)))
                   for g in islice(generations, 11))
    audit = tuple(islice(audit, 513))
    seen = _preflight(rounds, audit, prior.seen)
    for group in rounds:
        if any(t.evidence.reference is None for t in group.development):
            raise ValueError("development requires reference identities")
    for split in [audit, *(s for g in rounds for s in (g.development, g.promotion))]:
        if any(t.evidence.tolerance for t in split):
            raise ValueError("inverse evolution requires exact evidence")
    budget = replace(budget, max_queries=0, max_refinements=0)
    if audit_work is not None and (type(audit_work) is not int or not 1 <= audit_work < budget.domain_work):
        raise ValueError("the restricted audit requires a smaller positive work limit")
    checkpoints, history = [prior], []
    for group in rounds:
        parent = checkpoints[-1]
        # The cold arm is measured for comparison only. Its solutions are
        # never candidates for the memory arm or its promotion gate.
        cold = _evaluate(group.development, Library(), budget, nodes)
        start = _cpu()
        proposal, rows = _develop(group.development, parent, budget, nodes)
        development_cpu = _cpu() - start
        before = _evaluate(group.promotion, parent, budget, nodes)
        after = _evaluate(group.promotion, proposal, budget, nodes)
        accepted = proposal != parent and _promote(before, after)
        checkpoints.append(proposal if accepted else parent)
        history.append(dict(development=rows, development_cpu_us=development_cpu,
                            cold=cold, before=before, after=after, promoted=accepted,
                            sources=len(checkpoints[-1].sources)))
    final = replace(checkpoints[-1], seen=tuple(seen))
    training_cpu = _cpu()-cpu
    curve = [_evaluate(audit, library, budget, nodes) for library in checkpoints]
    transfer = _evaluate(audit, final, budget, nodes, expand=False)
    restricted = None
    if audit_work is not None:
        cap = replace(budget, domain_work=audit_work)
        initial = _evaluate(audit, prior, cap, nodes)
        learned = _evaluate(audit, final, cap, nodes)
        restricted = dict(work_limit=audit_work, initial=initial, final=learned,
                          comparison=_compare(initial, learned))
    return final, dict(library_digest=final.digest, prior_digest=prior.digest,
                       budget=asdict(budget), nodes=nodes, history=history,
                       audit=dict(curve=curve, transfer_only=transfer, restricted=restricted,
                                  comparison=_compare(curve[0], curve[-1])),
                       training_cpu_us=training_cpu, total_cpu_us=_cpu()-cpu,
                       wall_us=(monotonic_ns()-wall)//1000)
