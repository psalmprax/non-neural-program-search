#!/bin/bash
# Study 14, loop part (Q3, Q4): the all-parts loop of study 13 (ALLd, 600 candidates) with practice tasks sampled
# from a sequence model (SEQ_DREAM=kraus8c or kn4) or with a sequence prior in the guide (SEQ_PRIOR=kn4).
# Arguments: jobs "tag:VAR=model:pool"
export OMP_NUM_THREADS=1 TN_MAXLEN=7 B_ROUND=600
cd "$(dirname "$0")/../src"
for job in "$@"; do
  IFS=: read tag cfg pool <<< "$job"
  env $cfg python3 run10_loop.py idiom $pool ALLd $tag > ../logs/run19${tag}_$pool.log 2>&1
done
