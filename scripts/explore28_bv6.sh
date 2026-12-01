#!/bin/bash
cd "$(dirname "$0")/../src"
timeout 1600 python3 explore28.py bv 6 20 120 > ../logs/explore28_bv6.log 2>&1
