#!/bin/bash
cd "$(dirname "$0")/../src"
python3 run25.py learned dev 100 0/2 > ../logs/run25_dev_learned_0.log 2>&1 &
python3 run25.py learned dev 100 1/2 > ../logs/run25_dev_learned_1.log 2>&1 &
wait
python3 analyze_study25.py dev > ../logs/run25_dev_analysis.log 2>&1
touch ../logs/run25_dev2.done
