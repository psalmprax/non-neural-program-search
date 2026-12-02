#!/bin/bash
# study 30 training: synthetic BUSTLE-style tasks and traces for the training seeds, two processes at a time, then the
# scorers. No benchmark task is involved; this runs before the registration.
cd "$(dirname "$0")/../src"
C=/home/claude/data/cache20; L=../logs30
for s in 32 33 34; do
  for p in 0 1; do [ -f $C/traces30_${s}_${p}of2.npz ] || python3 run30.py synth $s $p/2 > $L/synth_${s}_$p.log 2>&1 & done
  wait
  [ -f ../results/fit30_$s.json ] || python3 run30.py fit $s > $L/fit_$s.log 2>&1
done
echo done
