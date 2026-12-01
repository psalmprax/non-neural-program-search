#!/bin/bash
# study 29 development, stage B (seed 100, first 30 tasks of each cell): the chosen lambdas (0.5) for orders 2 and
# 3 (order 1: stage A), and the pooled scorers on the hard cells, orders 1-3. One run at a time.
cd "$(dirname "$0")/../src"
L=../logs29
for v in il st bv; do
  for k in 2 3; do python3 run29.py run $v dev $k 0/1 n_first=30 sub=b >> $L/dev_b_$v.log 2>&1; done
done
for v in il st bv; do
  H=$(python3 -c "import run29;print(run29.HARD['$v'])")
  for k in 1 2 3; do python3 run29.py run $v dev $k 0/1 arms=uni_m,pool,pool3,pool3_id,loo3 cells=$H n_first=30 sub=pooled >> $L/dev_pooled_$v.log 2>&1; done
done
echo done
