#!/bin/bash
cd "$(dirname "$0")/../src"
python3 audit28.py bv > ../logs/audit28_bv.log 2>&1 &
python3 audit28.py il > ../logs/audit28_il.log 2>&1
python3 audit28.py st > ../logs/audit28_st.log 2>&1
wait
touch ../logs/audit28.done
