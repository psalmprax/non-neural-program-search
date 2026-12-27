# AXIOM-IR R1: projective GF(4096) reversible multiplication discovery

Exploratory contribution to IR-04/IR-06/IR-08. The tested contract is the DQI
GF(4096) polynomial multiplier with modulus 4179 (`x^12+x^6+x^4+x+1`),
restoring both 12-wire input banks and XORing their product into an arbitrary
12-wire target. This is a pinned existing arithmetic primitive, **not** a
complete decoder or a new score on the competition instance.

## Results

The existing rank-42 decomposition in AXIOM-LOOP's
`docs/evidence/omega-gf12-rank42-baseline.json` used seven finite evaluation
points over GF(8). The new search considers all three degree-three roots of
`x^3+x+1` in GF(4096), the first eight valid degree-four tower generators for
each root, and all 36 seven-point subsets of the nine projective points
(including infinity). Each uses a six-product CRT GF(8) multiplier.
Candidates thus remain rank 42, without changing any input/output basis.

All 864 candidate decompositions passed the independent APEDP tensor checker
on all 144 original basis pairs (124,416 total). All 864 candidates and the
pinned baseline received the same 12 shared-frame compilation choices
(four policies, three seeds); the best lowering per candidate was independently
checked by APEDP's ANF/relative-phase verifier. No clean target assumption was
made. We did not independently verify every rejected lowering.

| Exact arbitrary-target circuit | CX | CCX | Total gates | Wires | Extra scratch |
|---|---:|---:|---:|---:|---:|
| Recompiled pinned rank-42 baseline, matched 12 policies | 477 | 42 | 519 | 36 | 0 |
| Contemporaneous GTC R1 reference | 464 | 42 | 506 | 36 | 0 |
| Best discovered projective candidate | 449 | 42 | 491 | 36 | 0 |

Best parameters: root 937, tower generator 4, evaluation points
(0,2,3,4,5,6,7), greedy policy seed 2. Compared with the stronger GTC R1
reference, 15 CX/total gates eliminated (2.96% total gates). Compared with
matched pinned baseline, 28 gates eliminated (5.39%). Toffoli count and wire
width do not improve. The best isolated weight proxy was 1178 vs 1322 CX
(when restoring all three independent frames around each term), but this was
not the best shared-frame lowering. Full search avoids this proxy bias.

Two negative controls, an altered tensor output and removed CCX, were both
rejected. Three local focused unittest regressions pass. A separate bounded
native flip search used 500,000 steps under each of two seeds from the pinned
baseline and preliminary projective candidate (2 million total). All four
returned rank 42 and independently passed basis verification. This negative
result is not a rank-41 impossibility proof.

## Reproduction

Use this checkout, GTC and APEDP companion source, LOOP evidence and native
search helper; each companion revision should be recorded with the run. The
receipt includes hashes of the pinned baseline and contemporaneous comparator.

```sh
PYTHONPATH=src:<GTC>/src:<APEDP> python scripts/omega_ir_field_study.py \
  <LOOP>/docs/evidence/omega-gf12-rank42-baseline.json \
  results/axiom-ir-r1/gf4096-projective-receipt.json \
  --gtc-comparator <GTC>/docs/evidence/axiom-ir-r1/reference12-mul.json
PYTHONPATH=src python -m unittest discover -s tests -p test_omega_ir_field_search.py -v
```

The native flip run uses `<LOOP>/scripts/native/omega_tensor_flips.cpp`,
compiled with `g++ -O3 -std=c++17`, followed by `<binary> <input_terms_file>
<seed> 500000 3`; input and output terms, seeds and source hash are recorded
in `gf4096-flip-receipt.json` for exact replay. The projective receipt stores
full selected and baseline circuits, all candidate summary scores, source
hashes, and exact independent checks. The stronger comparator itself remains
in GTC's receipt.

## Limits and next step

The R11 complete decoder still uses 900 wires (840 fixed + 60 scratch).
This contribution replaces no actual full-decoder window and has no implication
for the 889-wire target. Its 36-wire contract already has zero scratch. Test
projective terms in each of the actual 75 GF12 region coordinate systems;
use complete source interfaces, account for frame/cleanup/HMR and controls,
independently recertify every region, regenerate the whole decoder and
rerun global lifetime allocation before any width or official scoring claim.
The original competition submission remains unmodified.

## IR-08 actual clean-to-HMR lifetime architecture (second experiment)

Rather than immediately materializing a virtual scratch accumulator before an
X-basis measurement/reset (HMR), leave its physical wire clean until the end,
measure the clean wire and apply the phase implied by the omitted materialization
controlled by the **actual** measurement bit. For each original tail CX or CCX
with target `q`, the conditional Z or CZ on its control(s) restores precisely
the branch phase. We preserve measurement label and branch-dependent relative
phase, not merely the computational-basis output. An abstract RANDOM endpoint
needs no quantum wire; this is also proved, but the physical KMB alternative
uses the same clean scratch wire for the terminal HMR and makes no claim that
RANDOM is an admitted KMB instruction or that a free endpoint is globally
available. It only eliminates the persistent physical scratch requirement.

This targets real existing candidate events, not synthetic gates. The source
`<LOOP>/docs/evidence/qdc-r4-projection.json.gz` contains five locally certified
R11 candidate windows. Their `pre+body+tail` sequences reproduce all five exact
candidate digests in their independent relation certificates. The original
R11 SHA is `89c87e70e977f90065561ca4fa2fd68ba0e454b5c1bb81bc04c38a62c9da7177`.
The original complete KMB and exact global lifetime scan are not locally
available. Only intervals beginning after a prior unconditional HMR on the
same scratch wire (`q >= 840`) and ending at its next HMR are tried; the
prior reset establishes the clean start and no source access to `q` exists
before the recorded first access. The prefix is independently checked by APEDP's
exact signed ANF relation verifier and the terminal suffix by its branchwise
Kraus-column verifier, both with arbitrary data wires. The resulting
physical candidate uses KMB's actual conditioned Z/CZ opcodes. An omitted
phase correction was rejected (negative control).

| Original witness gate | Candidate events | Prior-reset lifetimes | Exact survivors | Released wire-event span | Instruction delta | CCX delta |
|---:|---:|---:|---:|---:|---:|---:|
| 112457060 | 29765 | 7 | 0 | 0 | 0 | 0 |
| 117696206 | 25751 | 7 | 0 | 0 | 0 | 0 |
| 158618161 | 13002 | 104 | 42 | 638 | 0 | +554 |
| 165090751 | 34163 | 63 | 1 | 160 | +39 | 0 |
| 169386551 | 31579 | 27 | 1 | 160 | +39 | 0 |

All 44 surviving intervals are disjoint within their respective window.
The released span is source event coordinates, **not** a new peak width or
logical qubit count. The 42 windows with +554 Toffolis should not be promoted
on a cost-sensitive objective without demonstrated global width benefit. The
two last windows preserve CCX count but add operations, and are research
candidates only. At the first two known high-peak windows all 14 candidates
materialize early. This approach has not reached 49 scratch/889 total, and
no decoder is emitted. It demonstrates an exact alternative lifetime tradeoff,
including explicit negative results on peak-relevant source windows.

```sh
PYTHONPATH=<GTC>/src:<APEDP> python scripts/omega_ir_lifetime_study.py \
  <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-terminal-hmr-receipt.json
```

### Independent external design comparison (source inspection only)

- `wahyurahmaniar/Verifiable-Quantum-Circuit-Compilation` at
  `b3a4ce70a669aa859218a68ee8231cabde85e36c`, Apache-2.0: its README and DQI
  patch describe measuring P6 during extract and recomputing it at node 7
  during unextract, reducing a q18-derived circuit's 893→892 width with a
  23-Toffoli recomputation and phase correction. Three other changes
  deliberately omit rare pole/carry/flag cases, permitting failing shots.
  This is **not** our R11 source or an exact-equivalence comparison. No
  competitor source code was copied or verifier run. The useful architectural
  idea is specifically a peak-spanning flag with small recomputation cost,
  not blindly borrowing live data registers.
- `MaricelPS/verifiable-quantum-compilation` at
  `23cbf3b0ce340474866a2cd66faa0ca5ec6c8639`, MIT: README reports 315→78
  Toffolis for GF(4096) tower inversion, 63→54 for multiplication, then
  degree-six GF(4) CRT at 42 ANDs. Its Bernstein–Yang-style fixed-schedule
  2×70-step decoder packs quotients in vacated polynomial registers and
  uses replay of transition matrices. Reported Q1811 is a different
  decoder/architecture. Existing GTC tower and rank-42 primitives cannot be
  declared globally superior by incompatible primitive count alone. Next
  field research can investigate an independently constructed GF(4^6) CRT
  factorization alongside our GF(8^4) candidate.

## Independent GF(4^6) CRT comparison

A separately written factorization uses GF(4)[x] interpolation at all four
finite linear factors, an infinity coefficient, and any three of six monic
irreducible quadratics. This gives five degree-one evaluations ×3 binary
products and three quadratic residue multiplications ×9 binary products:
42 terms. Two GF(4) embeddings × eight valid generators × twenty quadratic
subsets = 320 exact candidates, each receiving the same twelve compiler
choices. All 320 tensors and each selected lowering pass APEDP checks, and
both mutation controls were rejected. Our best ties the GF(8^4) implementation
at 449 CX +42 CCX =491. It does not improve scratch or rank.

GTC's separate R1 implementation, using a larger lowering seed search,
produces 437 CX +42 CCX=479 on this same polynomial-coordinate arbitrary-target
contract (`reference12-crt-mul.json`); SCIENTIA-X independently checked the
actual terms and ANF/relative-phase circuit with APEDP. Thus 479 is now the
stronger exact primitive, not our 491. Four focused regression tests pass.

Reproduce the GF(4) comparison by adding `--family gf4-crt` to the earlier
field study command and writing `gf4096-gf4-crt-receipt.json`.

## P6-style measure/recompute at actual idle gaps

The second reversible architecture explores keeping a scratch value only
when needed. Known-zero premises are taken **only** from a prior unconditional
candidate HMR or a physical clean-start `open` in the previously certified
local relation proposal. Track the known-zero equation forward in current
physical wire coordinates by exact substitution under reversible toggles.
A guard or measurement that modifies a dependency invalidates the relation,
rather than pretending the value remains available. A scratch wire can become
unallocated across an idle gap of at least 32 event coordinates only if it
has both a valid before-gap expression and an independently recovered
post-gap expression of degree at most two, at the end of the gap.

The physical rewrite uses one HMR on q at the start of the gap, a **fresh**
classical outcome bit, and at its end recomputes q from the post-gap formula
followed by Z on q conditional on that bit. The gap contains no operation on
q, and its inserted fresh bit is unused by every original operation, so the
measurement commutes across the entire gap even in entangled states. APEDP's
independent ANF substitution checks the source relation from the clean start
through both gap endpoints. APEDP's exact branchwise Kraus-column verifier
checks the measurement/recompute/phase correction against a source augmented
by an independent random outcome. Removing the phase correction was rejected.
No global fresh-bit ID or allocator is emitted here.

| Original R11 witness | Gap proposals | Certified gaps | Zero extra CCX | Spans mapped witness |
|---:|---:|---:|---:|---:|
| 112457060 | 156 | 34 | 11 | 1 |
| 117696206 | 126 | 37 | 17 | 0 |
| 158618161 | 250 | 38 | 5 | 0 |
| 165090751 | 256 | 111 | 20 | 0 |
| 169386551 | 225 | 67 | 18 | 0 |
| Total | 1013 | 287 | 71 | 1 |

The one witness-spanning candidate is q884 in the first projected trace,
physical candidate event range `[17109,17162)` (mapped original witness at
candidate coordinate 17121). Its known-clean premise comes from the certified
R4 virtual open at augmented step 16956, candidate coordinate 16908. The
before and after formulas match exactly: 3 linear and 10 quadratic monomials
in 12 distinct live wire values. It adds 10 CCX, 15 instructions (13
recomputation gates, one HMR, one conditional phase gate), and one fresh
classical bit. This eliminates q884's 53-event persistent physical lifetime
locally under the certified premise. It is not a claim that the original
60-scratch peak drops: the previous R4 projected histogram already has other
60-peak coordinates, and the original whole-decoder lifetime scan remains
unavailable. The 287 candidates can overlap; they are separately certified,
not simultaneously admitted. A global branch-aware allocator must prove
compatibility, physical endpoint availability and score tradeoffs first.

```sh
PYTHONPATH=<APEDP> python scripts/omega_ir_gap_study.py \
  <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-measure-recompute-gap-receipt.json
```

## Joint pressure selection: first two historical witnesses

Continuation of the five-window measure/recompute search. The R3 mandatory-live
receipt and R4 projection receipt match the same original full-source SHA and
lifetime scan SHA, and their local window coordinates agree. At both witnesses
60 original forced live scratch wires are independently recorded. Mapping the
source gate into the R4 augmented step stream and subtracting the exact R4
virtual prefixes reproduces **49** and **54** original projected live wires,
respectively. This is the incumbent pointwise comparison; the separate R4
virtual stream used by LOOP has different hashes and is not mixed here.

Two bounded new searches admit the historical mandatory lifetime starts as
additional clean premises, mapped through the augmented source to candidate
coordinates. These premises are inherited from the earlier scanner, whose raw
source and full lifetime table remain unavailable. Within ±500 candidate event
coordinates of the two pressure witnesses, 217 local exact gaps of at least four
events survive. Within ±64 coordinates, 103 gaps of at least one event survive.
After deduplication and exact endpoint shortening, 173 and 95 candidates enter
the two joint pools. The source stream SHA remains exact in both studies.

The first witness has three distinct candidates spanning it. Two long gaps,
q884 and q881, can be independently shortened to candidate coordinate 17123,
where q892 must be recomputed. The shortened before/after formulas are exact
and the endpoint DAG restores q881 and q884 before q892. All three are idle at
candidate coordinate 17121 (the mapped first witness). The local composed
native-event schedule rejects any source gate touching a released wire, any
endpoint support not yet restored, overlapping release of the same wire, and
cycles in shared endpoint dependencies. It assigns a separate fresh classical
outcome bit per gap in the local window. The common endpoint instrument has
18 data bits, three scratch bits and three branch outcomes, checked via APEDP's
independent instrument implementation with a strict finite 4096-term algebra
bound and **zero opaque** expressions. Removing a conditional phase rejects.
The ordinary 96-term algebra abstained on this compounded case; no approximate
or opaque-equivalence result was used to admit it.

A bounded beam of 64 selections explores every deduplicated candidate under
each of six CCX budgets, with at most six fresh bits and 128 additional native
instructions. Objective prioritizes released historically live wires at the
original witness, then disjoint wire-event coverage within ±500, then costs.
This is not a global optimum claim. All selected interval relations and
instrument proofs were independently replayed; same-endpoint groups receive
an additional exact joint branch proof. Output trace SHA and local schedule
are recorded in `r11-joint-pressure-receipt.json`.

| Original witness | CCX budget | Before→after scratch at witness | Released wire-event coverage | Actual extra CCX | Extra instructions |
|---:|---:|---:|---:|---:|---:|
| 112457060 | 0 | 49→49 | 10 | 0 | 4 |
| 112457060 | 8 | 49→48 | 56 | 6 | 17 |
| 112457060 | 16 | 49→47 | 109 | 16 | 32 |
| 112457060 | 24 | 49→47 | 299 | 22 | 45 |
| 112457060 | 32 | **49→46** | 43 | 31 | 56 |
| 112457060 | 64 | **49→46** | 587 | 51 | 88 |
| 117696206 | 0 | 54→54 | 468 | 0 | 44 |
| 117696206 | 8 | 54→54 | 493 | 6 | 46 |
| 117696206 | 16 | 54→54 | 580 | 15 | 51 |
| 117696206 | 24 | 54→54 | 636 | 21 | 54 |
| 117696206 | 32 | 54→54 | 664 | 30 | 66 |
| 117696206 | 64 | 54→54 | 672 | 40 | 72 |

The three crossing candidates alone add 27 CCX, 46 instructions and three
classical bits. Other selected gaps in the 32-budget run account for its
additional four CCX and ten instructions. The stronger pointwise result is a
local 14-of-60 reduction versus the original first witness, including the
prior eleven-wire R4 reduction, **not** 46 scratch for the complete window or
886 total for the whole decoder. The second witness remains 54, and other
coordinates in both windows still require up to 60 in the prior histogram.
Without original full KMB and global reallocation no 889-width or official
score improvement is established. Four focused joint regressions passed
(endpoint order, dependency conflicts/cycles, source-use rejection and exact
joint branch proof), in addition to four field regressions.

```sh
export PYTHONPATH=<APEDP>
python scripts/omega_ir_gap_study.py <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-pressure-gap-receipt.json \
  --historical <LOOP>/docs/evidence/qdc-r3-dqi-schedule.json.gz --focus-count 2 --radius 500 --min-gap 4
python scripts/omega_ir_gap_study.py <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-pressure-gap-narrow-receipt.json \
  --historical <LOOP>/docs/evidence/qdc-r3-dqi-schedule.json.gz --focus-count 2 --radius 64 --min-gap 1
python scripts/omega_ir_joint_gap_study.py <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-joint-pressure-receipt.json \
  results/axiom-ir-r1/r11-pressure-gap-receipt.json results/axiom-ir-r1/r11-pressure-gap-narrow-receipt.json
PYTHONPATH=src:<APEDP> python -m unittest discover -s tests -p test_omega_ir_joint_gap_study.py -v
```

### Cross-relation pressure refinement

The relation-seed restriction can omit valid recomputation: q's value may be
solvable from an invariant derived from another known-clean wire, not from its
own clean-start equation. The optional `--cross-relations` mode checks all
currently tracked exact relations for a degree-two representation of the
idle target, preserves the originating relation seed, and independently
replays that seed through both gap boundaries. This mode scans the same two
exact source streams over the ±64 neighborhood and finds 111 and 67 exact
gaps (63 of the second-window gaps have zero recompute CCX). Including these
in the bounded portfolio expands the deduplicated and shortened pools to 214
and 131; the first frontier remains unchanged. The second frontier still
cannot cross the historical 54-scratch witness, but achieves more covered
idle wire-event coordinates at less cost:

| Second witness CCX budget | Earlier coverage | Refined coverage | Earlier→refined CCX | Earlier→refined instructions |
|---:|---:|---:|---:|---:|
| 0 | 468 | 504 | 0→0 | 44→39 |
| 8 | 493 | 536 | 6→6 | 46→42 |
| 16 | 580 | 634 | 15→15 | 51→49 |
| 24 | 636 | 690 | 21→21 | 54→52 |
| 32 | 664 | 717 | 30→31 | 66→60 |
| 64 | 672 | 738 | 40→37 | 72→68 |

The 0-CCX refinement yields 7.7% more local coverage and five fewer added
instructions, without changing peak width. Every selected interval is subject
to the same independent branch, relation and endpoint checks. Receipt
`r11-joint-cross-pressure-receipt.json` is the stronger bounded local portfolio,
not a replacement for the complete decoder.

```sh
PYTHONPATH=<APEDP> python scripts/omega_ir_gap_study.py \
  <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-cross-relation-pressure-receipt.json \
  --historical <LOOP>/docs/evidence/qdc-r3-dqi-schedule.json.gz --focus-count 2 --radius 64 --min-gap 1 --cross-relations
PYTHONPATH=<APEDP> python scripts/omega_ir_joint_gap_study.py \
  <LOOP>/docs/evidence/qdc-r4-projection.json.gz \
  results/axiom-ir-r1/r11-joint-cross-pressure-receipt.json \
  results/axiom-ir-r1/r11-pressure-gap-receipt.json \
  results/axiom-ir-r1/r11-pressure-gap-narrow-receipt.json \
  results/axiom-ir-r1/r11-cross-relation-pressure-receipt.json
```

## External 889 public chart-flag case: conditional no-extra-wire marker

The published Liston candidate (binary SHA
`3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3`)
contains a different gauge lifetime from our R11 source. The hash-matched
LOOP external gauge receipt identifies q874 as retained chart flag and a
30,354,351-event idle interval covering 7,441,705/8,523,037 peak coordinates.
The high 12-bit carry half is untouched throughout that gap. The source
`gauge_prefix` selects a nonzero low half by swapping the two 12-bit halves
if original low x=0, retains the flag, then returns after the SE consumer.
Only **nonzero 24-bit carry** is a published precondition; no stronger legal
carry invariant is established. Source also identifies the carry as the last
nonzero extractor unit. The external source members were read/hash-checked
only, never imported or executed; no public binary behavior was altered.

### Exact representation obstruction and conditional theorem

Let q=2^m and distinguish original carry `(x,y)` from normalized low `a`.
For each nonzero `a`, define `S_a={y : (a,y) is legal}` and `z_a=1` if `(0,a)`
is legal, otherwise 0. If the consumer must see exactly its former nonzero
low payload, a reversible same-low encoding into the existing high word
exists **if and only if** `|S_a|+z_a <= q` for every a. Necessity follows
because the high word has q values; sufficiency follows by assigning a
missing marker `phi(a)` whenever `z_a=1`, encoding `(0,a)` as `(a,phi(a))`,
leaving all ordinary legal pairs unchanged and recovering the orientation
from marker equality. This is a finite injection on the legal domain and
extends into a reversible permutation on all pairs. On the unrestricted
nonzero carry domain each fiber has q+1 members, so the 12-bit high half
alone cannot store the chart bit. Overall deficit is 4095 at degree 12.
An unrestricted final-pivot/fallback word abstraction can realize either
orientation of every nonzero a, but is not proof that both appear in the
actual legal DQI syndrome distribution.

Constructive smaller analogues: for each marker family (zero, fixed one,
diagonal), exact ancillary-free NCT permutations are synthesized on 4, 6,
and 8 total wires. The natural q−1 swap permutation has odd parity; swapping
two excluded output images preserves the legal map and makes a realizable even
extension. All 16, 64 and 256 basis states are checked for bijection and
inverse restoration, and all 12, 56, 240 admitted states for correct old
low payload and marker decode. The generic construction is intentionally
expensive and is not proposed for a 24-wire competitive decoder.

### Efficient conditional reserved-high-bit macro

A stronger but simple sufficient invariant is:

> When original low `x != 0`, the high word `y` has its top bit zero.
> For original `x = 0`, any nonzero `y` is allowed.

The high top bit is available as the chart marker. This does **not** require
it zero on the zero-low chart. Use this exact sequence, with no wire outside
the two existing carry halves:

1. CX from high top bit to low top bit.
2. Toggle the high top bit iff the modified low word is all zero. Negative
   controls use X conjugation; an exact borrowed-dirty-bit v-chain uses
   only existing lower high bits and restores them.
3. Fredkin-swap corresponding lower m−1 bit pairs controlled by the stored
   high top bit, leaving both top bits in place.

Proof: on the ordinary branch `x != 0`, the assumed high top bit is zero,
so the initial CX, zero toggle and controlled swaps leave both words alone.
On the zero-low branch, let `t` be the original high top bit. After the CX
the low top is `t`; the zero predicate is `1 xor t`, so the high flag becomes
`t xor (1 xor t) = 1`. Lower swaps move the original high lower bits into
the low half. Thus the low half is exactly the old gauge's low payload y,
and the high output is the reserved marker `2^(m-1)`, with all other high
bits zero. Reversing the gate sequence restores the original two carry
halves, including the original high top bit. Every gate is an exact signed
permutation without added phase; the unchanged consumer must preserve its
original low payload contract and must not read/change the encoded high word.
The binary idle gap supports the latter, not the new legal-domain invariant.

| Degree | Full basis states replayed | Admitted states | Prefix CCX | Added qubits |
|---:|---:|---:|---:|---:|
| 2 | 16 | 9 | 2 | 0 |
| 3 | 64 | 35 | 6 | 0 |
| 4 | 256 | 135 | 11 | 0 |
| 5 | 1024 | 527 | 16 | 0 |
| 12 | independent exact dirty-chain ANF + symbolic case proof | 8,390,655 (conditional domain) | 51 | 0 |

For m=12, ten existing dirty lower-high bits implement the positive
12-control macro with 40 CCX via the forward/reverse v-chain with/without
its first prefix-product toggle. APEDP's independent ANF simulation verified
all 24 arbitrary input bits, exactly restored each borrowed bit, and zero
relative phase. Removing one CCX fails exact verification. This produces a
24-wire local prefix of **51 CCX, 23 CX and 24 X**, with the same counts for
the inverse return (102 CCX pair; source reports 45, +57 CCX conditional).
No clean/dirty wire outside those 24 is allocated. The actual contract is
not universal: `(x,y)=(1,2048)` becomes `(2048,2049)`, so its low value is
incorrect versus the old gauge's 1. Small-degree exhaustive checks exhibit
additional outside-contract counterexamples. A legal reachability proof or
an alternative genuinely excluded marker is mandatory before substituting
this macro; destructive flag removal is not admitted.

```sh
PYTHONPATH=src:<APEDP> python scripts/omega_ir_chart_marker_study.py \
  <public-generator-archive> <LOOP>/docs/evidence/axiom-ir-r1-public-gauge.json \
  results/axiom-ir-r1/public-gauge-marker-receipt.json
PYTHONPATH=src python -m unittest discover -s tests -p test_omega_ir_chart_marker.py -v
```

This is a conditional, local chart macro. The full 889 public decoder was
not re-emitted or reallocated, no legal carry domain was proved, and there
is no 888-wire or competition-score claim.
