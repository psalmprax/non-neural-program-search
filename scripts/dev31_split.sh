#!/bin/bash
# development for study 31 (BUSTLE and SyGuS are development data now): the splitting step, plain and scored
cd "$(dirname "$0")/../src"
for s in bustle sygus; do
  python3 run30.py run $s plain 1 split=1 sub=split >> ../logs31/dev_split.log 2>&1
  python3 run30.py run $s scored 1 split=1 sub=split >> ../logs31/dev_split.log 2>&1
done
python3 run30.py run dev plain 1 split=1 sub=split t_max=10 >> ../logs31/dev_split.log 2>&1
python3 run30.py run dev scored 1 split=1 sub=split t_max=10 zref=-3 >> ../logs31/dev_split.log 2>&1
echo done >> ../logs31/dev_split.log
