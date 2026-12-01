#!/bin/bash
# Study 28, test (run only after docs/prereg_study28.* are committed and pushed). Resumable: every step that has
# its output already is skipped, and the runs skip tasks already in their result files.
cd "$(dirname "$0")/../src"
L=../logs
C=${NNPS_CACHE20:-/home/claude/data/cache20}
laneA() {
  for v in il st bv; do
    [ -f $C/tasks28_${v}_test28.pkl ] || python3 run28.py tasks $v test28 31 100 >> $L/run28_test_tasks_$v.log 2>&1
  done
}
laneB() {
  for s in 32 33 34; do
    for v in il st bv; do
      for p in 0 1; do
        [ -f $C/traces28_${v}_${s}_${p}of2.npz ] || python3 run28.py traces $v $s $p/2 >> $L/run28_test_traces_${v}_${s}.log 2>&1
      done
      [ -f ../results/select28_${v}_${s}.json ] || python3 run28.py select $v $s >> $L/run28_test_select_${v}_${s}.log 2>&1
    done
    [ -f ../results/pooled28_${s}.json ] || python3 run28.py pooled $s >> $L/run28_test_pooled_${s}.log 2>&1
  done
}
laneA & laneB & wait
touch $L/run28_prep.done
ARMS=$(python3 -c "import json; print(','.join(json.load(open('../docs/prereg_study28.json'))['arms']))")
for k in 1 2 3; do
  for v in il st bv; do
    python3 run28.py run $v test28 $k 0/2 arms=$ARMS >> $L/run28_test_${v}_${k}_0.log 2>&1 &
    python3 run28.py run $v test28 $k 1/2 arms=$ARMS >> $L/run28_test_${v}_${k}_1.log 2>&1
    wait
  done
done
python3 analyze_study28.py > $L/run28_analysis.log 2>&1
touch $L/run28_test.done
