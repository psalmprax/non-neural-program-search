#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
A="tt_drop,prod(tt_drop,match,0.25),nn_drop,prod(nn_drop,match,0.25)"
python3 run9.py 3 200 "$A" > ../logs/run9_K200_3.log 2>&1
python3 run9.py 4 200 "$A" > ../logs/run9_K200_4.log 2>&1
python3 run9.py 5 200 "$A" > ../logs/run9_K200_5.log 2>&1
