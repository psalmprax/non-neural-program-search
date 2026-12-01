#!/bin/bash
# study 29 development, stage A (seed 100, order 1, first 30 tasks of each cell): lambda screen. One run at a time.
cd "$(dirname "$0")/../src"
L=../logs29
while pgrep -f dupl29.py > /dev/null; do sleep 30; done
A=plain,static@0.5,static@1,static@2,t0@0.5,t0@1,t0@2,gen,gen_static@0.5,gen_static@1,alt
for v in il st bv; do
  python3 run29.py run $v dev 1 0/1 arms=$A n_first=30 sub=a >> $L/dev_a_$v.log 2>&1
done
echo done
