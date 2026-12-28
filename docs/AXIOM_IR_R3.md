# AXIOM-IR R3 finite equality search

The experimental `omega_ir_equalities` module explores two-term shears and
merges on binary bilinear tensors. Each state stores a canonical sorted list of
linear masks and each proof records which terms to remove and insert. A
priority queue explores lower term count first. A bounded exit returns LIMIT.
Exhaustion only establishes closure under this finite forward grammar.
The proposer supplies no admission decision. LOOP replays each small tensor
identity and APEDP checks the complete selected circuit.

The six terms of the three-by-two parity product reduce to one. The GF12
and GF24 starting forms have no shared factor allowing a first rewrite in
this grammar. No improvement on their 42 or 99 products is claimed.

Run `PYTHONPATH=src python -m pytest -q tests/test_omega_ir_equalities.py`.
