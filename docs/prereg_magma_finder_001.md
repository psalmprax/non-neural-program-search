# MAGMA-FINDER-001: registration (22 December 2026, before any sealed law is opened)

Approved by the owner as drafted; only this heading and the file's name changed. **Code:** `scripts/magma_finder/blind_001.py`; SHA-256 of
every file it runs in `docs/prereg_magma_finder_001.json`. The script refuses to open the sealed laws if one of them differs.

## 1. Question

Can the new finder (`docs/magma_finder.md`) find finite models that are known to be hard, when it is told the law and nothing else? It is the
gate before any open law: a finder that fails here has no business there.

## 2. Laws (`src/magma_sealed.py`)

| | law | a finite model on record |
|---|---|---|
| A | E5296 | 17 elements, reported as the smallest |
| B | E5363 | 17, reported as the smallest |
| C | E22823 | 17, reported as the smallest |
| D | E1286 | 7, the smallest |
| E | E12820 | 26; smaller ones are excluded only up to 13 |

A, B, C and E are from the order-5 thread of the Equational Theories Project's forum; D is from the project's files. Each is the first
law listed of its equivalence class. Every law of these classes, its mirror image, and the eight open order-5 laws are refused in development.

## 3. What runs

`find` with no conclusion, sizes 2 to 40: every table up to size 8 (50 million solver steps a size), then tables with an assumed
automorphism, in four rounds of 0.1, 3, 100 and 1,000 million law checks for each size and cycle type. The first model found ends the
search. Lean 4.19.0 has to accept it. No limit is in seconds. One run; a crash is resumed, a finished law is not run again.

## 4. Outcome

**Passes when all five laws have a model that Lean accepts.** A model of another size than the one on record counts: it is a model.
Reported without a mark: the size and automorphism of each, the checks used, the time, and every size and type tried.

## 5. Stop rule

- Five of five: the finder may be registered against tuned Mace4 and Vampire at equal computing time, the next gate.
- Fewer: one redesign, on development laws only, then one second attempt, reported as a second attempt. It is no longer blind, because the
  first attempt says which laws failed. If any law is still missed, the campaign on open laws ends.

## 6. What a pass would not show

It would show parity, not progress: these models are public, and Mace4 is reported to have found the size-17 ones quickly. It says nothing on
laws whose models have no large symmetry.

## 7. Known before registration

- **D is only partly blind.** The post-hoc check of UMSD-HOLDOUT-001 found no countermodel up to size 6 for four implications from
  E1286, and the author, an AI model, has seen the project's table for it. The finder is given neither.
- **A, B or C may have been met in development.** One of 400 development laws had a model of 17 elements with a 17-cycle. Whether it is
  equivalent to a sealed law was not checked, since checking opens the seal. The cycle types were fixed before that and not changed after. The fourth round and the
  size limit of 40 were set afterwards, for this draft.
- **The sizes were known to the author** when the size limit was chosen. All five models are public and may be in the training data of the
  AI model that wrote the finder.
- **Rehearsal** of the script on five development laws: the three with models known from development were found and certified (sizes 5, 5
  and 11); the two without took 463 s and 688 s to go through all rounds. A third round on 15 development laws left open by two rounds
  found no further model.

## 8. Forecast

D almost surely. A, B and C each about three in four. E less than one in two. All five: about one in four.
