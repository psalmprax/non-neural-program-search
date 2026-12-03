#!/bin/bash
cd "$(dirname "$0")/../src"
while ! grep -q "^done" ../logs31/dev31c.log 2>/dev/null; do sleep 30; done
rm -f ../results/dev31/views_split_dates.json
python3 explore31.py views_split dates t=10 >> ../logs31/dev31d.log 2>&1
python3 explore31.py table > ../results/dev31/table.txt 2>&1
echo done >> ../logs31/dev31d.log
