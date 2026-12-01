#!/bin/bash
# study 29 development preparation (seed 100). The 6-line bit-vector tasks (slow to check: each kept task needs
# the whole 5-line space searched) run in two processes beside the rest.
cd "$(dirname "$0")/../src"
C=/home/claude/data/cache20; L=../logs29
# one process: checking a 6-line bit-vector task searches the whole 5-line space (about 4 GB; two at once ran out of memory)
[ -f $C/tasks29_bv_dev.pkl ] || python3 run29.py tasks bv dev 100 40 workers=1 n_hard=20 > $L/dev_tasks_bv.log 2>&1 &
[ -f ../results/select29_bv_100.json ] || python3 run29.py select bv 100 > $L/dev_select_bv.log 2>&1
for v in il st; do [ -f $C/tasks29_${v}_dev.pkl ] || python3 run29.py tasks $v dev 100 40 workers=1 > $L/dev_tasks_$v.log 2>&1; done
for v in il st bv; do
  [ -f ../results/static29_${v}_100.json ] || python3 run29.py static $v 100 > $L/dev_static_$v.log 2>&1
  [ -f ../results/t0model29_${v}_100.json ] || python3 run29.py t0 $v 100 > $L/dev_t0_$v.log 2>&1
done
[ -f ../results/pooled29_100.json ] || python3 run29.py pooled 100 > $L/dev_pooled.log 2>&1
wait
echo done
