#!/bin/bash
# Development checks before study 25 (exploratory; seed 100 only). Two lanes, one per core.
cd "$(dirname "$0")/../src"
lane() {
  p=$1
  python3 explore25.py raw2 $p/2 > ../logs/explore25_raw2_$p.log 2>&1
  python3 run24.py s23 raw 5200 $p/2 > ../logs/explore25_raw1x_$p.log 2>&1
  python3 explore25.py filter $p/2 > ../logs/explore25_filter_$p.log 2>&1
}
lane 0 & lane 1 & wait
for m in r2 r12 r1x2; do python3 explore25.py fit $m > ../logs/explore25_fit_$m.log 2>&1; done
python3 explore25.py eval 0/2 > ../logs/explore25_eval_0.log 2>&1 &
python3 explore25.py eval 1/2 > ../logs/explore25_eval_1.log 2>&1 &
wait
python3 explore25.py select 0/2 k=5 extra=10000 > ../logs/explore25_select_0.log 2>&1 &
python3 explore25.py select 1/2 k=5 extra=10000 > ../logs/explore25_select_1.log 2>&1 &
wait
python3 explore25.py report > ../logs/explore25_report.log 2>&1
touch ../logs/explore25.done
