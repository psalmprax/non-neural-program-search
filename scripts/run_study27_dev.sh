#!/bin/bash
# Study 27, development (seed 100, study 26's development tasks, order 1): which engine and guide settings, and how
# the generated relations compare.
cd "$(dirname "$0")/../src"
L=../logs
laneA() {
  python3 run27.py run dev 1 0/1 arms=plain,val_hand,val_gen,val_genx,guide+val_hand,guide+val_gen engine=s26 sub=b1 > $L/run27_dev_b1.log 2>&1
  python3 run27.py run dev 1 0/1 arms=plain,val_hand,guide+val_hand,val_gen engine=one+dag sub=b4 > $L/run27_dev_b4.log 2>&1
}
laneB() {
  python3 run27.py run dev 1 0/1 arms=plain,val_hand,guide+val_hand engine=one sub=b2 > $L/run27_dev_b2.log 2>&1
  python3 run27.py run dev 1 0/1 arms=plain,val_hand,guide+val_hand engine=dag sub=b3 > $L/run27_dev_b3.log 2>&1
  python3 run27.py run dev 1 0/1 arms=guide+val_hand@g05,guide+val_hand@g025,guide+val_hand@pres,guide+val_hand@g05c2 engine=s26 sub=b5 > $L/run27_dev_b5.log 2>&1
}
laneA & laneB & wait
touch $L/run27_dev.done
