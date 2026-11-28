#!/bin/bash
# Study 23, one test seed on two cores: tasks, both guides, both sets of traces, selections, state models, the
# registered arms. Stops at the first step that fails. Usage: queue_study23.sh <seed>
set -e
cd "$(dirname "$0")/../src"
s=$1
b=$((s + 1000))                                  # the same tasks under the balanced guide
python3 -c "import run20; run20.tasks_of($s)" > ../logs/run23_tasks_$s.log 2>&1
python3 run20.py prep $s > ../logs/run23_prep_$s.log 2>&1 &
p=$!
python3 run23.py prepbal $s > ../logs/run23_prepbal_$s.log 2>&1
wait $p
# study 20's engine and guide: traces and model of the arm "base"
python3 run21.py raw $s 0/2 > ../logs/run23_raw_${s}_0.log 2>&1 &
p=$!
python3 run21.py raw $s 1/2 > ../logs/run23_raw_${s}_1.log 2>&1
wait $p
python3 run22.py fit $s hand > ../logs/run23_fit_$s.log 2>&1
# the fixed engine under the balanced guide: traces, selections, models
python3 run23.py raw $b 0/2 > ../logs/run23_raw_${b}_0.log 2>&1 &
p=$!
python3 run23.py raw $b 1/2 > ../logs/run23_raw_${b}_1.log 2>&1
wait $p
python3 run23.py fit $b hand >> ../logs/run23_fit_$s.log 2>&1
python3 run23.py fit $b hand+pairs >> ../logs/run23_fit_$s.log 2>&1
python3 run23.py select $b > ../logs/run23_select_$s.log 2>&1
python3 run23.py pairselect $b >> ../logs/run23_select_$s.log 2>&1
python3 run23.py fit $b hand+genpairs >> ../logs/run23_fit_$s.log 2>&1
python3 run23.py fit $b typed+genpairs >> ../logs/run23_fit_$s.log 2>&1
python3 run23.py test $s 0/2 > ../logs/run23_test_${s}_0.log 2>&1 &
p=$!
python3 run23.py test $s 1/2 > ../logs/run23_test_${s}_1.log 2>&1
wait $p
touch ../logs/run23_seed_$s.done
