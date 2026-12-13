from hashlib import sha256
import json
import shutil

import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x import operator_learning as learning
from scientia_x._operator import Meter, _decode
from scientia_x.operator_learning import OperatorLibrary

LEAN = pytest.mark.skipif(shutil.which("lean") is None, reason="requires Lean 4")
CUBIC = (5, 2, 3, 1)


def cubic(x):
    return 5 + 2*x + 3*x*x + x**3


def table(fn, xs, name="demo"):
    return DiscoveryProblem(name, ("x",), tuple({"x": x} for x in xs), tuple(fn(x) for x in xs))


def solve(training, evidence, **caps):
    return discover(training, DiscoveryBudget(**caps), evidence, strategy="operator",
                    options={"operators": [CUBIC]})


@LEAN
def test_induction_replays_from_calibrations_and_rejects_rewritten_history(tmp_path):
    demo = table(cubic, range(10))
    second = table(lambda x: 2*cubic(x)**2 - cubic(x)+11, range(12, 17))
    library = OperatorLibrary().learn(demo)
    assert library.coefficients == (CUBIC,)
    with pytest.raises(ValueError, match="no unique"):
        OperatorLibrary().learn(second)
    library = library.learn(second)
    assert library.entries[1].derivation[0] == "span"
    file = tmp_path / "ops.json"
    pin = library.save(file)
    assert learning.load(file, pin) == library
    data = json.loads(file.read_text())
    data["entries"][0]["proof_sha256"] = "0"*64
    file.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="unpinned"):
        learning.load(file, pin)
    with pytest.raises(ValueError, match="replay"):
        learning.load(file, sha256(file.read_bytes()).hexdigest())


def test_induction_fails_closed(monkeypatch):
    demo = table(cubic, range(10))
    monkeypatch.setattr(learning, "verify_operator", lambda _: {"status": "UNAVAILABLE"})
    with pytest.raises(ValueError, match="UNAVAILABLE"):
        OperatorLibrary().learn(demo)
    for problem in (table(lambda x: x*x - x, range(10)), table(cubic, range(4)),
                    table(lambda x: cubic(x)+(x == 9), range(10)), table(cubic, (1,)*12)):
        with pytest.raises(ValueError, match="invalid|no unique"):
            OperatorLibrary().learn(problem)
    for limits in ({"domain_work": 1}, {"max_bits": 4}, {"max_degree": 2}):
        with pytest.raises(ValueError, match="budget|degree"):
            OperatorLibrary().learn(demo, budget=DiscoveryBudget(**limits))


def test_checked_decoder_is_partial_and_extrapolates():
    meter = Meter(DiscoveryBudget())
    for x in (0, 1, 2, 5, 18, 12345, 99887):
        assert _decode(CUBIC, cubic(x), meter) == x
        assert _decode(CUBIC, cubic(x)-1, meter) is None
        assert _decode(CUBIC, cubic(x)+1, meter) is None


def test_exact_recovery_and_forged_derivation():
    law = lambda x: cubic(4*x*x - x + 7)
    training = table(law, range(-6, 8))
    evidence = Evidence(table(law, range(50, 60), "extrapolate"))
    result = solve(training, evidence)
    assert result.status == "VALIDATED"
    assert result.queries == 0 and result.candidate["parameters"]["index"] == 0
    assert replay(training, evidence, result.certificate, result.digest)
    for field in ("index", "coordinate", "coefficients"):
        saved = json.loads(result.certificate)
        saved["candidate"]["parameters"][field] = 1 if field == "index" else ["const", 1]
        forged = json.dumps(saved)
        assert not replay(training, evidence, forged, sha256(forged.encode()).hexdigest())
    changed = Evidence(table(lambda x: law(x)+1, range(20, 32), "shift"))
    assert solve(training, changed).status == "VALIDATION_FAILED"
    for caps, status in (
        ({"max_degree": 5}, "NO_FIT"), ({"max_bits": 5}, "RESOURCE_LIMIT"),
        ({"domain_work": 3}, "UNRESOLVED_BUDGET"), ({"verifier_work": 3}, "VERIFIER_LIMIT"),
        ({"transfer_attempts": 0}, "NO_FIT"), ({"max_coordinate": 4}, "RESOURCE_LIMIT"),
    ):
        assert solve(training, evidence, **caps).status == status


def test_untrusted_maps_and_out_of_domain_reconstruction_fail_closed():
    training = table(cubic, range(12))
    test = Evidence(table(cubic, range(-7, -1), "negative"))
    assert solve(training, test).status == "INVALID_EVIDENCE"
    for invalid in [[], [CUBIC]*17, [(1, 0, -1)], [(1, -1, 1)], [(0, 2, True)], [(0, 2, 10**8)]]:
        with pytest.raises(ValueError, match="monotone"):
            discover(training, DiscoveryBudget(), test, strategy="operator",
                     options={"operators": invalid})
    with pytest.raises(ValueError, match="fixed dataset"):
        discover(training, DiscoveryBudget(), test, strategy="operator",
                 options={"operators": [CUBIC]}, oracle=cubic)


def test_previous_inverse_procedure_can_run_on_a_newly_decoded_coordinate():
    from random import Random

    rng = Random(53)
    rows = [dict(zip("abc", rng.sample(range(1, 21), 3))) for _ in range(32)]

    def problem(points, encode):
        values = [encode((r["a"]*r["b"]+r["c"])*(2*r["c"]+1)+7) for r in points]
        return DiscoveryProblem("latent", tuple("abc"), tuple(points), tuple(values))

    plain = discover(problem(rows[:20], int), DiscoveryBudget(), Evidence(problem(rows[20:], int)),
                     strategy="inverse")
    recipe = plain.candidate["parameters"]["procedure"]
    training, test = problem(rows[:20], cubic), Evidence(problem(rows[20:], cubic))
    assert solve(training, test).status == "NO_FIT"

    def combined(**kwargs):
        return discover(training, DiscoveryBudget(**kwargs), test, strategy="operator",
                        options={"operators": [CUBIC], "procedures": [recipe]})

    result = combined()
    assert result.status == "VALIDATED"
    assert result.candidate["parameters"]["procedure"]["procedure"] == recipe
    assert replay(training, test, result.certificate, result.digest)
    assert combined(transfer_attempts=1).status == "NO_FIT"
    assert combined(domain_work=result.candidate["work_bound"]-1).status == "UNRESOLVED_BUDGET"
