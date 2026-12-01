#!/bin/bash
# study 29 test pipeline, after the registration is pushed. Every timed run is solo: one process at a time.
# Resumable: finished steps are skipped and runs skip tasks already in their result files.
cd "$(dirname "$0")/../src"
C=/home/claude/data/cache20; L=../logs29
SEED=$(python3 -c "import json;print(json.load(open('../docs/prereg_study29.json'))['test_task_seed'])")
for v in il st bv; do
  [ -f $C/tasks29_${v}_test29.pkl ] || python3 run29.py tasks $v test29 $SEED 100 workers=1 > $L/test_tasks_$v.log 2>&1
done
[ -f ../results/overlap29_test29.json ] || python3 overlap29.py test29 > $L/overlap.log 2>&1
for v in il st bv; do
  for k in 1 2 3; do
    python3 run29.py run $v test29 $k 0/1 >> $L/test_run_${v}_$k.log 2>&1
  done
done
for v in il st bv; do
  H=$(python3 -c "import run29;print(run29.HARD['$v'])")
  for k in 1 2 3; do
    python3 run29.py run $v test29 $k 0/1 arms=uni_m,pool,pool3,pool3_id,loo3 cells=$H sub=pooled >> $L/test_pooled_${v}_$k.log 2>&1
  done
done
for v in il st bv; do
  H=$(python3 -c "import run29;print(run29.HARD['$v'])")
  python3 run29.py run $v test29 1 0/1 arms=plain cells=$H n_first=30 t_max=30 sub=long >> $L/test_long_$v.log 2>&1
done
python3 analyze_study29.py test29 > ../results/analysis29_test29.txt 2>&1
echo done
