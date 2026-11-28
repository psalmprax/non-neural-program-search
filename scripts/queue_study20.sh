#!/bin/bash
# Study 20, test seeds: guides, registered traces, state models, registered arms. Usage: queue_study20.sh <seed> [<seed> ...]
# Each seed uses one core for the guides and for its test; run two of these side by side.
cd "$(dirname "$0")/../src"
for s in "$@"; do
  python3 run20.py prep $s > ../logs/run20_prep_$s.log 2>&1
  python3 run20.py regtraces $s 0/1 > ../logs/run20_regtraces_$s.log 2>&1
  python3 run20.py regfit $s > ../logs/run20_regfit_$s.log 2>&1
  python3 run20.py test $s 0/1 > ../logs/run20_test_$s.log 2>&1
done
