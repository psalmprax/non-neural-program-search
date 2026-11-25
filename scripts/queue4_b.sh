#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cd "$(dirname "$0")/../src"
python3 run4.py loop 6 hand,sym:full:1,sym:minimal:1,full:full:1 > ../logs/run4_loop_6.log 2>&1
for s in 7 8; do
  python3 run4.py loop $s sym:full:1,sym:minimal:1,full:full:1 > ../logs/run4_loop_$s.log 2>&1
done
TN_MAXLEN=7 python3 run4.py list 8 hand,sym:full:1,full:full:1,sym:minimal:1 > ../logs/run4_list_L7_8.log 2>&1

