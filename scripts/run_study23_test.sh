#!/bin/bash
# Study 23, the three test seeds one after the other, each on two cores.
cd "$(dirname "$0")"
for s in 15 16 17; do
  ./queue_study23.sh $s || { echo "seed $s stopped" >> ../logs/run23_queue.log; exit 1; }
  echo "seed $s finished $(date +%H:%M:%S)" >> ../logs/run23_queue.log
done
