"""Reproducible, synthetic nested integer laws with independent promotion and audit."""

import argparse
import json
from pathlib import Path
from random import Random

from scientia_x import DiscoveryProblem, Evidence
from scientia_x.inverse_evolution import evolve, load
from scientia_x.self_improvement import Generation, Task


def suite(seed):
    rng = Random(seed)
    used = set()
    domains = (("lots", "units", "extras"), ("height", "width", "border"),
               ("blocks", "lanes", "retries"))

    def task(tag, level, names, slope, *, development=False, alternate=False, shift=0):
        v, k, j, m = rng.sample(range(1, 31), 4)

        def law(a, b, c):
            y = k + (a*b+c)*(slope*c+v)
            if level >= 2:
                y = (b+c if alternate else a-b)*y - j
            if level >= 3:
                y = a*c*y + m
            return y

        def table(part, count, delta=0):
            rows, labels = [], []
            while len(rows) < count:
                xyz = tuple(rng.sample(range(3, 80), 3))
                key = tuple(sorted(xyz))
                if key in used:
                    continue
                used.add(key)
                rows.append(dict(zip(names, xyz)))
                labels.append(law(*xyz) + delta)
            return DiscoveryProblem(tag+part, names, tuple(rows), tuple(labels))

        reference = None
        if development:
            # Expanded inner polynomial, independently specified for Lean.
            a, b, c = (("var", n) for n in names)
            ab = ("mul", a, b)
            reference = ("add", ("const", k),
                         ("add", ("mul", ("const", slope),
                                  ("add", ("mul", ab, c), ("mul", c, c))),
                          ("mul", ("const", v), ("add", ab, c))))
            if level >= 2:
                reference = ("sub", ("mul", ("sub", a, b), reference), ("const", j))
            if level >= 3:
                reference = ("add", ("mul", ("mul", a, c), reference), ("const", m))
        return Task(table("", 16), Evidence(table("-test", 10, shift), reference=reference))

    rounds = tuple(Generation(
        (task(f"dev-{i}", i, ("a", "b", "c"), i+1, development=True),),
        tuple(task(f"promote-{i}-{s}", i, ("u", "v", "w"), s) for s in (5, -6))
    ) for i in range(1, 4))
    audit = [task(f"{names[0]}-{i}", i, names, s)
             for names, s in zip(domains, (7, -8, 9)) for i in range(1, 4)]
    # A new outer operation cannot be solved solely by running the library.
    audit.append(task("new-outer-factor", 2, domains[0], -11, alternate=True))
    audit.append(task("shifted-labels", 3, domains[1], 12, shift=1))
    return rounds, tuple(audit)


def domain_transfer(seed):
    """Learn from prism faces, then count edges by enumerating adjacency lists."""
    rng = Random(seed)
    used = set()

    def task(tag, names, count, reference=None):
        def table(part, n):
            rows, labels = [], []
            while len(rows) < n:
                xyz = tuple(rng.sample(range(3, 35), 3))
                key = tuple(sorted(xyz))
                if key in used:
                    continue
                used.add(key)
                rows.append(dict(zip(names, xyz)))
                labels.append(count(*xyz))
            return DiscoveryProblem(tag+part, names, tuple(rows), tuple(labels))
        return Task(table("", 16), Evidence(table("-test", 10), reference=reference))

    dims = ("width", "length", "height")
    w, l, h = (("var", n) for n in dims)
    faces = ("mul", ("const", 2), ("add", ("mul", w, h), ("mul", l, h)))
    prism = task("prism", dims, lambda x, y, z: sum(side*z for side in (x, y, x, y)), faces)
    wrap = task("padded", dims, lambda x, y, z: sum(side*(z+1) for side in (x, y, x, y)))

    def edges(a, b, c):
        # Left vertices in two groups point to every right vertex and
        # themselves. Include a separate directed edge between two extra nodes.
        arcs = {(-2, -1)}
        for src in range(a+b):
            arcs.add((src, src))
            arcs.update((src, dst) for dst in range(a+b, a+b+c))
        return len(arcs)

    groups = ("red", "blue", "green")
    graph = task("directed", groups, edges)
    layers = task("layered", groups, lambda a, b, c: (b+c)*edges(a, b, c))
    swapped = task("swapped", groups, lambda a, b, c: edges(c, b, a))
    library, result = evolve([Generation((prism,), (wrap,))], (graph, layers, swapped))
    audit = result["audit"]
    warm = audit["curve"][-1]["rows"]
    if (len(library.sources) != 1 or [r["status"] for r in audit["transfer_only"]["rows"]]
            != ["VALIDATED", "NO_FIT", "NO_FIT"] or audit["comparison"]["shared"] != 3
            or [r["reused_steps"] for r in warm] != [2, 2, 0]):
        raise RuntimeError("unexpected geometry-to-graph transfer")
    return result


def run(seed, archive=None, proof_dir=None):
    rounds, audit = suite(seed)
    library, result = evolve(rounds, audit, nodes=5, audit_work=64)
    result["seed"] = seed
    result["geometry_to_graph"] = domain_transfer(seed)
    history = result["history"]
    if len(library.sources) != 3 or not all(g["promoted"] for g in history):
        raise RuntimeError("expected three proof-backed promotions")
    for generation, reused in zip(history, (0, 2, 3)):
        row = generation["development"][0]
        if row["reused_steps"] != reused or row["lean"]["status"] != "VERIFIED":
            raise RuntimeError("failed recursive synthesis or proof")
    summary = result["audit"]
    pair = summary["comparison"]
    if (pair["shared"] != 10 or pair["losses"] or pair["wins"]
            or pair["initial_shared_work"] <= pair["final_shared_work"]
            or summary["transfer_only"]["solved"] != 9):
        raise RuntimeError("expected shared solutions and lower search work")
    restricted = summary["restricted"]
    if (restricted["comparison"]["wins"] != 10 or restricted["comparison"]["losses"]
            or restricted["initial"]["rows"][-1]["status"] != "UNRESOLVED_BUDGET"):
        raise RuntimeError("unexpected result under the smaller work limit")
    for arm in [*summary["curve"], summary["transfer_only"], restricted["final"]]:
        if arm["rows"][-1]["status"] != "VALIDATION_FAILED":
            raise RuntimeError("shifted control escaped")
    if archive:
        digest = library.save(archive)
        if load(archive, digest) != library:
            raise RuntimeError("library replay failed")
    if proof_dir:
        folder = Path(proof_dir)
        folder.mkdir(parents=True, exist_ok=True)
        for i, source in enumerate(reversed(library.sources), 1):
            (folder/f"inverse_{i}.lean").write_text(source.proof_text(), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=731929)
    parser.add_argument("--archive")
    parser.add_argument("--proof-dir")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
