#!/bin/bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in $@; do TN_MAXLEN=7 python3 run10_loop.py idiom $s ALLd _dream > ../logs/run12_dream_idiom_L7_$s.log 2>&1; done
