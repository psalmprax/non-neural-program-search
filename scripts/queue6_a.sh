#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
A=blind,tt,nn_id,nn_desc,perop,rank
python3 run6.py 3 200 $A 20000 "" cold > ../logs/run6_K200_3_cold.log 2>&1
python3 run6.py 3 200 $A > ../logs/run6_K200_3.log 2>&1
python3 run6.py 3 100 $A > ../logs/run6_K100_3.log 2>&1
python3 run6.py 3 24 $A > ../logs/run6_K24_3.log 2>&1
python3 run6.py 5 200 $A 20000 "" cold > ../logs/run6_K200_5_cold.log 2>&1
python3 run6.py 5 200 $A > ../logs/run6_K200_5.log 2>&1
