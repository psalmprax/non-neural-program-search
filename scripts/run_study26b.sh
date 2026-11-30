#!/bin/bash
# Study 26, the registered test, restarted after the fix of 30 November (a last line must have the output's type).
# Waits for each guide's timing file (the first script waited for its predictions, which come earlier).
cd "$(dirname "$0")/../src"
L=../logs
R=../results
waitfile() { until [ -f "$1" ]; do sleep 20; done; }
for s in 23 24 25; do waitfile $R/guide26_test_${s}_time.json; done
lane() {
  for k in 1 2 3; do python3 run26.py run test $k $1/2 > $L/run26_run_${k}_$1.log 2>&1; done
}
lane 0 & lane 1 & wait
python3 analyze_study26.py > $L/run26_analysis.log 2>&1
touch $L/run26.done
