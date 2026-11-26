#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
for s in $@; do
  TN_MAXLEN=7 python3 run10_loop.py idiom $s ALL > ../logs/run10_idiom_L7_$s.log 2>&1
  TN_MAXLEN=7 python3 run5_loop.py idiom $s L+ _s10 > ../logs/run10_s5best_idiom_L7_$s.log 2>&1
done
