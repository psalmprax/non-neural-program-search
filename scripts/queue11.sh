#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
while pgrep -f "run11.py 100" > /dev/null; do sleep 30; done
for s in 3 4 5; do python3 run11.py $s "trees,nn,match,trees*match,nn*match,blind" > ../logs/run11_$s.log 2>&1; done
