#!/bin/bash
# How much do two fits of the same rows differ on the gen5 development tasks? (exploratory)
cd "$(dirname "$0")/../src"
for m in r1b r2b r1c r2c; do python3 explore25.py fit $m > ../logs/explore25_fit_$m.log 2>&1; done
python3 explore25.py eval 0/2 arms=r1b+r2b+r1c+r2c only=gen5 > ../logs/explore25_noise_0.log 2>&1 &
python3 explore25.py eval 1/2 arms=r1b+r2b+r1c+r2c only=gen5 > ../logs/explore25_noise_1.log 2>&1 &
wait
touch ../logs/explore25_noise.done
