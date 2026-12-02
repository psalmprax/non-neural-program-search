#!/bin/bash
# study 30 development, batch a (synthetic development tasks, seed 100): plain and the scorer at zref -1, -2, -3; one run at a time
cd "$(dirname "$0")/../src"
L=../logs30
python3 run30.py run dev plain 1 t_max=10 sub=a >> $L/dev_a.log 2>&1
for z in -1 -2 -3; do python3 run30.py run dev scored 1 t_max=10 zref=$z sub=a_z$z >> $L/dev_a.log 2>&1; done
echo done >> $L/dev_a.log
