#!/bin/bash
# Study 25, the registered test (docs/prereg_study25.md). Two lanes, one per core.
cd "$(dirname "$0")/../src"
L=../logs
python3 run25.py tasks test 22 200 > $L/run25_tasks.log 2>&1 || exit 1
waitfor() { until [ -f "/home/claude/data/cache20/guide25_test_$1.npy" ]; do sleep 20; done; }
laneA() {
  python3 run25.py guide test 18 > $L/run25_guide_18.log 2>&1
  python3 run25.py guide test 20 > $L/run25_guide_20.log 2>&1
  for s in 18 19 20; do waitfor $s; python3 run25.py learned test $s 0/2 > $L/run25_learned_${s}_0.log 2>&1; done
  python3 run25.py exedec 1 0/2 > $L/run25_exedec_0.log 2>&1
}
laneB() {
  python3 run25.py guide test 19 > $L/run25_guide_19.log 2>&1
  for k in 1 2 3; do python3 run25.py oe test $k 0/1 > $L/run25_oe_$k.log 2>&1; done
  python3 run25.py ambiguity test 0/1 > $L/run25_ambiguity.log 2>&1
  for s in 18 19 20; do waitfor $s; python3 run25.py learned test $s 1/2 > $L/run25_learned_${s}_1.log 2>&1; done
  python3 run25.py exedec 1 1/2 > $L/run25_exedec_1.log 2>&1
}
laneA & laneB & wait
python3 analyze_study25.py > $L/run25_analysis.log 2>&1
touch $L/run25.done
