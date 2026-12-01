#!/bin/bash
# Study 28, development (seed 100): tasks (60 per cell), traces, scorers, then the runs. No test task exists.
cd "$(dirname "$0")/../src"
L=../logs
laneA() {
  for v in il st bv; do python3 run28.py tasks $v dev 100 60 > $L/run28_dev_tasks_$v.log 2>&1; done
}
laneB() {
  for v in il st bv; do
    python3 run28.py traces $v 100 0/2 > $L/run28_dev_traces_${v}_0.log 2>&1
    python3 run28.py traces $v 100 1/2 > $L/run28_dev_traces_${v}_1.log 2>&1
    python3 run28.py select $v 100 > $L/run28_dev_select_$v.log 2>&1
  done
  python3 run28.py pooled 100 > $L/run28_dev_pooled.log 2>&1
}
laneA & laneB & wait
touch $L/run28_dev_prep.done
for v in il st bv; do
  python3 run28.py run $v dev 1 0/2 arms=plain,gen,uni,uni_pool,uni_loo,gen@z-1,gen@z-3 sub=a > $L/run28_dev_run_${v}_0.log 2>&1 &
  python3 run28.py run $v dev 1 1/2 arms=plain,gen,uni,uni_pool,uni_loo,gen@z-1,gen@z-3 sub=a > $L/run28_dev_run_${v}_1.log 2>&1
  wait
done
touch $L/run28_dev.done
