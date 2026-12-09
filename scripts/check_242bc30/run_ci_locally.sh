#!/bin/bash
# Run the commands of both CI workflows outside CI, one step at a time, and record which pass.
#
# Usage: run_ci_locally.sh PYTHON REPOSITORY OUT_DIR
#   PYTHON      interpreter with `pip install -e ".[core-tests,quantum,chemistry,materials,qec]"` done (CI: Python 3.12)
#   REPOSITORY  checkout to test
#   OUT_DIR     logs, benchmark reports and progress.txt go here
# The commands are those of .github/workflows/core.yml and qphase.yml at pull request head 242bc30. If a workflow
# changes, change this list with it. A last step, broad_suite, is not a CI step: it runs the whole test directory
# (python -m pytest -q -rs from src/), as section 8.2 of docs/implementation_and_validation_spec.md asks.
# A step already marked ok in OUT_DIR/progress.txt is not run again.
set -u
PY="$1"; ROOT="$(cd "$2" && pwd)"; OUT="$3"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
step() {
  name="$1"; shift
  if grep -q "^$name ok" "$OUT/progress.txt" 2>/dev/null; then return; fi
  start=$(date +%s)
  if "$@" > "$OUT/$name.log" 2>&1; then verdict=ok; else verdict=FAILED; fi
  echo "$name $verdict $(( $(date +%s) - start ))s | $(grep -E 'passed|failed|error' "$OUT/$name.log" | tail -1 | cut -c1-80)" >> "$OUT/progress.txt"
}
T="-q -rs -p no:cacheprovider"
cd "$ROOT"
step core_compile "$PY" -m compileall -q src/scientia_x scripts/run_scientia_x_benchmark.py scripts/run_scientia_x_adaptive_benchmark.py scripts/run_scientia_x_uncertainty_benchmark.py scripts/run_scientia_x_proposer_benchmark.py scripts/run_scientia_x_allocation_benchmark.py scripts/run_scientia_x_real_allocation_benchmark.py scripts/run_scientia_x_evolutionary_checkpoint_benchmark.py scripts/run_scientia_x_continuous_benchmark.py scripts/run_scientia_x_continuous_rejuvenation_benchmark.py
cd "$ROOT/src"
step core_tests "$PY" -m pytest test_xe.py test_sx.py test_strings.py test_cmx.py test_superopt.py test_hybrid_all.py test_nnps.py test_nnps_search.py test_scientia_x.py test_scientia_x_benchmark.py test_scientia_x_adaptive.py test_scientia_x_uncertainty.py test_scientia_x_proposers.py test_scientia_x_verification.py test_scientia_x_memory.py test_scientia_x_allocation.py test_scientia_x_real_allocation.py test_scientia_x_evolutionary_checkpoint.py test_scientia_x_continuous.py $T
step core_categorical "$PY" -m pytest test_qec_x_categorical.py $T
cd "$ROOT"
step bench_001 "$PY" scripts/run_scientia_x_benchmark.py --trials 500 --seed 20261208 --cost-budget 1.10 --output "$OUT/scientia-x-benchmark-001.json"
step bench_002 "$PY" scripts/run_scientia_x_adaptive_benchmark.py --output "$OUT/scientia-x-benchmark-002.json"
step bench_003 "$PY" scripts/run_scientia_x_uncertainty_benchmark.py --output "$OUT/scientia-x-benchmark-003.json"
step bench_proposers "$PY" scripts/run_scientia_x_proposer_benchmark.py --seed 20261208 --replicates 3 --evaluation-budget 1000 --work-budget 4000 --output "$OUT/scientia-x-proposer-benchmark-001.json"
step bench_allocation "$PY" scripts/run_scientia_x_allocation_benchmark.py --seed 20261208 --replicates 200 --total-work-units 12000 --chunk-work-units 100 --min-exploration-chunks 3 --bootstrap-samples 2000 --output "$OUT/scientia-x-allocation-benchmark-001.json"
step bench_real_allocation "$PY" scripts/run_scientia_x_real_allocation_benchmark.py --seed 20261208 --replicates-per-family 24 --chunk-work-units 500 --evaluation-budget 1000 --min-exploration-chunks 2 --bootstrap-samples 2000 --output "$OUT/scientia-x-real-allocation-benchmark-001.json"
step bench_checkpoint "$PY" scripts/run_scientia_x_evolutionary_checkpoint_benchmark.py --seed 20261208 --replicates 3 --output "$OUT/scientia-x-evolutionary-checkpoint-benchmark-001.json"
step bench_continuous "$PY" scripts/run_scientia_x_continuous_benchmark.py --output "$OUT/scientia-x-continuous-benchmark-001.json"
step bench_rejuvenation "$PY" scripts/run_scientia_x_continuous_rejuvenation_benchmark.py --output "$OUT/scientia-x-continuous-rejuvenation-benchmark-002.json"
cd "$ROOT/src"
step core_earlier_studies "$PY" -m pytest test_distsearch.py test_engine3.py test_oe.py test_oeg.py test_run24.py test_side.py test_study23.py $T
cd "$ROOT"
step qphase_tests "$PY" -m pytest src/test_qphase.py src/test_qphase_extended.py src/test_qphase_n.py src/test_qphase_n_search.py src/test_qphase_n_ensemble.py src/test_qphase_n_resources.py src/test_scientific_search.py src/test_equation_discovery.py src/test_dynamics_discovery.py src/test_reaction_network_discovery.py src/test_population_dynamics.py src/test_molecular_discovery.py src/test_materials_discovery.py src/test_spectral_discovery.py src/test_reactant_only_mechanism_discovery.py src/test_molecular_io.py src/test_reaction_energy.py src/test_cid_physics.py src/test_reaction_pathway_discovery.py src/test_spectral_physics.py src/test_materials_features.py src/test_materials_io.py src/test_ase_calculations.py src/test_qec_x.py src/test_qec_x_advanced.py src/test_qec_x_temporal.py src/test_constructive_qec_general.py src/test_qec_x_categorical.py src/test_constructive_qec.py src/test_constructive_qec_circuit.py src/test_qec_candidate_circuit_eval.py $T
step qec_general_search "$PY" scripts/run_qec_general_search.py --trials 64 --seed 20261207 --output "$OUT/qec-general-search.json"
step qec_general_circuit "$PY" scripts/run_qec_general_circuit_benchmark.py --rounds 2 --shots 64 --seed 20261208 --max-fault-events 50000 --output "$OUT/qec-general-circuit.json"
step qphase_benchmark bash -c "'$PY' src/qphase_benchmark.py --time-limit 8 > '$OUT/qphase-benchmark.json'"
step qphase_synthesis "$PY" scripts/bench_qphase.py --time-limit 8 --seed 20261206
step qphase_n_scaling bash -c "'$PY' scripts/bench_qphase_n_scaling.py --time-limit-per-case 0.4 --max-states 5000 --seed 20261206 > '$OUT/qphase-n-scaling-benchmark.json'"
cd "$ROOT/src"
step broad_suite "$PY" -m pytest $T
cd "$ROOT"
echo done >> "$OUT/progress.txt"
