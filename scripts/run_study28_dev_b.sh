#!/bin/bash
# Study 28, development batch b (seed 100), after the universal features were made faster: the scorer arms at zref -3.
cd "$(dirname "$0")/../src"
L=../logs
for v in il st bv; do
  python3 run28.py run $v dev 1 0/2 'arms=gen@z-3#b,uni@z-3#b,uni_pool@z-3#b,uni_loo@z-3#b' sub=b >> $L/run28_dev_b_${v}_0.log 2>&1 &
  python3 run28.py run $v dev 1 1/2 'arms=gen@z-3#b,uni@z-3#b,uni_pool@z-3#b,uni_loo@z-3#b' sub=b >> $L/run28_dev_b_${v}_1.log 2>&1
  wait
done
touch $L/run28_dev_b.done
