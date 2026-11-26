#!/bin/bash
# T3d, over-matched control: the combined loop without practice tasks (ALL) given 600 candidates per
# unsolved task per round instead of 300, so that it uses at least the executions ALLd used
# (the 450-candidate control of T3c fell 17% short)
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=600
cd "$(dirname "$0")/../src"
while pgrep -f "queue13.sh" > /dev/null; do sleep 30; done
for s in "$@"; do python3 run10_loop.py idiom $s ALL _b600 > ../logs/run13_b600_$s.log 2>&1; done
