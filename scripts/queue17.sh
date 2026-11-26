#!/bin/bash
# H1 on scale-test seeds 3-5: ensembles chosen on development seed 100 (trees&nn for H1a, trees&tmk for H1b),
# with the single guides re-run in the same process so that each ensemble is compared with the same fitted models
export OMP_NUM_THREADS=1
cd "$(dirname "$0")/../src"
for s in 3 4 5; do python3 run11.py $s "trees,nn,tmk,trees&nn,trees&tmk" 30000 _hyb > ../logs/run17_hyb_$s.log 2>&1; done
