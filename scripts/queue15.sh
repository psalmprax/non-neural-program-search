#!/bin/bash
# Tsetlin machine (per-function machines, setting chosen on development seed 100) on scale-test seeds 3-5
export OMP_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in 3 4 5; do python3 run11.py $s tmk > ../logs/run11_${s}_tmk.log 2>&1; done
