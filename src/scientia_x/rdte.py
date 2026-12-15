"""Exact representation discovery for small integer polynomial systems.

A coordinate t = sum(v_i * x_i**p) is inferred from axis restrictions.
Mixed measurements can refute the inferred model. A successful fit certifies
consistency on those rows, not a global law for an unknown oracle.
"""

from __future__ import annotations

import re
from fractions import Fraction
from itertools import combinations, islice, product, zip_longest
from math import isqrt, lcm

from ._coordinate_edits import EDITS, variants
from ._sparse import SparseLimitExceeded, SparseLimits
from .axiom_quotient import canonical
from .discovery import _execute, _integer
from .proposers import _tuple_tree, expression_complexity, expression_text


# Historical callable names remain available. The API depends only on the
# exact solver leaf, not this higher-level memory-admission facade.
from ._rdte_core import (
    design,
    _Limit,
    _Work,
    _rows,
    _fit,
    _root,
    _directions,
    _invariants,
    _recover,
    _validate_powers,
    recover,
    verify,
    _projection,
    _program,
    _candidate,
    _coordinates,
    _reuse,
    propose,
    _freeze,
    check_candidate,
)

def remember(memory, problem, evidence, report):
    """Admit a whole proved map as a coordinate for subsequent generations."""
    from .api import replay

    if (evidence.reference is None or report.status != "VALIDATED"
            or report.candidate["strategy"] != "rdte" or not report.validation["proof"]
            or not replay(problem, evidence, report.certificate, report.digest)):
        raise ValueError("a replayable polynomial identity proof is required")
    memory.record(problem.problem_id, _tuple_tree(report.candidate["program"]),
                  variables=problem.variable_names, reference=evidence.reference,
                  domain="rdte")


def learn_sequence(memory, tasks, *, budget=None):
    """Extend the coordinate library after each proved training problem.

    Tasks are (problem, evidence) pairs with explicit reference identities.
    Holdout failures and unproved guesses never become new operations.
    Use fresh evaluation problems to measure generalization separately.
    """
    from .api import discover
    from .portfolio import DiscoveryBudget
    from .proposers import DiscoveryProblem

    tasks = tuple(islice(tasks, 17))
    if not 1 <= len(tasks) <= 16:
        raise ValueError("expected 1–16 training problems")
    ids = set(memory.source_info)
    for problem, evidence in tasks:
        if (problem.problem_id in ids or evidence.reference is None
                or not isinstance(evidence.holdout, DiscoveryProblem)):
            raise ValueError("need new source IDs, labelled splits and reference identities")
        ids.add(problem.problem_id)
    reports = []
    for problem, evidence in tasks:
        report = discover(problem, budget or DiscoveryBudget(), evidence,
                          strategy="rdte", library=memory)
        if report.status == "VALIDATED":
            remember(memory, problem, evidence, report)
        reports.append(report)
    return tuple(reports)
