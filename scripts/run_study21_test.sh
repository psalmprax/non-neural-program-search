#!/bin/bash
# Study 21, all three test seeds on two cores: seeds 9 and 10 side by side, then seed 11 split over both cores.
cd "$(dirname "$0")"
./queue_study21.sh 9 &
./queue_study21.sh 10
wait
./queue_study21_two_cores.sh 11
