"""Study 34, part 2: proof-carrying synthesis on seeded MBA tasks (src/mba_tasks.py), with superopt.py's loop
(search on examples with the study 29 engine, Z3 proof against the whole specification, counterexamples back).

    python src/run34.py dev SEED N [time=60]   development tasks  -> results/study34/dev_seed{SEED}.json
    python src/run34.py test                   the registered test (docs/prereg_study34.json); refuses to run unless
                                               the registration is committed  -> results/study34/test.json
    python src/run34.py reprove FILE           proves every returned program in FILE again with Z3

Arms: plain search (partner=0, lines in order) and partner lookup (partner=1, then shrunk by the plain search).
Every arm gets the same CPU budget per task, runs alone, and answers only with a program Z3 proved. clang -O2's LLVM
IR instruction count (superopt_vs_clang.clang_ir) is recorded for the specification, the planted target and each
proved program.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "results", "study34")
PREREG = os.path.join(ROOT, "docs", "prereg_study34.json")

import mba_tasks as M  # noqa: E402
import voc_b64 as V  # noqa: E402

# Every voc_b64 operation as C on uint64_t (test_run34.py checks each against voc_b64.apply).
C_OPS = {
    "NOT": "(~{0})", "NEG": "(0 - {0})", "INC": "({0} + 1)", "DEC": "({0} - 1)", "SHL1": "({0} << 1)",
    "SHR1": "({0} >> 1)", "SAR1": "(uint64_t)((int64_t){0} >> 1)", "SHR2": "({0} >> 2)", "SHR4": "({0} >> 4)",
    "SHR8": "({0} >> 8)", "SHR16": "({0} >> 16)", "SHR32": "({0} >> 32)", "SHR56": "({0} >> 56)",
    "SHR63": "({0} >> 63)", "SAR63": "(uint64_t)((int64_t){0} >> 63)", "AND1": "({0} & 1)",
    "AND55": "({0} & 0x5555555555555555ULL)", "AND33": "({0} & 0x3333333333333333ULL)",
    "AND0F": "({0} & 0x0F0F0F0F0F0F0F0FULL)", "MUL01": "({0} * 0x0101010101010101ULL)",
    "ISZERO": "(uint64_t)({0} == 0)", "AND": "({0} & {1})", "OR": "({0} | {1})", "XOR": "({0} ^ {1})",
    "ANDN": "({0} & ~{1})", "ADD": "({0} + {1})", "SUB": "({0} - {1})", "MUL": "({0} * {1})",
    "SHL_BY": "({0} << ({1} & 63))", "SHR_BY": "({0} >> ({1} & 63))",
    "SAR_BY": "(uint64_t)((int64_t){0} >> ({1} & 63))", "ULT": "(uint64_t)({0} < {1})",
    "SLT": "(uint64_t)((int64_t){0} < (int64_t){1})", "EQ": "(uint64_t)({0} == {1})",
}


def prog_to_c(prog, nin, name="f"):
    v = [f"x{i}" for i in range(nin)]
    body = []
    for k, (f, args) in enumerate(prog):
        body.append(f"  uint64_t t{k} = {C_OPS[V.NAMES[f]].format(*[v[a] for a in args])};")
        v.append(f"t{k}")
    return ("#include <stdint.h>\n" + f"uint64_t {name}(" + ", ".join(f"uint64_t x{i}" for i in range(nin))
            + ") {\n" + "\n".join(body) + f"\n  return {v[-1]};\n}}\n")


def clang_count(c_src):
    import superopt_vs_clang as SVC
    return SVC.clang_ir(c_src)[0]


def run_tasks(tasks, time_limit, arms=(("plain", False), ("partner", True))):
    import superopt
    import superopt_vs_clang as SVC
    solvers = {name: superopt.Superopt(partner=p) for name, p in arms}
    rows = []
    for t in tasks:
        row = {"id": t["id"], "nin": t["nin"], "target_lines": t["target_lines"], "target": t["target_text"],
               "spec_ops": t["spec_ops"], "clang_spec_ir": clang_count(t["c"]),
               "clang_target_ir": clang_count(prog_to_c(t["target"], t["nin"])), "arms": {}}
        for name, _ in arms:
            t0 = time.process_time()
            r = solvers[name].solve(t, time_limit=time_limit, seed=0)
            arm = {"status": r.get("status"), "program": r.get("program"), "lines": r.get("lines"),
                   "spent": round(r.get("spent", time.process_time() - t0), 4), "rounds": r.get("rounds"),
                   "found_by": r.get("found by"), "shortest": r.get("shortest")}
            if r.get("status") == "proved" and r.get("program"):
                arm["ir"] = clang_count(prog_to_c(SVC.parse(r["program"], t["nin"]), t["nin"]))
                arm["within_target"] = r["lines"] <= t["target_lines"]
            row["arms"][name] = arm
        rows.append(row)
        print(json.dumps({"id": row["id"], "target_lines": row["target_lines"], "clang_spec_ir": row["clang_spec_ir"],
                          **{n: (a["status"], a.get("lines"), a.get("ir"), a["spent"]) for n, a in row["arms"].items()}}),
              flush=True)
    return rows


def summarize(rows, arms=("plain", "partner")):
    out = {"tasks": len(rows)}
    for name in arms:
        arms_ = [r["arms"][name] for r in rows]
        proved = [a for a in arms_ if a["status"] == "proved"]
        out[name] = {"proved": len(proved), "within_target": sum(1 for a in proved if a.get("within_target")),
                     "cpu_s_median": sorted(a["spent"] for a in arms_)[len(arms_) // 2] if arms_ else None,
                     "beats_clang_ir": sum(1 for r in rows if r["arms"][name].get("ir") is not None
                                           and r["arms"][name]["ir"] < r["clang_spec_ir"]),
                     "ties_clang_ir": sum(1 for r in rows if r["arms"][name].get("ir") is not None
                                          and r["arms"][name]["ir"] == r["clang_spec_ir"])}
    out["clang_reaches_target_ir"] = sum(1 for r in rows if r["clang_spec_ir"] <= r["clang_target_ir"])
    return out


def _committed(path):
    rel = os.path.relpath(path, ROOT)
    dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=ROOT, capture_output=True, text=True).stdout
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True).returncode == 0
    return tracked and not dirty.strip()


def reprove(path):
    """Prove each returned program equal to its task's specification again, regenerating tasks from the seed."""
    import z3
    import superopt_vs_clang as SVC
    data = json.load(open(path))
    tasks = {t["id"]: t for t in M.make_tasks(data["seed"], data["n"])}
    counts = {"programs": 0, "unsat": 0, "other": 0}
    for row in data["rows"]:
        t = tasks[row["id"]]
        for arm in row["arms"].values():
            if arm["status"] != "proved":
                continue
            prog = SVC.parse(arm["program"], t["nin"])
            ctx = z3.Context()
            xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(t["nin"])]
            s = z3.Solver(ctx=ctx)
            s.set("timeout", 60000)
            s.add(M._target_z3(prog, xs) != t["z3"](*xs))
            counts["programs"] += 1
            counts["unsat" if str(s.check()) == "unsat" else "other"] += 1
    return counts


def main(argv):
    os.makedirs(RES, exist_ok=True)
    mode = argv[0] if argv else "dev"
    opts = dict(a.split("=", 1) for a in argv[1:] if "=" in a)
    if mode == "reprove":
        print(json.dumps(reprove(argv[1])))
        return
    if mode == "dev":
        seed, n = int(argv[1]), int(argv[2])
        tl = float(opts.get("time", 60))
        out = os.path.join(RES, f"dev_seed{seed}.json")
    elif mode == "test":
        if not os.path.exists(PREREG) or not _committed(PREREG):
            sys.exit("the registration docs/prereg_study34.json must be committed before the test tasks are made")
        reg = json.load(open(PREREG))
        seed, n, tl = reg["test_seed"], reg["test_tasks"], float(reg["cpu_seconds_per_task"])
        out = os.path.join(RES, "test.json")
    else:
        sys.exit(__doc__)
    t0 = time.time()
    tasks = M.make_tasks(seed, n)
    gen_s = time.time() - t0
    rows = run_tasks(tasks, tl)
    clang = subprocess.run(["clang", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    data = {"study": 34, "part": 2, "mode": mode, "seed": seed, "n": n, "cpu_seconds_per_task": tl,
            "skipped_unknown_at_generation": M.make_tasks.skipped, "generation_s": round(gen_s, 1),
            "compiler": clang, "summary": summarize(rows), "rows": rows}
    json.dump(data, open(out, "w"), indent=1)
    print(json.dumps(data["summary"]))


if __name__ == "__main__":
    main(sys.argv[1:])
