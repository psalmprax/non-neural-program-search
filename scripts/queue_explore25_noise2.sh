#!/bin/bash
cd "$(dirname "$0")/../src"
for m in r1x2b r1x2c r12b r12c; do python3 explore25.py fit $m > ../logs/explore25_fit_$m.log 2>&1; done
python3 explore25.py eval 0/2 arms=r1x2b+r1x2c+r12b+r12c only=gen5 > ../logs/explore25_noise2_0.log 2>&1 &
python3 explore25.py eval 1/2 arms=r1x2b+r1x2c+r12b+r12c only=gen5 > ../logs/explore25_noise2_1.log 2>&1 &
wait
touch ../logs/explore25_noise2.done
