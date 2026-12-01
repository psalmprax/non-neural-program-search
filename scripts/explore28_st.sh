#!/bin/bash
cd "$(dirname "$0")/../src"
for L in 3 4 5 6; do timeout 1600 python3 explore28.py st $L 20 60; done > ../logs/explore28_st.log 2>&1
