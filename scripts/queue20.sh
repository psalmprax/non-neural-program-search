#!/bin/bash
# Study 15 (hybrid sweep), loop guides: the all-parts loop of study 13 (ALLd, 600 candidates) with the guide
# replaced by trees & neural net or trees & tensor train (geometric mean). Arguments: jobs "tag:LOOP_GUIDE:pool"
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=600
cd "$(dirname "$0")/../src"
for job in "$@"; do
  IFS=: read tag guide pool <<< "$job"
  LOOP_GUIDE=$guide python3 run10_loop.py idiom $pool ALLd $tag > ../logs/run20${tag}_$pool.log 2>&1
done
