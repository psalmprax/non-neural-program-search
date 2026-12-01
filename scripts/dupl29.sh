#!/bin/bash
# study 29 development: the store modes, solo
cd "$(dirname "$0")/../src"
for v in il st; do [ -f ../results/dupl29_$v.json ] || python3 dupl29.py $v > ../logs29/dupl29_$v.log 2>&1; done
while [ ! -f /home/claude/data/cache20/tasks29_bv_dev.pkl ]; do sleep 60; done
[ -f ../results/dupl29_bv.json ] || python3 dupl29.py bv > ../logs29/dupl29_bv.log 2>&1
