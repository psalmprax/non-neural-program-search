#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in 6 7; do TN_MAXLEN=7 python3 run5_loop.py idiom $s blind,hand,P160,L+,R+ > ../logs/run5_idiom_L7_$s.log 2>&1; done
for s in 3 4 5 6 7; do TN_MAXLEN=5 python3 run5_loop.py uniform $s blind,hand,P160,L+ > ../logs/run5_uniform_L5_$s.log 2>&1; done

