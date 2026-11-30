#!/bin/bash
# Study 27, runs on the second development set (seed 100), two lanes
cd "$(dirname "$0")/../src"
L=../logs
until [ -f $L/run27_dev2_tasks.done ]; do sleep 20; done
lane() {
  python3 run27.py run dev2 1 $1/2 arms=plain,val_hand,val_gen,guide+val_hand engine=s26 sub=c1 > $L/run27_dev2_c1_$1.log 2>&1
  python3 run27.py run dev2 1 $1/2 arms=guide+val_hand@g05,guide+val_hand@g025,val_genx,guide+val_gen@g05 engine=s26 sub=c2 > $L/run27_dev2_c2_$1.log 2>&1
}
lane 0 & lane 1 & wait
touch $L/run27_dev2.done
