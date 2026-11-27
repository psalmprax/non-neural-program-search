#!/bin/sh
# Study 19, in the order it was run (from src/). D = the verified enwik8 file (not in the repository), O = the output file.
# The protocol was committed first (docs/prereg_study19.md, 43c834d). Every run alone on one core; about 4.4 GB of memory.
set -e
D=${1:?path to enwik8 (or enwik8.gz / enwik8.zip)}; O=${2:-/tmp/enwik8.cmx}
python3 test_codec.py                          # the coder on local program text: decoded text identical
python3 -I run19.py dry 3                      # the pipeline on local Python files
python3 -I run19.py check "$D"                 # size, MD5, SHA-1 against the official values
python3 -I run19.py sweep "$D"                 # every choice, on the first 10 MB only
python3 -I run19.py compress "$D" "$O"         # protocol C
python3 -I run19.py decompress "$O" "$D"       # decode and compare
python3 -I run19.py lm "$D"                    # protocol L
python3 analyze_study19.py > ../results/analysis_study19_output.txt
