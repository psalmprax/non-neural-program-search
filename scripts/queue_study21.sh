#!/bin/bash
# Study 21, one test seed on one core: guides, raw traces, selections, state models, registered arms.
# Usage: queue_study21.sh <seed> [<seed> ...]     (run two of these side by side)
cd "$(dirname "$0")/../src"
for s in "$@"; do
  python3 run20.py prep $s > ../logs/run21_prep_$s.log 2>&1
  python3 run21.py raw $s 0/1 > ../logs/run21_raw_$s.log 2>&1
  python3 run21.py select $s kind=hard K=240 > ../logs/run21_select_$s.log 2>&1
  python3 run21.py select $s kind=hard K=240 side=target tag=_t >> ../logs/run21_select_$s.log 2>&1
  python3 run21.py select $s kind=graded K=240 >> ../logs/run21_select_$s.log 2>&1
  for m in hand hard hard_t graded hand+hard; do python3 run21.py fit $s $m >> ../logs/run21_fit_$s.log 2>&1; done
  python3 run21.py test $s 0/1 > ../logs/run21_test_$s.log 2>&1
done
