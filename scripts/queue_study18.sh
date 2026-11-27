#!/bin/sh
# Study 18, in the order it was run (from src/). Stream B needs the BankSim file (BANKSIM_CSV, see study 17)
# and the cache of study 17 (python3 run17.py seq). Streams and per-symbol scores go to NNPS_CACHE18.
# Each long job ran alone on one core (taskset -c 0 / -c 1); the recurrent nets count training seconds.
set -e
export TN_MAXLEN=7 OMP_NUM_THREADS=1 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
python3 diag18.py                               # part 1: where the system falls behind
python3 run18.py prep                           # both streams
python3 run18.py kn A; python3 run18.py kn B    # Kneser-Ney, orders and discounts
python3 run18.py gru A                          # recurrent net, 256 units, 2,400 training seconds
# context mixer on validation. The very first sweep (logs/run18_dev_A_s1.log) was stopped early and run before
# the script was reorganised into these stages; its setting is CM_A0 in run18.py.
python3 run18.py dev A lr; python3 run18.py dev A s2; python3 run18.py dev A s3
python3 run18.py test A                         # L1-L3 on program text
python3 run18.py dev B s1; python3 run18.py dev B s2; python3 run18.py dev B s3
GRU_BUDGET=600 python3 run18.py gru B           # recurrent net, 64 units, 600 training seconds
GRU_BUDGET=600 GRU_SEED=1 python3 run18.py gru B    # a repeat, with weights kept for the breakdown
python3 explore18_decomp.py                     # where the recurrent net wins (validation only)
for s in x1 x2 x3 x4 x5; do python3 run18.py dev B $s; done     # side contexts, on validation only
python3 run18.py test B                         # L1-L3 and the added L4
python3 run18.py fraud                          # F1 (protocol of study 17)
python3 run17.py hybrid-18 cm_plus; python3 run17.py hybrid-18 cm    # F2
python3 explore18_node_A.py                     # exploratory, after the test: weights per tree node
python3 analyze_study18.py > ../results/analysis_study18_output.txt
python3 -m nnps.regress seq
