#!/bin/bash
# T3c, compute-matched control: the combined loop without practice tasks (ALL) given 450 candidates per
# unsolved task per round instead of 300, about the executions ALLd used; after the frontier dev run
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=450
cd "$(dirname "$0")/../src"
while pgrep -f "queue12.sh|dev_f.sh" > /dev/null; do sleep 30; done
for s in "$@"; do python3 run10_loop.py idiom $s ALL _b450 > ../logs/run13_b450_$s.log 2>&1; done
