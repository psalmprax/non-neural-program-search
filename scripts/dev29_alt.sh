#!/bin/bash
# study 29 development: alternation in threads (stages A and B ran the first version), seed 100, first 30 tasks per
# cell, orders 1-3. One run at a time.
cd "$(dirname "$0")/../src"
L=../logs29
for v in il st bv; do
  for k in 1 2 3; do python3 run29.py run $v dev $k 0/1 arms=alt n_first=30 sub=alt >> $L/dev_alt_$v.log 2>&1; done
done
echo done
