#!/bin/bash
# Tsetlin machine variants on development seed 100 only (per-label machines)
export OMP_NUM_THREADS=1
cd "$(dirname "$0")/../src"
while pgrep -f "run11.py 100 tmk,tmk" > /dev/null; do sleep 20; done
i=0
for cfg in "K=256,C=400,T=60,s=6" "K=128,C=200,T=30,s=3" "K=128,C=200,T=30,s=12"; do
  i=$((i+1)); TMK_CFG=$cfg python3 run11.py 100 tmk 30000 _devk$i > ../logs/run11_100_tmk_dev$i.log 2>&1
done
