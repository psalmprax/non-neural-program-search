#!/bin/bash
# Study 22, one test seed on two cores. Usage: queue_study22_two_cores.sh <seed>
cd "$(dirname "$0")/../src"
s=$1
python3 run20.py prep $s > ../logs/run22_prep_$s.log 2>&1
python3 run21.py raw $s 0/2 > ../logs/run22_raw_${s}_0.log 2>&1 &
python3 run21.py raw $s 1/2 > ../logs/run22_raw_${s}_1.log 2>&1
wait
python3 run21.py select $s kind=graded K=240 > ../logs/run22_select_${s}_g.log 2>&1 &
(python3 run22.py select $s K=240; python3 run22.py fit $s hand; python3 run22.py fit $s fast) > ../logs/run22_select_$s.log 2>&1
wait
python3 run22.py fit $s graded > ../logs/run22_fit_$s.log 2>&1
python3 run22.py test $s 0/2 > ../logs/run22_test_${s}_0.log 2>&1 &
python3 run22.py test $s 1/2 > ../logs/run22_test_${s}_1.log 2>&1
wait
