#!/bin/bash
# Study 21, one test seed on two cores (the steps that can be split run side by side). Usage: queue_study21_two_cores.sh <seed>
cd "$(dirname "$0")/../src"
s=$1
python3 run20.py prep $s > ../logs/run21_prep_$s.log 2>&1
python3 run21.py raw $s 0/2 > ../logs/run21_raw_${s}_0.log 2>&1 &
python3 run21.py raw $s 1/2 > ../logs/run21_raw_${s}_1.log 2>&1
wait
python3 run21.py select $s kind=graded K=240 > ../logs/run21_select_${s}_g.log 2>&1 &
(python3 run21.py select $s kind=hard K=240; python3 run21.py select $s kind=hard K=240 side=target tag=_t; python3 run21.py fit $s hand) > ../logs/run21_select_$s.log 2>&1
wait
(python3 run21.py fit $s graded; python3 run21.py fit $s hard_t) > ../logs/run21_fit_${s}_a.log 2>&1 &
(python3 run21.py fit $s hard; python3 run21.py fit $s hand+hard) > ../logs/run21_fit_${s}_b.log 2>&1
wait
python3 run21.py test $s 0/2 > ../logs/run21_test_${s}_0.log 2>&1 &
python3 run21.py test $s 1/2 > ../logs/run21_test_${s}_1.log 2>&1
wait
