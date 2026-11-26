#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
for s in 10 11 12; do TN_MAXLEN=7 python3 run7_loop.py idiom $s P_tt,L_tt,P_tree,L_tree,L_blind,blind > ../logs/run7_idiom_L7_$s.log 2>&1; done
for s in 10 11; do TN_MAXLEN=5 python3 run7_loop.py uniform $s P_tt,L_tt,P_tree,L_tree > ../logs/run7_uniform_L5_$s.log 2>&1; done
