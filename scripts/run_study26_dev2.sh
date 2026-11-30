#!/bin/bash
# Study 26, development run of all four arms on the 120 development tasks (orders 1 and 2, training seed 100).
cd "$(dirname "$0")/../src"
python3 run26.py run dev 1 0/1 > ../logs/run26_dev_run_1.log 2>&1 &
python3 run26.py run dev 2 0/1 > ../logs/run26_dev_run_2.log 2>&1 &
wait
touch ../logs/run26_dev2.done
