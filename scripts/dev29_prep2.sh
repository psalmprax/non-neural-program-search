#!/bin/bash
# study 29 development preparation, rest (seed 100)
cd "$(dirname "$0")/../src"
L=../logs29
for v in il st bv; do
  [ -f ../results/static29_${v}_100.json ] || python3 run29.py static $v 100 > $L/dev_static_$v.log 2>&1
  [ -f ../results/t0model29_${v}_100.json ] || python3 run29.py t0 $v 100 > $L/dev_t0_$v.log 2>&1
done
[ -f ../results/pooled29_100.json ] || python3 run29.py pooled 100 > $L/dev_pooled.log 2>&1
echo done
