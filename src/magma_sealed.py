"""Laws set aside for the blind test of the model finder (docs/prereg_magma_finder_001_draft.md) and the open laws it is meant for.

Development must not run a search on any of them: magma_finder.find(forbidden=sealed_keys(...)) refuses each law and its mirror image.
Numbers are those of the Equational Theories Project's list of laws with up to 5 operations (data/eq_size5.txt, line = number). The
members of a class are equivalent according to that project's order-5 thread. Only numbers and sizes were read there: the page's
tables and constructions were not asked for.
"""
from __future__ import annotations

import etp_laws as E

CLASSES = {
    "A": (17, (5296, 6266, 7739, 13035, 29762, 29852)),
    "B": (17, (5363, 6883, 6896, 10558, 11422, 20298, 25534, 30575)),
    "C": (17, (22823, 35981, 40363)),
    "D": (7, (1286, 2301)),
    "E": (26, (12820,)),                                             # 26 is a size on record, not shown to be the smallest
}
TESTED = {"A": 5296, "B": 5363, "C": 22823, "D": 1286, "E": 12820}   # the first of each class
OPEN = (17260, 28740, 20911, 25087, 23337, 23354, 23357, 23653)      # finite status unknown, December 2026
EQ_SIZE5_SHA256 = "7fb9c0e85bee412baa7030bafec311c65a75502a2c25bdd0b94171b324585b1d"


def load_laws5(path: str) -> list[str]:
    if E.sha256_file(path) != EQ_SIZE5_SHA256:
        raise ValueError("eq_size5.txt is not the pinned file")
    with open(path, encoding="utf-8") as f:
        return [x for x in f.read().split("\n") if x.strip()]


def sealed_keys(lines: list[str]) -> frozenset[str]:
    return frozenset(E.key(E.parse_law(lines[i - 1])) for i in [j for _, js in CLASSES.values() for j in js] + list(OPEN))
