#!/bin/bash
# study 30 test, after the registration is pushed: BUSTLE's 38 and SyGuS's 89 tasks; the plain search once (its order
# is fixed), the scorer three times (training seeds 32, 33, 34). Solo: one search at a time. Resumable.
cd "$(dirname "$0")/../src"
L=../logs30
for s in bustle sygus; do python3 run30.py run $s plain 1 >> $L/test_${s}_plain.log 2>&1; done
for k in 1 2 3; do for s in bustle sygus; do python3 run30.py run $s scored $k >> $L/test_${s}_scored_$k.log 2>&1; done; done
python3 analyze_study30.py > ../results/analysis30_test.txt 2>&1
echo done
