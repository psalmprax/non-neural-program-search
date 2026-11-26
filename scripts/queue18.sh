#!/bin/bash
# H2c, compute control for H2: the combined loop without practice tasks (ALL) given 800 candidates per
# unsolved task per round, so that it uses about the executions of the all-parts loop (780k)
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=800
cd "$(dirname "$0")/../src"
while pgrep -f "queue16.sh" > /dev/null; do sleep 30; done
for s in "$@"; do python3 run10_loop.py idiom $s ALL _b800 > ../logs/run13_b800_$s.log 2>&1; done
