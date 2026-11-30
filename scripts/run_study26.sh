#!/bin/bash
# Study 26, the registered test (docs/prereg_study26.md). Two lanes, one per core.
cd "$(dirname "$0")/../src"
L=../logs
C=/home/claude/data/cache20
waitfile() { until [ -f "$1" ]; do sleep 20; done; }
laneA() {
  python3 run26.py tasks test 26 150 > $L/run26_tasks.log 2>&1
  python3 run26.py guide test 23 > $L/run26_guide_23.log 2>&1
  python3 run26.py guide test 25 > $L/run26_guide_25.log 2>&1
  for k in 1 2 3; do s=$((22 + k)); waitfile $C/guide26_test_$s.npy; waitfile $C/scorer26_$s.txt
    python3 run26.py run test $k 0/2 > $L/run26_run_${k}_0.log 2>&1; done
}
laneB() {
  for s in 23 24 25; do python3 run26.py traces $s 0/1 > $L/run26_traces_$s.log 2>&1; python3 run26.py scorer $s > $L/run26_scorer_$s.log 2>&1; done
  waitfile $C/tasks26_test.pkl
  python3 run26.py guide test 24 > $L/run26_guide_24.log 2>&1
  for k in 1 2 3; do s=$((22 + k)); waitfile $C/guide26_test_$s.npy; waitfile $C/scorer26_$s.txt
    python3 run26.py run test $k 1/2 > $L/run26_run_${k}_1.log 2>&1; done
}
laneA & laneB & wait
python3 analyze_study26.py > $L/run26_analysis.log 2>&1
touch $L/run26.done
