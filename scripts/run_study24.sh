#!/bin/bash
# Study 24: the benchmark's and the own test tasks, six guides, the matched state models, and the test runs
# (two processes at a time). Stops at the first step that fails. The benchmark's six files must have been
# converted first: python3 -I src/exedec_convert.py <folder> <cache>/exedec_tasks.json
set -e
cd "$(dirname "$0")/../src"
python3 run24.py tasks test 21 > ../logs/run24_test_tasks.log 2>&1
for pair in "15 18" "16 19" "17 20"; do
  set -- $pair
  python3 run24.py guide zero $1 test > ../logs/run24_test_guide_zero_$1.log 2>&1 &
  p=$!
  python3 run24.py guide matched $2 test > ../logs/run24_test_guide_matched_$2.log 2>&1
  wait $p
done
for s in 18 19 20; do
  b=$((s + 4000))
  python3 run24.py s23 raw $b 0/2 > ../logs/run24_test_raw_${b}_0.log 2>&1 &
  p=$!
  python3 run24.py s23 raw $b 1/2 > ../logs/run24_test_raw_${b}_1.log 2>&1
  wait $p
  python3 run24.py s23 fit $b hand+pairs > ../logs/run24_test_fit_$b.log 2>&1
  python3 run24.py s23 select $b > ../logs/run24_test_select_$b.log 2>&1
  python3 run24.py s23 pairselect $b >> ../logs/run24_test_select_$b.log 2>&1
  python3 run24.py s23 fit $b typed+genpairs >> ../logs/run24_test_fit_$b.log 2>&1
done
for cs in "zero 15" "matched 18" "zero 16" "matched 19" "zero 17" "matched 20"; do
  set -- $cs
  python3 run24.py run test $1 $2 0/2 > ../logs/run24_test_run_$1_$2_0.log 2>&1 &
  p=$!
  python3 run24.py run test $1 $2 1/2 > ../logs/run24_test_run_$1_$2_1.log 2>&1
  wait $p
  echo "$1 $2 finished $(date +%H:%M:%S)" >> ../logs/run24_test_queue.log
done
touch ../logs/run24_test.done
