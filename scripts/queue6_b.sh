#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
cd "$(dirname "$0")/../src"
A=blind,tt,nn_id,nn_desc,perop,rank
python3 run6.py 4 200 $A 20000 "" cold > ../logs/run6_K200_4_cold.log 2>&1
python3 run6.py 4 200 $A > ../logs/run6_K200_4.log 2>&1
python3 run6.py 4 100 $A > ../logs/run6_K100_4.log 2>&1
python3 run6.py 4 24 $A > ../logs/run6_K24_4.log 2>&1
python3 run6.py 5 100 $A > ../logs/run6_K100_5.log 2>&1
python3 run6.py 5 24 $A > ../logs/run6_K24_5.log 2>&1
