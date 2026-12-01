#!/bin/bash
# study 29 speed audit of the pair filters, solo: one vocabulary after another (build A: study 28's xe.c in /tmp/old28)
cd "$(dirname "$0")/../src"
for v in il st bv; do
  [ -f ../results/audit29b_$v.json ] || python3 audit29b.py $v /tmp/old28 > /tmp/audit29b_$v.log 2>&1
done
