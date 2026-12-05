"""Does a compiler already do what the peephole pass and the e-graph do on their eight benchmark programs?

Each hand-written input program and each program the superoptimizer returned (results/peephole_superopt.json) is
written out as a C function on uint64_t, compiled with `clang -O2` to LLVM IR, and the instructions of the function
are counted. If clang brings the hand-written program down to as few instructions as it needs for the superoptimizer's
output, the rewrite was within the compiler's reach.

    python3 src/superopt_vs_clang.py        # results/superopt_vs_clang.json

Counts are IR instructions without the return. One vocabulary line can be two IR instructions (ANDN is a NOT and an
AND); an intrinsic call (llvm.ctpop.i64, llvm.abs.i64) is one. Exploratory; one compiler, one version, one flag.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
RES = os.path.join(HERE, "..", "results")

import peephole_superopt as PS  # noqa: E402
import voc_b64 as V  # noqa: E402

C = {
    "NOT": "~{0}", "NEG": "(0 - {0})", "SHL1": "({0} << 1)", "SHR1": "({0} >> 1)", "SHR2": "({0} >> 2)", "SHR4": "({0} >> 4)",
    "SHR56": "({0} >> 56)", "SAR63": "(uint64_t)((int64_t){0} >> 63)", "AND1": "({0} & 1)",
    "AND55": "({0} & 0x5555555555555555ULL)", "AND33": "({0} & 0x3333333333333333ULL)", "AND0F": "({0} & 0x0F0F0F0F0F0F0F0FULL)",
    "MUL01": "({0} * 0x0101010101010101ULL)", "AND": "({0} & {1})", "OR": "({0} | {1})", "XOR": "({0} ^ {1})",
    "ANDN": "({0} & ~{1})", "ADD": "({0} + {1})", "SUB": "({0} - {1})",
}


def to_c(prog, nin, name="f"):
    v = [f"x{i}" for i in range(nin)]
    body = []
    for k, (f, args) in enumerate(prog):
        body.append(f"  uint64_t t{k} = {C[V.NAMES[f]].format(*[v[a] for a in args])};")
        v.append(f"t{k}")
    return ("#include <stdint.h>\n" + f"uint64_t {name}(" + ", ".join(f"uint64_t x{i}" for i in range(nin)) + ") {\n"
            + "\n".join(body) + f"\n  return {v[-1]};\n}}\n")


def parse(text, nin):
    """'t0 = XOR(x1, x0); t1 = ...' (superopt.text) back to a program"""
    prog = []
    for line in text.split(";"):
        m = re.match(r"\s*t\d+ = (\w+)\((.*)\)\s*$", line)
        args = tuple(int(a[1:]) if a[0] == "x" else nin + int(a[1:]) for a in (x.strip() for x in m.group(2).split(",")))
        prog.append((V.NAMES.index(m.group(1)), args))
    return prog


def clang_ir(c_src):
    ir = subprocess.run(["clang", "-O2", "-S", "-emit-llvm", "-x", "c", "-", "-o", "-"], input=c_src, text=True,
                        capture_output=True, check=True).stdout
    body = ir[ir.index("define "):]
    body = body[:body.index("\n}")]
    ins = [ln.strip() for ln in body.splitlines()[1:] if ln.strip() and not ln.strip().startswith("ret ")]
    return len(ins), [re.sub(r"^%\S+ = (tail )?", "", ln).split(" ")[0] if "call" not in ln else re.search(r"@(llvm\.[\w.]+)", ln).group(1)
                      for ln in ins]


def main():
    done = json.load(open(os.path.join(RES, "peephole_superopt.json")))
    cases = [("nand_xor_circuit", 2, PS.real_nand_xor_circuit, done["ruler_and_egraph_dag"]["circuits"]),
             ("bitwise_mux_3in", 3, PS.real_bitwise_mux_3in, done["ruler_and_egraph_dag"]["circuits"]),
             ("shared_dag_bitwise", 3, PS.real_shared_dag_bitwise, done["ruler_and_egraph_dag"]["circuits"]),
             ("H2_popcount", 1, PS.naive_h2_popcount, done["peephole_algebraic_kernels"]),
             ("A1_avg_unsigned", 2, PS.real_avg_unsigned, done["peephole_algebraic_kernels"]),
             ("A2_abs_signed", 1, PS.real_abs_signed, done["peephole_algebraic_kernels"]),
             ("A3_half_adder_sum", 2, PS.real_half_adder_sum, done["peephole_algebraic_kernels"]),
             ("A4_hamming_swar", 2, PS.real_hamming_swar, done["peephole_algebraic_kernels"])]
    version = subprocess.run(["clang", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    rows = []
    for name, nin, fn, table in cases:
        naive, ours = fn(), parse(table[name]["text"], nin)
        n_naive, ops_naive = clang_ir(to_c(naive, nin))
        n_ours, ops_ours = clang_ir(to_c(ours, nin))
        rows.append({"program": name, "lines written by hand": len(naive), "lines after the superoptimizer": len(ours),
                     "clang -O2 on the hand-written program": n_naive, "clang -O2 on the superoptimizer's program": n_ours,
                     "clang alone reaches it": n_naive <= n_ours, "ir of the hand-written program": ops_naive,
                     "ir of the superoptimizer's program": ops_ours})
        print(f"{name:20s} by hand {len(naive):2d} -> superoptimizer {len(ours):2d} | clang -O2: by hand {n_naive:2d} {ops_naive} | ours {n_ours:2d} {ops_ours}")
    reached = sum(r["clang alone reaches it"] for r in rows)
    out = {"compiler": version, "flags": "-O2", "programs where clang alone reaches the size": reached, "programs": len(rows), "rows": rows}
    json.dump(out, open(os.path.join(RES, "superopt_vs_clang.json"), "w"), indent=1)
    print(f"{version}: clang -O2 alone reaches the superoptimizer's size on {reached} of {len(rows)}")


if __name__ == "__main__":
    main()
