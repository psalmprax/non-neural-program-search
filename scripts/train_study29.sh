#!/bin/bash
# study 29 training, development seed (100) and training seeds (32-34): function frequencies, the per-task model
# of the functions (t0), and the pooled universal scorers. The study 28 scorers and traces are reused. No test
# task is involved; this may run before the registration.
cd "$(dirname "$0")/../src"
L=../logs29
for s in 100 32 33 34; do
  for v in il st bv; do
    [ -f ../results/static29_${v}_$s.json ] || python3 run29.py static $v $s > $L/static_${v}_$s.log 2>&1
    [ -f ../results/t0model29_${v}_$s.json ] || python3 run29.py t0 $v $s > $L/t0_${v}_$s.log 2>&1
  done
  [ -f ../results/pooled29_$s.json ] || python3 run29.py pooled $s > $L/pooled_$s.log 2>&1
done
echo done
