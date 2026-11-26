#!/bin/bash
# frontier practice tasks (ALLf) on development pool 100, after queue12 finishes
export OMP_NUM_THREADS=1 TN_MAXLEN=7
cd "$(dirname "$0")/../src"
while pgrep -f queue12.sh > /dev/null; do sleep 30; done
python3 run10_loop.py idiom 100 ALLf > ../logs/run13_frontier_dev100.log 2>&1
