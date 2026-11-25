#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in 6 7 8; do
  TN_MAXLEN=5 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1,full:minimal:1,sym:full:1:60 > ../logs/run4_list_L5_$s.log 2>&1
done
for s in 6 7; do
  TN_MAXLEN=7 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1 > ../logs/run4_list_L7_$s.log 2>&1
done

