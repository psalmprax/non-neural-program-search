#!/bin/bash
# study 31 development, part 3 (after p6 showed no gain): patience, scorer, few unlabeled rows, views
cd "$(dirname "$0")/../src"
while pgrep -f "explore31.py split_unl_p6 dev" > /dev/null; do sleep 20; done
for cfg in plain split views_split; do python3 explore31.py $cfg dates t=10 >> ../logs31/dev31c.log 2>&1; done
for cfg in scored_split split_pat2 split_unl5; do
  for s in bustle sygus dev; do python3 explore31.py $cfg $s t=10 >> ../logs31/dev31c.log 2>&1; done
done
for s in bustle sygus; do python3 explore31.py views_split $s t=10 >> ../logs31/dev31c.log 2>&1; done
python3 explore31.py views_scored_split dates t=10 >> ../logs31/dev31c.log 2>&1
python3 explore31.py table > ../results/dev31/table.txt 2>&1
echo done >> ../logs31/dev31c.log
