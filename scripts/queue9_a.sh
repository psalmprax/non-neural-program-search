#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
A="tt_drop,prod(tt_drop,match,0.25),nn_drop,prod(nn_drop,match,0.25)"
python3 run9.py 3 200 "$A" 20000 "" cold > ../logs/run9_K200_3_cold.log 2>&1
python3 run9.py 4 200 "$A" 20000 "" cold > ../logs/run9_K200_4_cold.log 2>&1
python3 run9.py 5 200 "$A" 20000 "" cold > ../logs/run9_K200_5_cold.log 2>&1
for s in 3 4 5; do BETA_GEN=0.03 python3 run9.py $s 200 matchgen 1000 _gen cold > ../logs/run9_gen_K200_${s}_cold.log 2>&1; done
