#!/bin/bash
# H2: every winning loop part together: library as actions, matching round 0, practice tasks (ALLd)
# and 600 candidates per unsolved task per round, on pools 10-14
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=600
cd "$(dirname "$0")/../src"
for s in "$@"; do python3 run10_loop.py idiom $s ALLd _d600 > ../logs/run16_d600_$s.log 2>&1; done
