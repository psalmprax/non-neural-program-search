"""How often do the C library's maths routines give a different last bit with and without fused multiply-add?

Usage: maths_routines.py            (parent: runs itself twice and compares)
On glibc for x86-64 the environment variable GLIBC_TUNABLES=glibc.cpu.hwcaps=-FMA,-FMA4 makes the library use its
routines that do not rely on fused multiply-add. The parent runs the same 300,000 arguments through each function in
both settings and counts the results that differ. On a machine without such routines the counts are all zero.
"""
import math, os, random, struct, subprocess, sys

FUNCTIONS = ("exp", "log", "log2", "log1p", "erfc", "erf", "sin", "cos", "sqrt", "pow", "random.gauss", "random.betavariate")

def values():
    rng = random.Random(1)
    args = [rng.uniform(-30, 30) for _ in range(300000)]
    pos = [abs(a) + 1e-9 for a in args]
    return {
        "exp": [math.exp(a) for a in args], "log": [math.log(a) for a in pos], "log2": [math.log2(a) for a in pos],
        "log1p": [math.log1p(a) for a in pos], "erfc": [math.erfc(a / 5) for a in args], "erf": [math.erf(a / 5) for a in args],
        "sin": [math.sin(a) for a in args], "cos": [math.cos(a) for a in args], "sqrt": [math.sqrt(a) for a in pos],
        "pow": [math.pow(a, 0.37) for a in pos],
        "random.gauss": [random.Random(i).gauss(0, 1) for i in range(300000)],
        "random.betavariate": [random.Random(i).betavariate(2.5, 7.0) for i in range(300000)],
    }

if len(sys.argv) > 1 and sys.argv[1] == "child":
    table = values()
    sys.stdout.buffer.write(b"".join(struct.pack("<d", v) for name in FUNCTIONS for v in table[name]))
    sys.exit(0)

def run(tunables):
    out = subprocess.run([sys.executable, "-I", __file__, "child"], capture_output=True,
                         env=dict(os.environ, GLIBC_TUNABLES=tunables), check=True).stdout
    return struct.unpack(f"<{len(out) // 8}d", out)

plain, other = run(""), run("glibc.cpu.hwcaps=-FMA,-FMA4")
print(f"{'function':20s} {'results that differ':>20s}  largest relative difference")
for index, name in enumerate(FUNCTIONS):
    a = plain[index * 300000:(index + 1) * 300000]
    b = other[index * 300000:(index + 1) * 300000]
    gaps = [abs(x - y) / abs(x) for x, y in zip(a, b) if x != y]
    print(f"{name:20s} {len(gaps):8d} of 300,000  {max(gaps) if gaps else 0.0:.1e}")
