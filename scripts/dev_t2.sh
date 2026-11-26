#!/bin/bash
# T2 alternatives, judged on three development seeds (100-102), 40 unseen of 200 operations
export OMP_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in 100 101 102; do
  python3 run6.py $s 200 blind,match:beta=0.5 2000 _devmatch cold
  GEN_POOL=sym BETA_GEN=0.03 python3 run9.py $s 200 matchgen 1000 _devgen_sym cold
  GEN_POOL=symfix BETA_GEN=0.03 python3 run9.py $s 200 matchgen 1000 _devgen_symfix cold
done
