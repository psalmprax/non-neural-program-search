#!/bin/bash
# Study 28, development runs (seed 100); resumable: each run skips tasks already in its result file.
cd "$(dirname "$0")/../src"
L=../logs
for v in il st bv; do
  python3 run28.py run $v dev 1 0/2 arms=plain,gen,uni,uni_pool,uni_loo,gen@z-1,gen@z-3 sub=a >> $L/run28_dev_run_${v}_0.log 2>&1 &
  python3 run28.py run $v dev 1 1/2 arms=plain,gen,uni,uni_pool,uni_loo,gen@z-1,gen@z-3 sub=a >> $L/run28_dev_run_${v}_1.log 2>&1
  wait
done
touch $L/run28_dev.done
