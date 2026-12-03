#!/bin/bash
# study 31 development: configurations of the string search on development sets (10 s a task), one at a time
cd "$(dirname "$0")/../src"
for cfg in plain split split_unl split_unl_p6 split_unl_p3 split_unl_p10 split_unl_p6_pat2 scored_split_unl_p6; do
  for s in bustle sygus dev; do python3 explore31.py $cfg $s t=10 >> ../logs31/dev31.log 2>&1; done
done
python3 explore31.py table > ../results/dev31/table.txt 2>&1
echo done >> ../logs31/dev31.log
