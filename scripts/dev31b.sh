#!/bin/bash
# study 31 development, part 2: date, time and number views (runs after dev31.sh)
cd "$(dirname "$0")/../src"
while ! grep -q "^done" ../logs31/dev31.log 2>/dev/null; do sleep 30; done
for cfg in plain split_unl_p6 views_split_unl_p6; do python3 explore31.py $cfg dates t=10 >> ../logs31/dev31b.log 2>&1; done
for cfg in views_split_unl_p6 views3_split_unl_p6; do
  for s in bustle sygus dev; do python3 explore31.py $cfg $s t=10 >> ../logs31/dev31b.log 2>&1; done
done
python3 explore31.py views3_split_unl_p6 dates t=10 >> ../logs31/dev31b.log 2>&1
python3 explore31.py table > ../results/dev31/table.txt 2>&1
echo done >> ../logs31/dev31b.log
