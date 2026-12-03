#!/bin/bash
cd "$(dirname "$0")/../src"
for s in dates bustle sygus dev; do python3 explore31.py etl $s t=10 >> ../logs31/dev31e.log 2>&1; done
python3 explore31.py table > ../results/dev31/table.txt 2>&1
echo done >> ../logs31/dev31e.log
