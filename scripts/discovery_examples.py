"""Execute the public API examples and render their Markdown from the same code."""

import argparse
from contextlib import redirect_stdout
from inspect import getsource
from io import StringIO
from pathlib import Path
import sys
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "discovery_examples.md"
sys.path.insert(0, str(ROOT / "src"))


def examples():
    from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay

    def samples(name, xs, law):
        return DiscoveryProblem(name, ("x",), tuple({"x": x} for x in xs), tuple(map(law, xs)))

    budget = DiscoveryBudget(max_queries=0)

    # Fit x² + 1 without a reference equation.
    def shifted(x):
        return x*x + 1

    train = samples("fit", range(-2, 3), shifted)
    test = Evidence(samples("test", (10, 11, 12), shifted))
    result = discover(train, budget, test, strategy="residual")
    assert result.status == "VALIDATED" and result.validation["proof"] is None
    print(result.status, result.candidate["formula"], result.validation["predictions"])

    # Save the digest separately when creating the certificate.
    pinned = result.digest
    ok = replay(train, test, result.certificate, pinned)
    assert ok and not replay(train, test, result.certificate + " ", pinned)
    print("Replay succeeded", ok)

    # Both x and x² fit the first two points. A proof failure supplies another point.
    x = ("var", "x")
    train = samples("ambiguous", (0, 1), lambda n: n*n)
    test = Evidence(samples("squares", (10, 11, 12), lambda n: n*n), reference=("mul", x, x))
    result = discover(train, budget, test, strategy="residual")
    assert result.status == "VALIDATED" and result.counterexamples and result.validation["proof"]
    (point,), value = result.counterexamples[0]
    print(f"Counterexample at x = {point} gives {value}. Proved {result.candidate['formula']}")

    # Supply a known modulus and recover the two unknown coefficients.
    def residue(x):
        return (5*x + 2) % 13

    train = samples("residues", range(4), residue)
    test = Evidence(samples("unseen", (10, 11, 12), residue))
    result = discover(train, budget, test, strategy="modular", options={"modulus": 13})
    assert result.status == "VALIDATED" and result.validation["predictions"] == [0, 5, 10]
    print(result.status, result.candidate["formula"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without -O so the example assertions execute.")
    with redirect_stdout(StringIO()) as output:
        examples()
    code = dedent(getsource(examples).split("\n", 1)[1])
    markdown = f"""# Discover and replay

Run `python3 scripts/discovery_examples.py --check` from the repository root to execute these
examples and check this page. Omit `--check` to regenerate it. Run the code in a single-threaded
Linux process with `src` on the Python path. Use only trusted callbacks.

Keep training, calibration and holdout inputs disjoint. Here the budget prohibits extra oracle
queries. A `VALIDATED` result passed the holdout at the requested tolerance. Only the square
example also proves polynomial equivalence to a supplied reference. It uses counterexample-guided
inductive synthesis (CEGIS) to refine the candidate using a verifier witness while keeping holdout
labels out of search. Check the report status before accessing a candidate or certificate.

```python
{code}```

## Observed output

```text
{output.getvalue()}```

Replay requires the original labelled data and a digest retained independently of the certificate.
Keep certificates private when labels are sensitive. Replay checks the candidate and validation
receipt without repeating search or authenticating the origin of measurements.
"""
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_bytes() != markdown.encode("utf-8"):
            raise SystemExit("Regenerate docs/discovery_examples.md with this script.")
    else:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
