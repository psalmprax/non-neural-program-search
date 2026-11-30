#!/bin/bash
# Study 26, development (seed 100 only).
cd "$(dirname "$0")/../src"
L=../logs
( python3 run26.py tasks dev 100 40 > $L/run26_dev_tasks.log 2>&1
  python3 run26.py guide dev 100 > $L/run26_dev_guide.log 2>&1 ) &
( python3 run26.py traces 100 0/1 > $L/run26_dev_traces.log 2>&1
  python3 run26.py scorer 100 > $L/run26_dev_scorer.log 2>&1 ) &
wait
touch $L/run26_dev.done
