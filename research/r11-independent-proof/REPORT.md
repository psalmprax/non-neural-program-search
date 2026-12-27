# R11 independent hybrid STEM proof verification

## Scope and reproducibility
Actual four trained AXIOM-GTC canonical checkpoints (hybrid/classical, seeds 261264/261265) and exact 59-input feature contract. Hybrid architecture: 59→32→8 classical body, real 8-qubit RY/CNOT circuit, 23 readouts and trained scalar projection. No weights retrained. The compiler projects the readout into 68 trigonometric monomials; the independent dense 256-amplitude circuit checks all 23 outputs and actual scores. There is no physical quantum execution; this is a classical evaluation of a real trained quantum-hybrid component, not a standalone language model.

First holdout 176 formulas (128 valid constructive, 48 finite/Kripke-invalid) and independent replication 160 (120 constructive, 40 invalid), separate development panels 88 and 66. Formula structures are alpha-disjoint across panels, with at least five distinct atoms (beyond original four-atom benchmark). Positive certificates and invalid countermodels generated independently. Exact 2,031×59 feature equivalence; 360 reference certificates, 130 invalid countermodels, 4,756 actual successful proof terms checked by separate strict source type kernel. 752 unique formula/term pairs exported to Lean; **Lean executable unavailable; kernel not run.** Two mutated proofs rejected.

## Initial geometric search (first holdout)
Finite min-plus cost potential reorders actual trained action scores. We selected regularization on development seeds only, then tested both seeds independently.

| 32 expansion cap | Frozen ranking | Geometric ranking |
|---|---:|---:|
| Hybrid seed 261264 |97/128|103/128|
| Hybrid seed 261265 |95/128|101/128|
| Classical seed 261264 |92/128|97/128|
| Classical seed 261265 |97/128|102/128|

At cap128 all learned branches solve 112/128; geometry lowers nodes but increases elapsed time (hybrid .56→.82 s, .61→.74 s). This is a node-budget gain, not an elapsed-time win. All 48 negatives rejected. Even high budget fails the same 16 contradiction formulas because existing grammar cannot form conjunction antecedents to derive False in an arbitrary goal. This diagnosis prompted a separate forward compiler; no retrospective improvement was labeled blind.

## Proof-producing forward compiler (replication)
The explicit constructive compiler makes conjunction antecedents, applies typed modus ponens, and checks every proof; introductions and newly constructed facts counted against the resource cap. Frozen geometric/ranking fallback shares the remaining expansion budget. Selection on separate replication development; same final cap for all arms.

| Cap | Mode/seed | Frozen → compiler proofs (of 120) | Model rows frozen → compiler | Median elapsed (3 interleaved repetitions) |
|---:|---|---:|---:|---:|
|32|Hybrid 261264|100→108|2786→1859|.711→.378 s|
|32|Hybrid 261265|99→106|2743→1790|.551→.352 s|
|32|Classical 261264|95→104|2697→1777|.527→.298 s|
|32|Classical 261265|100→107|2774→1835|.591→.425 s|
|128|Hybrid 261264|105→120|3614→2095|.703→.504 s|
|128|Hybrid 261265|105→120|3633→2114|.604→.409 s|
|128|Classical 261264|105→120|3666→2147|.689→.395 s|
|128|Classical 261265|105→120|3559→2040|.740→.340 s|
|128|Symbolic|104→119|N/A|.152→.108 s|

All 40 replication negatives rejected; compiler-only 60/120, high-budget symbolic compiler+fallback 120/120 faster than hybrid. Abstract expansion counts can rise at low cap despite more proofs and fewer learned rows. Timing is single-core, warm model, fresh search caches, shared machine; no hardware claim. The hybrid and classical models both benefit; neither uniquely dominates. The stronger symbolic control is important.

Actual native compiled scalar proof scores versus independent NumPy dense8q full-state score evaluation: 17.53–44.34× median speedup across 1/4/16/128/1024 action rows; max absolute score difference 7.31e-7 across timed rows. Includes differing native/classical body implementation, not a comparison to strongest optimized statevector backend or physical quantum hardware. Seven interleaved repetitions; timing receipts give every sample. Full actual 59-feature and independent 23-readout contract verified separately.

## Replay
Extract archive preserving its two top-level directories. Python with NumPy and SciPy, Linux x86_64 native proof rank artifact (hash pinned); original source, checkpoint snapshots, build script and binary included. Run from r11-independent:
```
python check_feature_contract.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_proof_benchmark.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python run_compiler_replication.py
python verify_proofs.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python timing_replication.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python timing_readout.py
```
Receipts already provided. Fixture generation scripts are separate; frozen fixtures should not be regenerated after selection. No network or remote edits. This is bounded constructive propositional STEM reasoning; not unrestricted mathematics, model training, 64-qubit physical fault-tolerant execution, novel physics, or evidence of general quantum LLM superiority.
