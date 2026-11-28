#!/bin/bash
# Study 22, one test seed on one core: guides, raw traces, selections, state models, registered arms.
# Usage: queue_study22.sh <seed> [<seed> ...]     (run two of these side by side)
cd "$(dirname "$0")/../src"
for s in "$@"; do
  python3 run20.py prep $s > ../logs/run22_prep_$s.log 2>&1
  python3 run21.py raw $s 0/1 > ../logs/run22_raw_$s.log 2>&1
  python3 run22.py select $s K=240 > ../logs/run22_select_$s.log 2>&1
  python3 run21.py select $s kind=graded K=240 >> ../logs/run22_select_$s.log 2>&1
  for m in hand fast graded; do python3 run22.py fit $s $m >> ../logs/run22_fit_$s.log 2>&1; done
  python3 run22.py test $s 0/1 > ../logs/run22_test_$s.log 2>&1
done
