#!/bin/bash
# Study 25, development (seed 100 only): every step of the test on 240 development tasks.
cd "$(dirname "$0")/../src"
python3 run25.py guide dev 100 > ../logs/run25_dev_guide.log 2>&1 &
( for k in 1 2 3; do python3 run25.py oe dev $k 0/1 > ../logs/run25_dev_oe_$k.log 2>&1; done
  python3 run25.py ambiguity dev 0/1 > ../logs/run25_dev_ambiguity.log 2>&1 ) &
wait
python3 run25.py learned dev 100 0/2 > ../logs/run25_dev_learned_0.log 2>&1 &
python3 run25.py learned dev 100 1/2 > ../logs/run25_dev_learned_1.log 2>&1 &
wait
touch ../logs/run25_dev.done
