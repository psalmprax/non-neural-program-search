#!/bin/bash
# study 31 test (after the registration is pushed): plain and etl on PROSE's Transformation.Text, one at a time,
# resumable; then the analysis (the language model runs as a Hugging Face Job, see llm31_job.py)
cd "$(dirname "$0")/../src"
python3 explore31.py plain prose t=10 >> ../logs31/test31.log 2>&1
python3 explore31.py etl prose t=10 >> ../logs31/test31.log 2>&1
python3 analyze_study31.py > ../results/analysis31.txt 2>&1
echo done >> ../logs31/test31.log
