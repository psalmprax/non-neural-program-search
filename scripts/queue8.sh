#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
for s in 3 4 5; do
  for K in 24 100 200; do python3 run6.py $s $K blind,match:beta=0.5 2000 _match > ../logs/run8_match_K${K}_$s.log 2>&1; done
  python3 run6.py $s 200 blind,match:beta=0.5 2000 _match cold > ../logs/run8_match_K200_${s}_cold.log 2>&1
done
for s in 10 11 12 13 14; do TN_MAXLEN=7 python3 run7_loop.py idiom $s L_tree+m0,L_tt+m0,P_tree+m0 _m0 > ../logs/run8_idiom_L7_$s.log 2>&1; done
