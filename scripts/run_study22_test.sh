#!/bin/bash
# Study 22, all three test seeds on two cores: seeds 12 and 13 side by side, then seed 14 split over both cores.
cd "$(dirname "$0")"
./queue_study22.sh 12 &
./queue_study22.sh 13
wait
./queue_study22_two_cores.sh 14
