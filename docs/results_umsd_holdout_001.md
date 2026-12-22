# UMSD-HOLDOUT-001 results: Phase 1, the adversary and proposer version 0.3 (22 December 2026)

**Registration:** [prereg_umsd_holdout_001.md](prereg_umsd_holdout_001.md), commit `fb87dc2`, pushed before any test law was opened.
**Rows:** `results/umsd_holdout_001/`. **Scoring:** `scripts/umsd_holdout/analyse_001.py` writes every number below to
`summary.json`. The registered files were unchanged through the run (the script checks their hashes at each stage).

## Result: all three registered criteria pass

| # | outcome | passes when | result | verdict |
|---|---|---|---|---|
| P1 | soundness | no witness against 60 true pairs, no true law refuted inside version 0.3 | 0 of 60; 0 true laws refuted | **pass** |
| P2 | random false pairs refuted with a certified witness | at least 190 of 200 | 200 of 200 | **pass** |
| P3 | version 0.3 against 0.2 over 40 theories: score (−19 per false law, +1 per true) and true laws kept | higher; at least 90% | 1,165 against −25,739; 1,222 of 1,222 kept | **pass** |

As the registration says, P2 and P3 are close to checks of the machinery. 199 of the 200 random pairs fell at level 1, and version 0.3
is version 0.2 with refuted laws taken out, so with P1 its score could not be lower. **None of this is a discovery:** the outcome of
every scored implication was already public.

Lean 4.19.0 accepted all 250 witnesses. A second evaluator that shares no code with the first agrees on all 250.

## The number of interest: hard false pairs

These 60 were chosen because no countermodel has up to 3 elements. **50 of 60 were refuted (83.3%; 95% interval 71.5% to 91.7%).**

| found by | size of the countermodel | pairs |
|---|---|---|
| level 2 (Z3) | 4 | 33 |
| level 3 (local search) | 5 | 15 |
| level 3 (local search) | 6 | 2 |

The 60 pairs share 48 premises, so they are not independent and the interval is somewhat too narrow.

The 10 that survived, each at the full registered budget (level 1 to size 3; Z3 at size 4, up to 20 calls of 2 s; two seeds of 10,000
restarts of 2,000 steps at sizes 5 and 6). They are false in truth, so every one is a miss:

| pair | size 4 | models of the premise met at sizes 5 and 6 |
|---|---|---|
| E1286 → E518 | Z3: none | 0 |
| E1286 → E692 | not settled | 0 |
| E1286 → E702 | not settled | 0 |
| E1286 → E3690 | Z3: none | 0 |
| E1486 → E3386 | not settled | 0 |
| E2301 → E4547 | Z3: none | 0 |
| E2328 → E817 | Z3: none | 7,731 |
| E2328 → E3675 | Z3: none | 7,731 |
| E1313 → E2506 | Z3: none | 7,977 |
| E692 → E3862 | Z3: none | 19,458 |

"None" at size 4 is Z3's word, without a proof that was checked.

### Why these ten were missed (exploratory, after the run)

`scripts/umsd_holdout/posthoc_001.py` asked the same question at sizes 4, 5 and 6 with a different encoding (every table cell and
subterm one-hot, Z3's finite-domain solver). Rows: `results/umsd_holdout_001/posthoc.json`.

- **Nine have no countermodel up to size 6**, so nothing in the registered search could have refuted them. (The solver's word; no
  proof was checked.) Five of the nine are one case: E2301 is the mirror image of E1286. The Equational Theories Project's 7-element
  table for E1286, or its mirror image, refutes all five.
- **One is a failure inside the range.** E1486 → E3386 has a countermodel of size 4, certified by Lean. Level 2 returned "unknown"
  on all 20 calls; the other encoding found it in under a second.

So the registered search found 50 of the 51 hard pairs that have a countermodel of its sizes. The other encoding settled all ten pairs in
under a minute in total, where the registered levels 2 and 3 spent about 15 minutes on them. That makes it the first thing to try as a
new level 2, on fresh pairs. **The limits are therefore two:** nothing above size 6 is searched, and level 2's encoding is weak.

## The proposers

| | version 0.2 | version 0.3 |
|---|---|---|
| laws admitted | 12,074 | 6,035 |
| true in the table | 1,222 | 1,222 |
| false in the table | 1,416 | 0 |
| false, but true in every finite magma | 3 | 3 |
| outside the table (more than 4 operations), not scored | 9,433 | 4,810 |

- **80% of what version 0.3 admits is unscored** (4,810 of 6,035). Nothing here says how many of those laws are true.
- **What it admits can depend on the machine's load.** Level 2 stops on wall-clock time. In a later test on semigroups, version 0.3
  dropped the false law ((x·x)·y)·x = (x·y)·(x·x) at a limit of 2 s and kept it at 1 s. No false law that finite search can refute
  got through among those in the table, but some of the 4,810 unscored ones may have.
- The three false laws it keeps all belong to the theory of E1924. They hold in every finite magma, so no finite search can refute
  them.
- Seven of the 1,222 true laws are the theory's own axiom, in both versions.
- Confirmation algebras, one of size 4 for each of 38 theories, used once: they falsify none of version 0.3's 5,650 laws there, and
  3,772 of version 0.2's 11,316 (the second count was not registered). None was found for E1395 and E1924.
- In 8 of the 40 theories version 0.3 admits no law at all. In 9 it removed nothing; version 0.2 had admitted no false law of the
  table there.
- 5,942 of the 6,039 laws removed fell to a countermodel already found for another law; 97 needed a search with a witness of its
  own.

## Forecasts

P1 to P3 pass: right. Hard false 70% to 95%, mostly size 4 to 6: right (83%). Version 0.3 admits almost no false law in the table:
right (3, all beyond finite search).

## Deviations and time

- The container restarted after 38 of 40 theories. The proposer stage was run again and did the two that were missing, with the same
  code and seeds; no finished row was redone. The time lost on the two interrupted searches is not counted below. The confirmation
  set was drawn and used after that, once.
- The scoring script was written after the run and is not among the registered hashes; the criteria are the registered ones, and an
  independent reviewer's own code gave the same numbers.
- All searches ended as complete: no quarantined row.
- Time: 8,128 s of search for the 320 pairs and 10,162 s for the 40 theories, summed over two processes. One true pair, E1274 →
  E2269, took 4,122 s: its premise has five variables and the local search ran 32 million steps on it. Wall-clock limits bind only
  level 2 and the hour per seed.

## What it shows, and what it does not

The adversary refuted nothing true on this sample and leaves certificates that a third party can check with Lean alone. It clears
random false laws at once and five in six of the hard ones. A law that survives is a law with no countermodel **found** up to size 6,
not a theorem. For open questions, where published searches already go beyond size 6, this reach is not enough.

## Review

A fresh AI agent recomputed every scored number with its own code, compared the packed outcome table with the project's raw file (all
22,033,636 entries agree) and had Lean re-check six witnesses. It found the first version's explanation of the ten misses wrong; the
section above replaces it.

## Source

Laws and outcomes: Equational Theories Project, github.com/teorth/equational_theories, commit `c680a76`, Apache-2.0. The rows here hold
law numbers and tables that this project's code found; the project's files themselves are not included.
