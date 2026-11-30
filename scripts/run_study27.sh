#!/bin/bash
# Study 27, test (run only after docs/prereg_study27.* are committed and pushed).
# Lane A: the test tasks (seed 30), then the per-line guide for each training seed.
# Lane B: for each training seed, the traces and the hand scorer (as study 26), the traces with every generated
#         relation, the choice of 50 and the generated scorers.
# Then the runs: three orders, two parts each.
cd "$(dirname "$0")/../src"
L=../logs
laneA() {
  python3 run26.py tasks test27 30 150 > $L/run27_test_tasks.log 2>&1
  for s in 27 28 29; do python3 run26.py guide test27 $s > $L/run27_test_guide_$s.log 2>&1; done
}
laneB() {
  for s in 27 28 29; do
    python3 run26.py traces $s 0/2 > $L/run27_traces26_${s}_0.log 2>&1 && python3 run26.py traces $s 1/2 > $L/run27_traces26_${s}_1.log 2>&1
    python3 run26.py scorer $s > $L/run27_scorer26_$s.log 2>&1
    python3 run27.py traces $s 0/2 > $L/run27_traces27_${s}_0.log 2>&1 && python3 run27.py traces $s 1/2 > $L/run27_traces27_${s}_1.log 2>&1
    python3 run27.py select $s > $L/run27_select_$s.log 2>&1
  done
}
laneA & laneB & wait
touch $L/run27_prep.done
ARMS=$(python3 -c "import json; print(','.join(json.load(open('../docs/prereg_study27.json'))['arms']))")
for k in 1 2 3; do
  python3 run27.py run test27 $k 0/2 arms=$ARMS > $L/run27_test_${k}_0.log 2>&1 &
  python3 run27.py run test27 $k 1/2 arms=$ARMS > $L/run27_test_${k}_1.log 2>&1
  wait
done
python3 analyze_study27.py > $L/run27_analysis.log 2>&1
touch $L/run27_test.done
