#!/bin/bash
# Study 27, a second development set (seed 100, offset 700, 80 tasks per cell) and its guide
cd "$(dirname "$0")/../src"
L=../logs
python3 -c "import run26; run26.tasks('dev2', 100, 80, off=700)" > $L/run27_dev2_tasks.log 2>&1
python3 run26.py guide dev2 100 > $L/run27_dev2_guide.log 2>&1
touch $L/run27_dev2_tasks.done
